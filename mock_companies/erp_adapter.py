"""Read purchase history through the API of the configured ERP."""

import json
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from urllib.error import URLError
from urllib.parse import parse_qsl, quote, unquote, urlencode, urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from xml.etree import ElementTree


class AdapterError(ValueError):
    """An ERP connection, mapping, or response failed validation."""


@dataclass(frozen=True)
class PurchaseLine:
    order_id: str
    supplier_id: str
    item_code: str
    ordered_at: str
    quantity_milli: int
    unit_price_minor: int
    currency: str | None = None
    promised_on: str | None = None
    last_received_at: str | None = None


REQUIRED = ("order_id", "supplier_id", "item_code", "ordered_at",
            "quantity_milli", "unit_price_minor")
OPTIONAL = ("currency", "promised_on", "last_received_at")


@dataclass(frozen=True)
class Route:
    path: str
    fields: dict[str, str]
    item_filter: str = "item"
    rows_key: str | None = None
    odata: bool = False
    quantity_scale: int = 1
    price_scale: int = 1

    def __post_init__(self):
        path = urlsplit(self.path)
        decoded = unquote(path.path)
        if (not self.path.startswith("/") or path.netloc or path.query or path.fragment
                or decoded.startswith("//") or "\\" in decoded
                or set(decoded.split("/")) & {".", ".."} or "{" in decoded or "}" in decoded):
            raise AdapterError("ERP route must be a concrete path relative to its configured base")
        if not set(REQUIRED) <= self.fields.keys() <= set(REQUIRED + OPTIONAL):
            raise AdapterError("Purchase-history mapping is missing or has unknown fields")
        if not all(isinstance(name, str) and name.strip() for name in self.fields.values()):
            raise AdapterError("ERP field names must be nonempty strings")
        if not self.item_filter or self.quantity_scale < 1 or self.price_scale < 1:
            raise AdapterError("ERP filter and scales must be configured")


def mock_route(erp: str, site: str = "") -> Route:
    """Select the purchase-history contract for the two mock gateways."""
    if erp == "vdf":
        return Route("/purchase/purchase-history", dict(zip(REQUIRED, (
            "order_id", "supplier", "item_code", "awarded_at", "qty_milli", "unit_minor"
        ))) | {"promised_on": "delivery_on", "currency": "currency"})
    if erp == "dodam" and site.strip():
        return Route(f"/purchase/sites/{quote(site, safe='')}/purchase-history",
                     dict(zip(REQUIRED, ("order_no", "vendor_code", "item_code", "ordered_on",
                                         "ordered_qty_milli", "unit_price_minor")))
                     | {"last_received_at": "last_received_at", "currency": "currency"})
    raise AdapterError("Unknown mock ERP or missing site")


def openapi_reads(spec: dict, term: str = "") -> list[tuple[str, str]]:
    """Find documented GET candidates by operation ID, path, or summary."""
    candidates = []
    for path, methods in spec.get("paths", {}).items():
        operation = methods.get("get")
        if not isinstance(operation, dict):
            continue
        operation_id = operation.get("operationId", "")
        description = " ".join((path, operation_id, operation.get("summary", "")))
        if term.casefold() in description.casefold():
            candidates.append((path, operation_id))
    return candidates


def openapi_route(spec: dict, operation_id: str, fields: dict[str, str],
                  *, path_params: dict[str, str] | None = None, **options) -> Route:
    """Resolve an approved, uniquely identified GET operation."""
    matches = [path for path, name in openapi_reads(spec) if name == operation_id]
    if not operation_id or len(matches) != 1:
        raise AdapterError("OpenAPI GET operation must exist and be unique")
    path = matches[0]
    params = path_params or {}
    if set(re.findall(r"\{([^{}]+)\}", path)) != params.keys():
        raise AdapterError("OpenAPI path parameters must be explicitly configured")
    path = re.sub(r"\{([^{}]+)\}", lambda match: quote(params[match[1]], safe=""), path)
    return Route(path, fields, **options)


def odata_entities(metadata: str) -> dict[str, frozenset[str]]:
    """Find entity sets and their structural properties in OData CSDL XML."""
    try:
        root = ElementTree.fromstring(metadata)
    except ElementTree.ParseError as error:
        raise AdapterError("Invalid OData metadata XML") from error
    types = {}
    for schema in root.findall(".//{*}Schema"):
        namespaces = (schema.get("Namespace"), schema.get("Alias"))
        for entity in schema.findall("{*}EntityType"):
            names = frozenset(prop.attrib["Name"] for prop in entity.findall("{*}Property"))
            for namespace in filter(None, namespaces):
                types[f"{namespace}.{entity.attrib['Name']}"] = names
    return {entity.attrib["Name"]: types[entity.attrib["EntityType"]]
            for entity in root.findall(".//{*}EntitySet") if entity.get("EntityType") in types}


def odata_route(metadata: str, entity_set: str, fields: dict[str, str],
                *, item_filter: str, quantity_scale: int, price_scale: int) -> Route:
    """Validate the approved field mapping against the published entity."""
    properties = odata_entities(metadata).get(entity_set)
    selected = set(fields.values()) | {item_filter}
    if properties is None or not selected <= properties:
        raise AdapterError("OData entity or mapped properties are absent from metadata")
    return Route("/" + entity_set, fields, item_filter=item_filter, rows_key="value",
                 odata=True, quantity_scale=quantity_scale, price_scale=price_scale)


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _http_json(url: str, headers: dict):
    try:
        with build_opener(_NoRedirect).open(Request(url, headers=headers), timeout=10) as response:
            return json.load(response, parse_float=Decimal)
    except (URLError, TimeoutError, ValueError) as error:
        raise AdapterError("ERP GET failed or returned invalid JSON") from error


def _scaled_integer(value, scale: int) -> int:
    if isinstance(value, bool):
        raise AdapterError("ERP quantity or price is not numeric")
    try:
        result = Decimal(str(value)) * scale
        if result.is_finite() and result == result.to_integral_value():
            return int(result)
    except InvalidOperation:
        pass
    raise AdapterError("ERP quantity or price cannot be represented at the configured precision")


def _map_line(row: dict, route: Route, item: str) -> PurchaseLine:
    if not isinstance(row, dict):
        raise AdapterError("ERP row must be an object")
    raw = {name: row.get(source) for name, source in route.fields.items()}
    if any(raw[name] is None or type(raw[name]) not in (str, int, Decimal)
           or str(raw[name]).strip() == "" for name in REQUIRED):
        raise AdapterError("ERP row is missing a required purchase-history value")
    if str(raw["item_code"]) != item:
        raise AdapterError("ERP returned a different item than requested")
    if any(raw.get(name) is not None and not isinstance(raw[name], str) for name in OPTIONAL):
        raise AdapterError("ERP optional currency and date fields must be strings")
    return PurchaseLine(
        order_id=str(raw["order_id"]), supplier_id=str(raw["supplier_id"]), item_code=item,
        ordered_at=str(raw["ordered_at"]),
        quantity_milli=_scaled_integer(raw["quantity_milli"], route.quantity_scale),
        unit_price_minor=_scaled_integer(raw["unit_price_minor"], route.price_scale),
        **{name: raw.get(name) for name in OPTIONAL},
    )


def _next_page(current: str, link: str, original: str) -> str:
    target = urlsplit(urljoin(current, link))
    source = urlsplit(original)
    if (target.scheme, target.netloc, target.path, target.fragment) != (
            source.scheme, source.netloc, source.path, ""):
        raise AdapterError("ERP pagination changed the approved endpoint")
    base_query = dict(parse_qsl(source.query))
    next_query = parse_qsl(target.query)
    allowed = set(base_query) | {"$skiptoken", "$skip", "$top"}
    if (len(dict(next_query)) != len(next_query)
            or any(key not in allowed or (key in base_query and base_query[key] != value)
                   for key, value in next_query)):
        raise AdapterError("ERP pagination changed the approved query")
    return target._replace(query=urlencode(base_query | dict(next_query))).geturl()


@dataclass(frozen=True)
class PurchaseHistoryAdapter:
    base_url: str
    route: Route
    headers: dict[str, str] = field(default_factory=dict, repr=False)

    def __post_init__(self):
        base = urlsplit(self.base_url)
        if (base.scheme not in ("https", "http") or not base.hostname or base.username is not None
                or base.query or base.fragment
                or (base.scheme == "http" and base.hostname not in {"localhost", "127.0.0.1", "::1"})):
            raise AdapterError("Use an HTTPS ERP base URL, or loopback HTTP for the demo")

    def purchase_history(self, item: str) -> list[PurchaseLine]:
        if not item or item != item.strip():
            raise AdapterError("A nonempty item code is required")
        route = self.route
        query = {route.item_filter: item}
        if route.odata:
            escaped_item = item.replace("'", "''")
            query = {"$filter": f"{route.item_filter} eq '{escaped_item}'",
                     "$select": ",".join(dict.fromkeys(route.fields.values()))}
        original = self.base_url.rstrip("/") + route.path + "?" + urlencode(query)
        url = original
        visited = set()
        result = []
        while url:
            if url in visited or len(visited) >= 100:
                raise AdapterError("ERP pagination loop or page limit exceeded")
            visited.add(url)
            payload = _http_json(url, {"Accept": "application/json", **self.headers})
            rows = payload.get(route.rows_key) if route.rows_key and isinstance(payload, dict) else payload
            if not isinstance(rows, list):
                raise AdapterError("ERP response does not contain a purchase-history list")
            result.extend(_map_line(row, route, item) for row in rows)
            link = payload.get("@odata.nextLink") if isinstance(payload, dict) else None
            if link and (not route.odata or not isinstance(link, str)):
                raise AdapterError("ERP response uses unsupported pagination")
            url = _next_page(url, link, original) if link else None
        return result

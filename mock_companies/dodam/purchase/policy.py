"""견적요청서(RFQ) 작성 정책: Ven:Fit 가상 고객사 RFQ 정책 문서 §2·§6~§8을 표로 옮긴 것.

유형마다 더 받는 입력 항목(§7)과 공급사에게 받을 추가 응답 항목(§8.2)을 같은 모양으로 둔다.
수준(levels)은 일반 물품/단가계약/설비·자산/주문제작 순서의 한 글자: R 필수, O 선택, C 조건부 필수, - 쓰지 않음.
입력의 C 는 그 요구가 '해당 있음'(applies)일 때, 응답의 C 는 RFQ 쪽 기준 항목(when)이 적혀 있을 때 필수다.
응답 항목의 수준은 정책에 "유형과 구매 조건에 따라 지정"으로만 있어 정한 가정이다(2026-12-07 사용자 확인).
가람 ERP 의 garam/purchase/policy.py 와 같은 표다(회사끼리 코드를 나누지 않는다). tests/test_rfq_policy.py 가 둘이 같은지 본다.
도담은 이 표의 수준을 관리자가 바꾼다(기준정보관리 › 견적요청정책, 2026-12-07). 여기 수준은 버전 1(정책 문서 기본값)이고,
항목 목록(키·이름·범위·값 종류·기준 항목)과 유형 4종은 코드로 고정이다. 바뀐 수준은 rfq_policy_level 에 버전으로 쌓인다.
"""
from kit.web import HttpError

TYPES = {"STANDARD": "일반 물품 견적", "RATE": "단가계약 견적", "CAPEX": "설비·자산 견적", "CUSTOM": "주문제작 견적"}
UNIT_LABEL = {"CAPEX": "장비 가격", "CUSTOM": "제작 단가"}  # 이 유형에서는 견적 단가 칸을 이 이름으로 부른다
# §8.1 공통 응답 항목: 회신 견적의 열(vendor_offer, vendor_offer_line)로 받는다. 메일과 화면에 이 이름으로 보인다.
COMMON_RESPONSE = ["공급 가능 여부", "제안 제품", "제조사", "모델·부품번호", "공급 가능 수량", "견적 단가", "견적 금액", "통화",
                   "최소주문수량(MOQ)", "납기 또는 리드타임", "배송비", "세금(포함 여부)", "지급 조건", "견적 유효기간",
                   "요구조건 충족 여부", "예외 및 변경사항", "첨부자료"]

# (키, 이름, 범위 header|line, 값 종류 text|qty|money|days|bool, 수준, 응답 C 의 기준 입력 항목)
REQUIRE = [
    ("annual_qty", "연간 예상 구매량", "line", "qty", "-R-O", None),
    ("contract_period", "계약 기간", "header", "text", "-R-O", None),
    ("qty_breaks", "수량별 견적 구간", "line", "text", "OROO", None),
    ("delivery_schedule", "정기 납품 일정", "header", "text", "OO-O", None),
    ("price_adjust", "가격 변동 조건", "header", "text", "-O-O", None),
    ("tech_spec", "상세 기술 사양서", "line", "text", "OORR", None),
    ("drawing", "제작 도면", "line", "text", "OOOC", None),
    ("install", "설치 및 시운전 요구사항", "line", "text", "--C-", None),
    ("warranty", "품질보증 요구사항", "header", "text", "OORR", None),
    ("acceptance", "검수 기준", "header", "text", "OORR", None),
    ("sample", "샘플 제작 요구사항", "line", "text", "--OO", None),
    ("tooling", "금형·치공구 요구사항", "line", "text", "--OC", None),
    ("cost_breakdown", "세부 비용 명세 요청", "header", "bool", "OORO", None),
]
RESPOND = [
    ("tier_prices", "수량별 단가", "line", "text", "-R--", None),
    ("supply_volume", "정기 공급 가능 물량", "line", "qty", "-R--", None),
    ("contract_period", "계약 기간", "header", "text", "-R--", None),
    ("price_adjust", "가격 조정 조건", "header", "text", "-R--", None),
    ("install_minor", "설치비", "line", "money", "--C-", "install"),
    ("commissioning_minor", "시운전 비용", "line", "money", "--C-", "install"),
    ("performance_ok", "성능 충족 여부", "line", "bool", "--R-", None),
    ("warranty_period", "보증 기간", "line", "text", "--R-", None),
    ("maintenance", "유지보수 조건", "header", "text", "--O-", None),
    ("mold_minor", "금형비", "line", "money", "---C", "tooling"),
    ("jig_minor", "치공구 비용", "line", "money", "---C", "tooling"),
    ("sample_minor", "샘플 제작비", "line", "money", "---C", "sample"),
    ("lead_days", "양산 소요 기간(일)", "line", "days", "---R", None),
    ("makeable", "제작 가능 여부", "line", "bool", "---R", None),
]
LABELS = {k: label for k, label, *_ in REQUIRE + RESPOND}


def _coerce(kind: str, v, label: str):
    if kind == "text":
        return str(v).strip()
    if kind == "bool":
        if v in (True, False, 0, 1):
            return int(v)
        raise HttpError(400, f"'{label}'은(는) 예/아니오로 적습니다.")
    try:
        n = round(float(v) * 1000) if kind == "qty" else int(v)
    except (TypeError, ValueError):
        raise HttpError(400, f"'{label}'은(는) 숫자로 적습니다.")
    if n < 0:
        raise HttpError(400, f"'{label}'은(는) 0 이상이어야 합니다.")
    return n


def check(rfq_type: str, fields: list, scope: str, values: dict | None, applies=(), basis: dict | None = None) -> dict:
    """유형별 항목을 정책대로 검사하고 저장할 값만 돌려준다. 수량(qty)은 1/1000 정수로 바꾼다.
    applies: 입력 C 항목 중 '해당 있음'인 키. basis: 응답 C 항목이 기준으로 삼는 RFQ 쪽 값."""
    if rfq_type not in TYPES:
        raise HttpError(400, f"RFQ 유형은 {', '.join(TYPES)} 중 하나입니다.")
    mine = {f[0]: f for f in fields if f[2] == scope}
    values = values or {}
    if bad := [k for k in values if k not in mine]:
        raise HttpError(400, f"정책에 없는 항목입니다: {', '.join(bad)}")
    clean, missing = {}, []
    for key, (_, label, _, kind, levels, when) in mine.items():
        lv, v = levels[list(TYPES).index(rfq_type)], values.get(key)
        empty = v is None or (isinstance(v, str) and not v.strip())
        if lv == "-":
            if not empty:
                raise HttpError(400, f"{TYPES[rfq_type]}에서는 '{label}' 항목을 쓰지 않습니다.")
            continue
        if empty:
            needed = (key in applies) if when is None else (basis or {}).get(when) not in (None, "")
            if lv == "R" or (lv == "C" and needed):
                missing.append(label)
            continue
        clean[key] = _coerce(kind, v, label)
    if missing:
        raise HttpError(400, f"{TYPES[rfq_type]} 필수 항목이 비어 있습니다: {', '.join(missing)}", missing=missing)
    return clean


def excl_tax(unit_minor: int, tax_bp: int) -> int:
    """세금 포함으로 받은 단가를 공급가(세금 제외) 단가로. 원 단위 반올림."""
    return (unit_minor * 10000 + (10000 + tax_bp) // 2) // (10000 + tax_bp)


def with_levels(fields: list, levels: dict) -> list:
    """항목 목록에 저장된 버전의 수준을 끼운다. 그 버전에 없는 항목은 쓰지 않음(-)으로 본다."""
    return [(k, label, s, kind, levels.get(k, "----"), w) for k, label, s, kind, _, w in fields]


def validate_levels(fields: list, given, side: str) -> dict:
    """관리자가 보낸 수준표를 검사한다. 모든 항목이 4글자(R/O/C/-)로 있어야 하고, 응답 항목의 C 는 기준 항목이 있을 때만 된다."""
    if not isinstance(given, dict):
        raise HttpError(400, f"{side}: 항목별 수준표가 필요합니다.")
    keys = {f[0] for f in fields}
    if bad := sorted(set(given) - keys):
        raise HttpError(400, f"정책에 없는 항목입니다: {', '.join(bad)}")
    if lack := [f[1] for f in fields if f[0] not in given]:
        raise HttpError(400, f"수준이 빠진 항목이 있습니다: {', '.join(lack)}")
    for k, label, _, _, _, when in fields:
        v = given[k]
        if not (isinstance(v, str) and len(v) == len(TYPES) and set(v) <= set("ROC-")):
            raise HttpError(400, f"'{label}'의 수준은 유형 {len(TYPES)}개마다 R·O·C·- 중 하나입니다.")
        if side == "respond" and when is None and "C" in v:
            raise HttpError(400, f"'{label}'은(는) 기준 항목이 없어 조건부로 둘 수 없습니다.")
    return {k: given[k] for k in keys}


def as_json(version=None, require=REQUIRE, respond=RESPOND) -> dict:
    """화면이 유형별 입력 칸을 그릴 때 쓰는 모양."""
    def rows(fields):
        return [{"key": k, "label": label, "scope": s, "kind": kind, "levels": dict(zip(TYPES, lv)), "when": w}
                for k, label, s, kind, lv, w in fields]
    return {"version": version, "types": TYPES, "unit_label": UNIT_LABEL, "common_response": COMMON_RESPONSE,
            "require": rows(require), "respond": rows(respond)}

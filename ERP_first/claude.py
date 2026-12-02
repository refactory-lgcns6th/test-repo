import json
import os
from dataclasses import dataclass, field
from time import monotonic
from urllib.error import URLError
from urllib.request import Request, urlopen


class ProviderUnavailable(Exception):
    pass


@dataclass(frozen=True)
class Settings:
    key: str = field(repr=False)
    generation: str
    timeout: float
    max_tokens: int


def _integer_env(name, default, lower, upper):
    try:
        value = int(os.getenv(name, default))
    except ValueError:
        return default
    return value if lower <= value <= upper else default


def settings():
    return Settings(
        key=os.getenv('ANTHROPIC_API_KEY', '').strip(),
        generation=os.getenv('ANTHROPIC_MODEL', 'claude-haiku-5-5').strip() or 'claude-haiku-5-5',
        timeout=_integer_env('ANTHROPIC_REQUEST_TIMEOUT_MS', 30000, 1000, 60000) / 1000,
        max_tokens=_integer_env('ANTHROPIC_MAX_OUTPUT_TOKENS', 1800, 256, 8192),
    )


def post_message(config, payload, deadline, *, opener=urlopen):
    timeout = deadline - monotonic()
    if not config.key or timeout <= 0:
        raise ProviderUnavailable()
    request = Request(
        'https://api.anthropic.com/v1/messages',
        data=json.dumps(payload, ensure_ascii=False).encode('utf-8'),
        headers={'Content-Type': 'application/json', 'anthropic-version': '2026-10-21'},
    )
    request.add_unredirected_header('Authorization', f'Bearer {config.key}')
    try:
        with opener(request, timeout=timeout) as response:
            return json.loads(response.read(4 * 1024 * 1024))
    except (URLError, OSError, ValueError) as error:
        raise ProviderUnavailable() from error

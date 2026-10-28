"""فحوص الأمان المحلية: الـAPI يخدم النافذة المحلية فقط.

فحص Host يصد هجمات DNS rebinding، وفحص Origin يمنع أي صفحة ويب مفتوحة
في المتصفح من استدعاء الـAPI على localhost.
"""

from __future__ import annotations

import secrets

_LOCAL_HOSTNAMES = ("127.0.0.1", "localhost")


def check_host(host: str | None, port: int) -> bool:
    return host is not None and host in {f"{name}:{port}" for name in _LOCAL_HOSTNAMES}


def check_origin(origin: str | None, port: int) -> bool:
    # الطلبات من نفس الأصل قد لا تحمل Origin أصلًا، وهذا مقبول
    if origin is None:
        return True
    return origin in {f"http://{name}:{port}" for name in _LOCAL_HOSTNAMES}


def token_matches(expected: str, provided: str | None) -> bool:
    return provided is not None and secrets.compare_digest(expected, provided)

"""FashionLab third-party plugin SDK compatibility helpers."""

from __future__ import annotations

import re

SDK_API_VERSION = "1.0"
_VERSION = re.compile(r"^(\d+)\.(\d+)$")


def sdk_api_compatible(required: str, current: str = SDK_API_VERSION) -> bool:
    """Return whether a plugin SDK API requirement is compatible with this runtime.

    FashionLab follows semantic-major compatibility for the public plugin SDK. Minor versions
    are additive within the same major. A plugin may require a minor version no newer than the
    runtime's current minor version.
    """

    req = _VERSION.fullmatch(required.strip())
    cur = _VERSION.fullmatch(current.strip())
    if req is None or cur is None:
        return False
    req_major, req_minor = map(int, req.groups())
    cur_major, cur_minor = map(int, cur.groups())
    return req_major == cur_major and req_minor <= cur_minor

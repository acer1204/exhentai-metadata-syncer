"""端點共用：來源解析、cookie 解析、上游錯誤 → HTTP 狀態碼。"""
import re

from fastapi import HTTPException

from ..clients import eh
from ..sources import enabled_names, get_source, is_enabled, source_names


COOKIE_KEYS = ("ipb_member_id", "ipb_pass_hash", "igneous")
# 涵蓋 "k=v; k=v"、每行一組、以及從 DevTools 表格複製的 "k<TAB>v"
_COOKIE_RE = re.compile(r"\b(ipb_member_id|ipb_pass_hash|igneous)\b[\"']?\s*[=:\s]\s*[\"']?([A-Za-z0-9]+)")


def parse_cookie(text: str) -> dict:
    found = dict(_COOKIE_RE.findall(text))
    missing = [k for k in COOKIE_KEYS[:2] if not found.get(k)]
    if missing:
        raise HTTPException(400, f"cookie 缺少 {'、'.join(missing)}")
    return {k: found.get(k, "") for k in COOKIE_KEYS}


def require_source(name: str):
    mod = get_source(name)
    if mod is None:
        raise HTTPException(400, f"unknown source: {name!r} (expected: {', '.join(source_names())})")
    if not is_enabled(name):
        raise HTTPException(400, f"來源 {name} 已停用（設定頁可重新啟用）")
    return mod


def resolve_sources(source: str) -> list:
    if source == "all":
        return [get_source(n) for n in enabled_names()]
    return [require_source(source)]


def to_http(e: eh.EHError) -> HTTPException:
    if isinstance(e, eh.AuthError):
        return HTTPException(401, str(e))
    if isinstance(e, eh.ExcludedError):
        return HTTPException(403, str(e))
    return HTTPException(502, str(e))

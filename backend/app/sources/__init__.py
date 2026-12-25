"""Source registry.

每個來源提供統一介面：
    NAME / REQUIRES_KEY / ready() / async search(q) / async details(q) /
    async full(item_id) / empty(error="")
"""
import re
from typing import Dict, List

from ..clients import eh
from .base import empty_detail, score, to_detail, to_preview

# 接受 "123-abcdef0123"、"123/abcdef0123" 或整段 gallery 網址
_ID_RE = re.compile(r"^(?:(?:https?://)?e[x-]hentai\.org/g/)?(\d+)[-/]([0-9a-f]{10})/?(?:[?#]\S*)?$", re.I)


def parse_id(text: str) -> eh.Key | None:
    m = _ID_RE.match((text or "").strip())
    return (int(m.group(1)), m.group(2).lower()) if m else None


class GallerySource:
    def __init__(self, name: str, requires_key: bool):
        self.NAME = name
        self.REQUIRES_KEY = requires_key

    def ready(self) -> bool:
        return eh.has_cookie() if self.REQUIRES_KEY else True

    async def _ranked(self, q: str, limit: int) -> tuple[List[tuple[float, dict]], int]:
        """(依分數排序的結果, 被排除規則隱藏的筆數)"""
        key = parse_id(q)
        if key:
            g = await eh.gallery(key)
            return ([(100.0, g)] if g else []), 0
        keys = await eh.find_keys(self.NAME, q)
        rows = await eh.galleries(keys)
        ranked = sorted(((score(q, g), g) for g in rows), key=lambda x: x[0], reverse=True)
        return ranked[:limit], eh.excluded_count(keys)

    async def search(self, q: str, limit: int) -> List[dict]:
        ranked, _ = await self._ranked(q, limit)
        return [to_preview(g, self.NAME, s) for s, g in ranked]

    async def details(self, q: str, limit: int) -> List[dict]:
        """查無結果時回一筆空 entry；有結果被隱藏時在 infobox 註明筆數。"""
        ranked, hidden = await self._ranked(q, limit)
        out = [to_detail(g, self.NAME, s) for s, g in ranked] or [self.empty()]
        if hidden:
            for d in out:
                d["infobox"]["excluded_in_search"] = hidden
        return out

    async def full(self, item_id: str) -> dict:
        key = parse_id(item_id)
        g = await eh.gallery(key) if key else None
        return to_detail(g, self.NAME, 100) if g else self.empty()

    def empty(self, error: str = "") -> dict:
        """error 放進 infobox，讓 client 能分辨「查無結果」與「來源失敗」。"""
        d = empty_detail(self.NAME)
        if error:
            d["infobox"] = {"error": error}
        return d


SOURCES: Dict[str, GallerySource] = {
    "ehentai": GallerySource("ehentai", requires_key=False),
    "exhentai": GallerySource("exhentai", requires_key=True),
}


def get_source(name: str):
    return SOURCES.get((name or "").lower())


def source_names() -> list[str]:
    return list(SOURCES.keys())


def enabled_names() -> list[str]:
    from ..config import settings
    out = [s.strip().lower() for s in settings.enabled_sources.split(",") if s.strip()]
    return [s for s in out if s in SOURCES]


def is_enabled(name: str) -> bool:
    return (name or "").lower() in enabled_names()

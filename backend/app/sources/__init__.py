"""Source registry。來源介面見 base.BaseSource，新增來源後在 SOURCES 註冊即可。"""
import re
from typing import Dict, List

from ..clients import eh, language
from .base import BaseSource, score, to_detail, to_preview

# 接受 "123-abcdef0123"、"123/abcdef0123" 或整段 gallery 網址
_ID_RE = re.compile(r"^(?:(?:https?://)?e[x-]hentai\.org/g/)?(\d+)[-/]([0-9a-f]{10})/?(?:[?#]\S*)?$", re.I)


def parse_id(text: str) -> eh.Key | None:
    m = _ID_RE.match((text or "").strip())
    return (int(m.group(1)), m.group(2).lower()) if m else None


class GallerySource(BaseSource):
    def __init__(self, name: str, requires_key: bool):
        self.NAME = name
        self.REQUIRES_KEY = requires_key

    def ready(self) -> bool:
        return eh.has_cookie() if self.REQUIRES_KEY else True

    async def _ranked(self, q: str, limit: int, page: int) -> tuple[List[tuple[float, dict]], dict]:
        """(依分數排序的結果, 這次搜尋的附註)"""
        key = parse_id(q)
        if key:
            g = await eh.gallery(key)
            return ([(100.0, g)] if g and page == 1 else []), {}
        keys, more = await eh.find_keys(self.NAME, q, language.search_terms(), page)
        rows = [g for g in await eh.galleries(keys) if language.matches(g)]
        ranked = sorted(((score(q, g), g) for g in rows), key=lambda x: x[0], reverse=True)
        notes = {"excluded_in_search": eh.excluded_count(keys), "has_more": more}
        return ranked[:limit], {k: v for k, v in notes.items() if v}

    async def search(self, q: str, limit: int, page: int = 1) -> List[dict]:
        ranked, _ = await self._ranked(q, limit, page)
        return [to_preview(g, self.NAME, s) for s, g in ranked]

    async def details(self, q: str, limit: int, page: int = 1) -> List[dict]:
        """infobox 另外註明隱藏筆數（excluded_in_search）與是否還有下一頁（has_more）。"""
        ranked, notes = await self._ranked(q, limit, page)
        out = [to_detail(g, self.NAME, s) for s, g in ranked] or [self.empty()]
        for d in out:
            d["infobox"].update(notes)
        return out

    async def full(self, item_id: str) -> dict:
        key = parse_id(item_id)
        g = await eh.gallery(key) if key else None
        return to_detail(g, self.NAME, 100) if g else self.empty()

    async def check(self, trial: dict | None = None) -> int:
        return await eh.check_site(self.NAME, trial)


SOURCES: Dict[str, BaseSource] = {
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

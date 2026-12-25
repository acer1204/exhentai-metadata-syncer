"""Lightweight preview: titles + cover + score."""
import asyncio

from fastapi import APIRouter, Query
from pydantic import BaseModel

from ..clients import eh
from .common import resolve_sources, to_http

router = APIRouter(prefix="/api/preview", tags=["preview"])


class PreviewItem(BaseModel):
    """統一的 preview 形狀 — 與 comic / show / jav-metadata-syncer 完全相同。"""
    source: str
    id: str
    title_cn: str | None = None
    title_native: str | None = None
    title_english: str | None = None
    year: str | None = None     # gallery 上傳年份
    url: str | None = None
    cover: str | None = None
    score: float = 0
    overview: str = ""
    aliases: list[str] = []
    hint: str = ""


@router.get("", response_model=list[PreviewItem], operation_id="preview_search")
async def preview(q: str, source: str = "all",
                  limit: int = Query(5, ge=1, le=100, description="每個來源最多幾筆"),
                  page: int = Query(1, ge=1, le=40, description="站方搜尋結果的第幾頁（每頁 25 筆）")):
    """搜尋候選。q 可用關鍵字、站方標籤語法（如 language:chinese）或 gallery 網址。

    source=all 時略過失敗的來源；指名單一來源時會回報錯誤（cookie 失效為 401）。
    """
    mods = resolve_sources(source)
    results = await asyncio.gather(*(m.search(q, limit, page) for m in mods), return_exceptions=True)
    hits: list[PreviewItem] = []
    for items in results:
        if isinstance(items, eh.EHError):
            if source != "all":
                raise to_http(items)
            continue
        if isinstance(items, BaseException):
            raise items
        hits.extend(PreviewItem(**it) for it in items)
    hits.sort(key=lambda h: h.score, reverse=True)
    return hits

"""Full metadata: canonical details for the top candidates of each source.

Response shape（與 comic / show / jav-metadata-syncer 一致）:
    {"query": "...", "sources": [{"source": "ehentai", "id": "...", "match_score": 100, ...}]}

A source with zero hits still contributes one empty entry so the client knows
the source was tried. 來源失敗時（例如 cookie 過期）空 entry 的
`infobox.error` 會帶原因；還有下一頁時 `infobox.has_more` 為 true。
"""
import asyncio

from fastapi import APIRouter, HTTPException, Query

from ..clients import eh
from .common import require_source, resolve_sources, to_http

router = APIRouter(prefix="/api/metadata", tags=["metadata"])


@router.get("", operation_id="metadata_search")
async def metadata(q: str, source: str = "all",
                   limit: int = Query(3, ge=1, le=100, description="每個來源最多幾筆"),
                   page: int = Query(1, ge=1, le=40, description="站方搜尋結果的第幾頁（每頁 25 筆）")):
    async def _one(mod):
        try:
            return await mod.details(q, limit, page)
        except eh.EHError as e:
            if source != "all":
                raise to_http(e)
            return [mod.empty(str(e))]

    groups = await asyncio.gather(*(_one(m) for m in resolve_sources(source)))
    details = [d for g in groups for d in g]
    details.sort(key=lambda d: d["match_score"], reverse=True)
    return {"query": q, "sources": details}


@router.get("/{source}/{item_id}", operation_id="metadata_by_id", summary="Metadata by id")
async def metadata_by_id(source: str, item_id: str):
    """按 (source, id) 直取單筆 canonical detail。id 格式為 `{gid}-{token}`。

    例如: GET /api/metadata/ehentai/123456-abcdef0123
    """
    mod = require_source(source)
    try:
        detail = await mod.full(item_id)
    except eh.EHError as e:
        raise to_http(e)
    if not detail["id"]:
        raise HTTPException(404, f"{source} id {item_id} not found")
    return detail

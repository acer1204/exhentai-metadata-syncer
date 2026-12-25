"""資訊檔輸出：ComicInfo.xml，以及與封面打包的 ZIP。不包含作品內頁。"""
import io
import re
import zipfile
from urllib.parse import quote

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response

from .. import comicinfo
from ..clients import eh
from .common import require_source, to_http

router = APIRouter(prefix="/api", tags=["export"])

_UNSAFE_RE = re.compile(r'[\\/:*?"<>|\x00-\x1f]')


async def _detail(source: str, item_id: str) -> dict:
    mod = require_source(source)
    try:
        detail = await mod.full(item_id)
    except eh.EHError as e:
        raise to_http(e)
    if not detail["id"]:
        raise HTTPException(404, f"{source} id {item_id} not found")
    return detail


@router.get("/comicinfo.xml", operation_id="generate_comicinfo", response_class=Response,
            responses={200: {"content": {"application/xml": {}}}})
async def comicinfo_xml(source: str, id: str):
    """產生 ComicInfo.xml 內容。id 格式為 `{gid}-{token}`。"""
    return Response(comicinfo.build(await _detail(source, id)), media_type="application/xml")


@router.get("/export.zip", operation_id="export_zip", response_class=Response,
            responses={200: {"content": {"application/zip": {}}}})
async def export_zip(source: str, id: str):
    """下載 ZIP：以標題為名的資料夾，內含 ComicInfo.xml 與封面。"""
    d = await _detail(source, id)
    folder = _UNSAFE_RE.sub(" ", comicinfo.display_title(d))
    folder = " ".join(folder.split())[:80].strip(" .") or d["id"]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(f"{folder}/ComicInfo.xml", comicinfo.build(d))
        try:
            cover = await eh.download_cover(d["cover"])
        except eh.EHError as e:
            raise to_http(e)
        if cover:
            z.writestr(f"{folder}/cover.{cover[1]}", cover[0])
    return Response(buf.getvalue(), media_type="application/zip", headers={
        "Content-Disposition": f"attachment; filename=\"{d['id']}.zip\"; filename*=UTF-8''{quote(folder)}.zip"})

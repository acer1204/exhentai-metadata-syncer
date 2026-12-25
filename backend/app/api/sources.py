"""列出平台目前的 metadata 來源與其狀態（與 comic / show / jav 同 schema）。"""
from fastapi import APIRouter
from pydantic import BaseModel

from ..clients import eh
from ..sources import SOURCES, is_enabled
from .common import parse_cookie, require_source

router = APIRouter(prefix="/api/sources", tags=["sources"])


class SourceStatus(BaseModel):
    name: str
    enabled: bool        # 設定頁的啟用開關（停用的來源不參與搜尋）
    ready: bool          # 設定是否齊全（exhentai 需先設定 cookie）
    requires_key: bool   # 是否需要登入憑證
    nfo_crawl: bool      # 本平台沒有 NFO 輸出，一律 false


class CookieIn(BaseModel):
    exhentai_cookie: str


class CheckResult(BaseModel):
    ok: bool
    message: str


@router.get("", response_model=list[SourceStatus], operation_id="list_sources")
def list_sources():
    """ready 只代表 cookie 已填；是否仍有效請用 /api/sources/{name}/check。"""
    return [
        SourceStatus(name=name, enabled=is_enabled(name), ready=mod.ready(),
                     requires_key=mod.REQUIRES_KEY, nfo_crawl=False)
        for name, mod in SOURCES.items()
    ]


async def _check(site: str, trial: dict | None = None) -> CheckResult:
    try:
        n = await eh.check_site(site, trial)
    except eh.EHError as e:
        return CheckResult(ok=False, message=str(e))
    return CheckResult(ok=n > 0, message=f"連線正常，首頁可見 {n} 筆" if n else "已連線但沒有任何內容")


@router.get("/{name}/check", response_model=CheckResult, operation_id="check_source")
async def check_source(name: str):
    """實際連線測試來源（exhentai 用來確認已儲存的 cookie 是否有效）。"""
    require_source(name)
    return await _check(name.lower())


@router.post("/exhentai/check", response_model=CheckResult, operation_id="check_exhentai_cookie")
async def check_exhentai_cookie(body: CookieIn):
    """用尚未儲存的 cookie 測試登入，不寫入設定。"""
    return await _check("exhentai", parse_cookie(body.exhentai_cookie))

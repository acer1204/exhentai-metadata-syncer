from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import settings
from . import __version__, runtime_settings
from .api import (
    preview, metadata as metadata_api, sources as sources_api,
    settings as settings_api, export,
)


@asynccontextmanager
async def _lifespan(_: FastAPI):
    runtime_settings.load_from_disk()
    yield


app = FastAPI(
    title="ExHentai Metadata Syncer",
    description="E-Hentai / ExHentai gallery metadata 服務，canonical JSON 與 comic-metadata-syncer 同形。",
    version=__version__,
    lifespan=_lifespan,
)


# JSON 回應補 charset=utf-8：PowerShell 5.1 等舊 client 沒看到 charset 會用
# ISO-8859-1 解碼，中文全變亂碼
@app.middleware("http")
async def _json_charset(request, call_next):
    resp = await call_next(request)
    if resp.headers.get("content-type") == "application/json":
        resp.headers["content-type"] = "application/json; charset=utf-8"
    return resp


app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",")],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(sources_api.router)
app.include_router(preview.router)
app.include_router(metadata_api.router)
app.include_router(settings_api.router)
app.include_router(export.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/version")
def version():
    return {"name": "exhentai-metadata-syncer", "version": f"v{__version__}"}


# ─── MCP server（Streamable HTTP, /mcp）───────────────────────────────
# 與 comic / show / jav-metadata-syncer 共用同一組核心 tool 名稱
MCP_TOOLS = [
    "list_sources", "preview_search", "metadata_search", "metadata_by_id",
    "get_settings", "update_settings",
    # 本服務專屬：確認登入 cookie 是否有效、產生 ComicInfo.xml（ZIP 為二進位，不暴露為 tool）
    "check_source", "generate_comicinfo",
]
try:
    from fastapi_mcp import FastApiMCP
    mcp = FastApiMCP(
        app,
        name="ExHentai Metadata Syncer",
        description="E-Hentai / ExHentai gallery metadata 查詢，統一 canonical JSON。",
        include_operations=MCP_TOOLS,
    )
    mcp.mount_http()  # Streamable HTTP transport at /mcp
except Exception as e:  # fastapi-mcp 未安裝或版本 mismatch 時降級為純 REST
    import logging
    logging.warning(f"MCP mount 失敗，降級為純 REST API: {e}")


# In Docker the built frontend is copied to /app/static.
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"

if STATIC_DIR.is_dir():
    assets_dir = STATIC_DIR / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    # index.html 一律 no-cache：否則瀏覽器快取舊頁後，改版的 hashed bundle 不會被載入
    _NO_CACHE = {"Cache-Control": "no-cache"}

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa(full_path: str):
        if full_path.startswith("api"):
            raise HTTPException(status_code=404)
        # 解析後必須仍在 STATIC_DIR 內，否則 ../data/settings.json 會洩漏登入 cookie
        file = (STATIC_DIR / full_path).resolve()
        if file.is_relative_to(STATIC_DIR) and file.is_file():
            return FileResponse(file)
        return FileResponse(STATIC_DIR / "index.html", headers=_NO_CACHE)
else:
    @app.get("/", include_in_schema=False)
    def index():
        return {
            "service": "ExHentai Metadata Syncer",
            "docs": "/docs",
            "hint": "前端未建置（開發模式請用 frontend/ 的 vite dev server）",
        }

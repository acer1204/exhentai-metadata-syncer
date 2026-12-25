"""Read / write runtime settings via the UI.

Cookie 只寫不讀：GET 只回傳是否已設定。PUT 為部分更新，
`exhentai_cookie` 送空字串代表清除。
"""
from typing import List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from .. import runtime_settings
from ..clients import eh, language
from ..sources import source_names
from .common import COOKIE_KEYS, parse_cookie

router = APIRouter(prefix="/api/settings", tags=["settings"])


class SettingsOut(BaseModel):
    enabled_sources: List[str]
    exhentai_cookie_set: bool    # cookie never returned; just a presence flag
    fuzz_threshold: int
    search_languages: List[str]       # 只搜尋這些語言；空清單代表不限
    available_languages: List[str]
    built_in_exclusions: bool             # 是否套用內建的未成年排除規則
    built_in_excluded_tags: List[str]     # 內建清單（開關關閉時不生效）
    extra_excluded_tags: List[str]    # 使用者自訂的排除標籤


class SettingsIn(BaseModel):
    enabled_sources: Optional[List[str]] = None
    exhentai_cookie: Optional[str] = None   # None = leave unchanged; "" = clear
    fuzz_threshold: Optional[int] = Field(default=None, ge=0, le=100)
    search_languages: Optional[List[str]] = None   # [] = 不限
    built_in_exclusions: Optional[bool] = None
    extra_excluded_tags: Optional[List[str]] = Field(default=None, max_length=200)


@router.get("", response_model=SettingsOut, operation_id="get_settings")
def get_settings():
    return SettingsOut(**runtime_settings.current())


@router.put("", response_model=SettingsOut, operation_id="update_settings")
def update_settings(body: SettingsIn):
    updates = body.model_dump(exclude_none=True)
    if "enabled_sources" in updates:
        bad = [s for s in updates["enabled_sources"] if s not in source_names()]
        if bad:
            raise HTTPException(400, f"未知來源: {bad}（可用: {source_names()}）")
        updates["enabled_sources"] = ",".join(updates["enabled_sources"])
    if "search_languages" in updates:
        try:
            updates["search_languages"] = language.normalize(updates["search_languages"])
        except ValueError as e:
            raise HTTPException(400, str(e))
    if "extra_excluded_tags" in updates:
        tags = (" ".join(t.lower().replace(",", " ").split()) for t in updates["extra_excluded_tags"])
        updates["extra_excluded_tags"] = ",".join(dict.fromkeys(t for t in tags if t))
    if "exhentai_cookie" in updates:
        raw = updates.pop("exhentai_cookie").strip()
        updates.update(parse_cookie(raw) if raw else {k: "" for k in COOKIE_KEYS})
        eh.clear_search_cache()
    runtime_settings.update(updates)
    return SettingsOut(**runtime_settings.current())

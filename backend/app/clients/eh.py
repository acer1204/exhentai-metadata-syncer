"""E-Hentai / ExHentai client.

兩段式：搜尋頁只用來取得 gallery 的 (gid, token)，完整資料一律走官方 JSON API
（gdata），因此不依賴搜尋頁版面。登入 cookie 只會送往 exhentai.org。
"""
import asyncio
import re
import time
from typing import Any, Dict, List, Tuple

import httpx

from ..config import settings
from . import query

SITES = {"ehentai": "https://e-hentai.org", "exhentai": "https://exhentai.org"}
API_URL = "https://api.e-hentai.org/api.php"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

PAGE_SIZE = 25
GDATA_MAX = 25  # 官方 API 單次上限
CACHE_TTL = 1800

# 涉及未成年角色的標籤。是否套用由 BUILT_IN_EXCLUSIONS_ENABLED 決定，
# 下載者可在 .env 或設定頁選擇「有屏蔽」或「無屏蔽」。
BUILT_IN_EXCLUDED_TAGS = {"lolicon", "low lolicon", "oppai loli",
                          "shotacon", "low shotacon", "toddlercon",
                          "kodomo doushi", "kodomo only"}

_GALLERY_RE = re.compile(r"https://e[x-]hentai\.org/g/(\d+)/([0-9a-f]{10})")
_NO_HITS_RE = re.compile(r"No hits found|No unfiltered results", re.I)

Key = Tuple[int, str]


class EHError(Exception):
    """上游錯誤（被封鎖、版面異常、連線失敗）。"""


class AuthError(EHError):
    """ExHentai 沒有回傳內容：cookie 未設定、無效或帳號無權限。"""


class ExcludedError(EHError):
    """gallery 帶有內建或使用者自訂的排除標籤。"""


_cache: Dict[str, Dict[str, Any]] = {}
_lock = asyncio.Lock()
_last_request = 0.0


def _cache_get(key: str):
    item = _cache.get(key)
    if item and time.time() - item["ts"] < CACHE_TTL:
        return item["data"]
    return None


def _cache_set(key: str, data) -> None:
    _cache[key] = {"ts": time.time(), "data": data}


def clear_search_cache() -> None:
    """cookie 變更後，舊的搜尋結果不再適用。"""
    for k in [k for k in _cache if k.startswith("search/")]:
        del _cache[k]


def has_cookie() -> bool:
    return bool(settings.ipb_member_id and settings.ipb_pass_hash)


def _saved_cookies() -> Dict[str, str]:
    return {k: getattr(settings, k) for k in ("ipb_member_id", "ipb_pass_hash", "igneous")}


def _cookie_header(cookies: Dict[str, str]) -> str:
    return "; ".join(f"{k}={v}" for k, v in cookies.items() if v)


async def _request(method: str, url: str, **kw) -> httpx.Response:
    """所有對外請求共用：序列化並保持最小間隔。不自動轉址，避免 cookie 外送。"""
    global _last_request
    async with _lock:
        wait = settings.request_interval - (time.monotonic() - _last_request)
        if wait > 0:
            await asyncio.sleep(wait)
        try:
            async with httpx.AsyncClient(timeout=20, follow_redirects=False) as c:
                return await c.request(method, url, **kw)
        except httpx.HTTPError as e:
            raise EHError(f"連線失敗：{type(e).__name__}") from e
        finally:
            _last_request = time.monotonic()


async def _get_listing(site: str, q: str, trial: Dict[str, str] | None = None,
                       after: int | None = None) -> str:
    """取搜尋頁 HTML，並把 ExHentai 的「空白」轉成明確的 AuthError。

    trial 為尚未儲存的 cookie：只用於這次連線，不寫入設定。
    after 為上一頁最後一筆的 gid，用來取得下一頁。
    """
    headers = {"User-Agent": UA}
    cookies = trial or _saved_cookies()
    if site == "exhentai":
        if not (cookies["ipb_member_id"] and cookies["ipb_pass_hash"]):
            raise AuthError("尚未設定 ExHentai cookie（請到設定頁貼上）")
        headers["Cookie"] = _cookie_header(cookies)

    params = {}
    if q:
        params["f_search"] = q
    if after:
        params["next"] = str(after)
    r = await _request("GET", f"{SITES[site]}/", params=params, headers=headers)

    if site == "exhentai":
        issued = r.cookies.get("igneous")
        if issued == "mystery":
            raise AuthError("此帳號沒有 ExHentai 的瀏覽權限（igneous=mystery）")
        if issued and issued != cookies["igneous"]:
            if trial is None:
                settings.igneous = issued  # 不寫檔：存檔的值會蓋過 .env，換帳號時會配錯
            if not r.content:
                headers["Cookie"] = _cookie_header({**cookies, "igneous": issued})
                r = await _request("GET", f"{SITES[site]}/", params=params, headers=headers)
        if r.is_redirect or (r.status_code == 200 and not r.content.strip()):
            raise AuthError("ExHentai 回傳空白頁：cookie 無效或已過期，請重新登入後更新")

    if r.status_code != 200:
        raise EHError(f"{site} 回應 HTTP {r.status_code}")
    if "temporarily banned" in r.text[:2000]:
        raise EHError(f"{site} 已暫時封鎖此 IP（請求過於頻繁），請稍後再試")
    return r.text


async def search_keys(site: str, q: str, page: int = 1) -> List[Key]:
    """搜尋 → 該頁的 (gid, token)，維持站方排序。站方只能從前一頁接續，因此逐頁取得。"""
    cache_key = f"search/{site}/{page}/{q.strip().lower()}"
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached
    after = None
    if page > 1:
        previous = await search_keys(site, q, page - 1)
        if len(previous) < PAGE_SIZE:
            return []
        after = previous[-1][0]
    html = await _get_listing(site, q, after=after)
    keys = list(dict.fromkeys((int(g), t) for g, t in _GALLERY_RE.findall(html)))
    if not keys and page == 1 and not _NO_HITS_RE.search(html):
        raise EHError(f"{site} 搜尋頁無法解析（版面可能已變更）")
    _cache_set(cache_key, keys)
    return keys


async def find_keys(site: str, q: str, terms: str = "", page: int = 1) -> Tuple[List[Key], bool]:
    """search_keys 加上繁簡展開與退階搜尋（見 query.rounds）。

    terms 為每次都附加的條件。回傳 (該頁結果, 是否可能還有下一頁)。
    """
    for variants in query.rounds(q):
        texts = [f"{v} {terms}".strip() for v in variants]
        if any([await search_keys(site, t) for t in texts]):
            pages = [await search_keys(site, t, page) for t in texts]
            return list(dict.fromkeys(k for p in pages for k in p)), any(len(p) >= PAGE_SIZE for p in pages)
    return [], False


async def download_cover(url: str) -> Tuple[bytes, str] | None:
    """下載封面 → (內容, 副檔名)；沒有封面時回 None。"""
    if not re.match(r"https://(?:[\w-]+\.)?ehgt\.org/", url or ""):
        return None
    r = await _request("GET", url, headers={"User-Agent": UA})
    if r.status_code != 200:
        raise EHError(f"封面下載失敗：HTTP {r.status_code}")
    kind = r.headers.get("content-type", "").split(";")[0].removeprefix("image/")
    return r.content, {"jpeg": "jpg"}.get(kind, kind or "jpg")


async def check_site(site: str, trial: Dict[str, str] | None = None) -> int:
    """實際連線一次，回傳首頁可見的 gallery 數；失敗時 raise。"""
    html = await _get_listing(site, "", trial)
    return len(set(_GALLERY_RE.findall(html)))


def extra_excluded_tags() -> List[str]:
    return [t for t in settings.extra_excluded_tags.split(",") if t]


def active_excluded_tags() -> set:
    """目前生效的排除標籤：內建規則（可關閉）＋使用者自訂。"""
    tags = set(extra_excluded_tags())
    if settings.built_in_exclusions:
        tags |= BUILT_IN_EXCLUDED_TAGS
    return tags


def is_excluded(g: dict) -> bool:
    """自訂標籤可帶命名空間（female:xxx 只比對該命名空間）或不帶（比對全部）。"""
    active = active_excluded_tags()
    for tag in g.get("tags") or []:
        name = tag.split(":", 1)[-1]
        if name in active or tag in active:
            return True
    return False


async def galleries(keys: List[Key]) -> List[dict]:
    """官方 gdata API → gallery 資料；查無或被排除的不會出現在結果中。"""
    missing = [k for k in keys if _cache_get(f"g/{k[0]}/{k[1]}") is None]
    for i in range(0, len(missing), GDATA_MAX):
        chunk = missing[i:i + GDATA_MAX]
        r = await _request("POST", API_URL, headers={"User-Agent": UA}, json={
            "method": "gdata", "gidlist": [list(k) for k in chunk], "namespace": 1})
        if r.status_code != 200:
            raise EHError(f"E-Hentai API 回應 HTTP {r.status_code}")
        try:
            rows = r.json()["gmetadata"]
        except (ValueError, KeyError) as e:
            raise EHError("E-Hentai API 回應格式異常") from e
        by_gid = {row.get("gid"): row for row in rows}
        for gid, token in chunk:
            row = by_gid.get(gid) or {"error": "missing"}
            _cache_set(f"g/{gid}/{token}", row)
    found = [_cache_get(f"g/{g}/{t}") for g, t in keys]
    return [g for g in found if g and not g.get("error") and not is_excluded(g)]


def excluded_count(keys: List[Key]) -> int:
    """已由 galleries() 取得的資料中，有幾筆被排除規則隱藏。"""
    return sum(is_excluded(_cache_get(f"g/{g}/{t}") or {}) for g, t in keys)


async def gallery(key: Key) -> dict | None:
    """單筆；查無回 None，被排除則 raise。"""
    rows = await galleries([key])
    if rows:
        return rows[0]
    raw = _cache_get(f"g/{key[0]}/{key[1]}")
    if raw and not raw.get("error"):
        raise ExcludedError("此 gallery 帶有排除標籤，不予提供（排除清單見設定頁）")
    return None

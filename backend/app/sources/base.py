"""Canonical schema — 與 comic-metadata-syncer 完全相同的 23 個欄位。

gallery 與漫畫同屬一類，client 可直接沿用 comic 的整合程式碼。
E-Hentai 特有的資料（語言、角色、頁數、上傳者…）放在 `infobox`。
空值規則：str -> ""、num -> None、list -> []。
"""
import html
from collections import defaultdict
from datetime import datetime, timezone

from rapidfuzz import fuzz

from ..clients import query
from ..clients.eh import SITES


def empty_detail(source: str) -> dict:
    """Return an all-empty canonical detail for a given source."""
    return {
        "source": source,
        "id": "",
        "url": "",
        "match_score": 0,
        "title_cn": "",
        "title_native": "",
        "summary": "",
        "serialization_start_date": "",
        "first_volume_date": "",
        "cover": "",
        "platform": "",
        "authors": [],
        "artists": [],
        "publisher": "",
        "magazine": "",
        "isbn": "",
        "alt_titles": [],
        "volumes": "",
        "chapters": "",
        "status": "",
        "tags": [],
        "rating": {"score": None, "rank": None, "total": None},
        "infobox": {},
    }


class BaseSource:
    """所有來源的共同介面。新來源至少要實作 details、full、check。

    details / full 回傳 canonical detail（以 self.empty() 為底填入），`tags` 使用
    "命名空間:名稱" 格式，並須略過 eh.is_excluded(detail) 為真的作品。
    無法取得資料時 raise eh.EHError（憑證問題用 eh.AuthError）。
    """
    NAME = ""
    REQUIRES_KEY = False

    def ready(self) -> bool:
        return True

    async def details(self, q: str, limit: int, page: int = 1) -> list[dict]:
        """搜尋；查無結果時回 [self.empty()]。"""
        raise NotImplementedError

    async def full(self, item_id: str) -> dict:
        """以 id 直取；查無時回 self.empty()。"""
        raise NotImplementedError

    async def check(self) -> int:
        """實際連線一次，回傳可見的作品數。"""
        raise NotImplementedError

    async def search(self, q: str, limit: int, page: int = 1) -> list[dict]:
        """preview 項目；預設由 details 轉換。"""
        return [{
            "source": self.NAME, "id": d["id"], "url": d["url"], "cover": d["cover"] or None,
            "title_cn": d["title_cn"] or None, "title_native": d["title_native"] or None,
            "score": d["match_score"], "overview": d["summary"][:200], "aliases": d["alt_titles"],
        } for d in await self.details(q, limit, page) if d["id"]]

    def empty(self, error: str = "") -> dict:
        """error 放進 infobox，讓 client 能分辨「查無結果」與「來源失敗」。"""
        d = empty_detail(self.NAME)
        if error:
            d["infobox"] = {"error": error}
        return d


def _titles(g: dict) -> tuple[str, str]:
    """(日文／原文標題, 羅馬字／英文標題)；API 回傳的標題含 HTML entity。"""
    return html.unescape(g.get("title_jpn") or ""), html.unescape(g.get("title") or "")


def _chinese_title(g: dict) -> str:
    """中文翻譯作品的中文標題，通常是 "羅馬字 | 中文" 的後段。"""
    if "language:chinese" not in (g.get("tags") or []):
        return ""
    return next((s for s in reversed(query.segments(_titles(g)[1])) if query.is_chinese(s)), "")


def score(q: str, g: dict) -> float:
    text = query.fold(query.split(q)[0].replace('"', " ").strip())
    if not text:
        return 100.0  # 純標籤條件：站方已精確過濾
    best = 0.0
    for t in _titles(g):
        for cand in (t, query.strip_notes(t), *query.segments(t)):
            if cand:
                cand = query.fold(cand)
                best = max(best, fuzz.WRatio(text, cand), 90.0 if text in cand else 0.0)
    return round(best, 1)


def _posted(g: dict) -> str:
    try:
        return datetime.fromtimestamp(int(g["posted"]), timezone.utc).strftime("%Y-%m-%d")
    except (KeyError, ValueError):
        return ""


def _id_url(g: dict, source: str) -> tuple[str, str]:
    gid, token = g["gid"], g["token"]
    return f"{gid}-{token}", f"{SITES[source]}/g/{gid}/{token}/"


def to_preview(g: dict, source: str, match: float) -> dict:
    native, latin = _titles(g)
    item_id, url = _id_url(g, source)
    return {
        "source": source,
        "id": item_id,
        "title_cn": _chinese_title(g) or None,
        "title_native": native or latin or None,
        "title_english": latin or None,
        "year": _posted(g)[:4],
        "url": url,
        "cover": g.get("thumb") or None,
        "score": match,
        "overview": "",
        "aliases": [],
        "hint": "",
    }


def to_detail(g: dict, source: str, match: float) -> dict:
    native, latin = _titles(g)
    item_id, url = _id_url(g, source)

    by_ns: dict[str, list[str]] = defaultdict(list)
    for t in g.get("tags") or []:
        ns, _, name = t.rpartition(":")
        by_ns[ns or "misc"].append(name)

    try:
        stars = float(g.get("rating") or 0)
    except ValueError:
        stars = 0.0

    d = empty_detail(source)
    d.update({
        "id": item_id,
        "url": url,
        "match_score": match,
        "title_cn": _chinese_title(g),
        "title_native": native or latin,
        "cover": g.get("thumb") or "",
        "platform": g.get("category") or "",
        "authors": by_ns.get("artist", []),
        "artists": by_ns.get("artist", []),
        "publisher": "、".join(by_ns.get("group", [])),
        "alt_titles": [latin] if latin and latin != native else [],
        "tags": list(g.get("tags") or []),
        # 站方為 5 分制，換算成家族統一的 10 分制
        "rating": {"score": round(stars * 2, 1) if stars else None, "rank": None, "total": None},
        "infobox": {
            "languages": by_ns.get("language", []),
            "parodies": by_ns.get("parody", []),
            "characters": by_ns.get("character", []),
            "groups": by_ns.get("group", []),
            "pages": int(g.get("filecount") or 0) or None,
            "filesize": g.get("filesize"),
            "uploader": g.get("uploader") or "",
            "posted": _posted(g),
            "expunged": bool(g.get("expunged")),
            "tags_by_namespace": dict(by_ns),
        },
    })
    return d

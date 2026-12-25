"""搜尋語言限制。站方的帳號設定不會套用到本服務，因此由這裡自行加上條件。"""
from typing import List

from ..config import settings

LANGUAGES = ("japanese", "chinese", "english", "korean", "dutch", "french", "german", "hungarian",
             "italian", "polish", "portuguese", "russian", "spanish", "thai", "vietnamese")
OTHER = "other"
AVAILABLE = (*LANGUAGES, OTHER)

# 同樣位於 language: 命名空間，但不代表語言
_NOT_A_LANGUAGE = {"translated", "rewrite", "speechless", "text cleaned", "textless narrative"}


def selected() -> List[str]:
    """要顯示的語言；空清單代表不限。"""
    return [x for x in settings.search_languages.split(",") if x]


def normalize(values: List[str]) -> str:
    """寫入設定用；全選等同不限。未知的語言會 raise ValueError。"""
    chosen = {v.strip().lower() for v in values if v.strip()}
    unknown = sorted(chosen - set(AVAILABLE))
    if unknown:
        raise ValueError(f"未知語言: {unknown}（可用: {list(AVAILABLE)}）")
    return "" if len(chosen) == len(AVAILABLE) else ",".join(x for x in AVAILABLE if x in chosen)


def search_terms() -> str:
    """附加到搜尋字串的條件，讓站方先行過濾，避免佔用每頁 25 筆的名額。"""
    chosen = selected()
    if not chosen:
        return ""
    if "japanese" in chosen or OTHER in chosen:
        # 日文原作常沒有語言標籤，只能反過來排除其他語言
        return " ".join(f"-language:{x}$" for x in LANGUAGES if x not in chosen and x != "japanese")
    if len(chosen) == 1:
        return f"language:{chosen[0]}$"
    return " ".join(f"~language:{x}$" for x in chosen)


def detect(tags: List[str]) -> List[str]:
    """沒有語言標籤視為日文，清單以外的語言視為 other。"""
    names = [t.split(":", 1)[1] for t in tags or [] if t.startswith("language:")]
    langs = [n if n in LANGUAGES else OTHER for n in names if n not in _NOT_A_LANGUAGE]
    return list(dict.fromkeys(langs)) or ["japanese"]


def matches(g: dict) -> bool:
    """處理無法寫成搜尋條件的部分（見 detect）。"""
    chosen = selected()
    return not chosen or bool(set(detect(g.get("tags"))) & set(chosen))

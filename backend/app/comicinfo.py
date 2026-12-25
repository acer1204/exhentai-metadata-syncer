"""canonical detail → ComicInfo.xml，供 Komga / Kavita 等漫畫軟體讀取。"""
import re
from xml.etree import ElementTree as ET

from .clients import language, query

_ISO = {"japanese": "ja", "chinese": "zh", "english": "en", "korean": "ko", "dutch": "nl", "french": "fr",
        "german": "de", "hungarian": "hu", "italian": "it", "polish": "pl", "portuguese": "pt",
        "russian": "ru", "spanish": "es", "thai": "th", "vietnamese": "vi"}
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")


def display_title(d: dict) -> str:
    """去掉社團、展會等附註後的標題；中文優先。"""
    full = d["title_cn"] or d["title_native"]
    return query.strip_notes(full) or full


def build(d: dict) -> bytes:
    info = d["infobox"]
    title = display_title(d)
    others = [t for t in (query.strip_notes(x) for x in (d["title_native"], *d["alt_titles"])) if t and t != title]
    year, month, day = (info.get("posted") or "--").split("-")
    score = d["rating"]["score"]
    fields = [  # 順序依照 ComicInfo.xml v2.1 schema
        ("Title", title),
        ("Series", title),
        ("AlternateSeries", others[0] if others else ""),
        ("Summary", d["summary"]),
        ("Notes", "\n".join(dict.fromkeys(t for t in (d["title_native"], *d["alt_titles"]) if t))),
        ("Year", year), ("Month", month.lstrip("0")), ("Day", day.lstrip("0")),
        ("Writer", ", ".join(d["authors"])),
        ("Penciller", ", ".join(d["artists"])),
        ("Publisher", d["publisher"]),
        ("Genre", d["platform"]),
        ("Tags", ", ".join(d["tags"])),
        ("Web", d["url"]),
        ("PageCount", info.get("pages") or ""),
        ("LanguageISO", _ISO.get(language.detect(d["tags"])[0], "")),
        ("Characters", ", ".join(info.get("characters") or [])),
        ("Teams", ", ".join(info.get("groups") or [])),
        ("SeriesGroup", ", ".join(info.get("parodies") or [])),
        ("AgeRating", "" if d["platform"] == "Non-H" else "Adults Only 18+"),
        ("CommunityRating", round(score / 2, 2) if score else ""),
    ]
    root = ET.Element("ComicInfo")
    for name, value in fields:
        text = _CONTROL_RE.sub("", str(value)).strip()
        if text:
            ET.SubElement(root, name).text = text
    ET.indent(root)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)

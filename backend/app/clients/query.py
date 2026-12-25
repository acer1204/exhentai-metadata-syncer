"""搜尋字串處理：繁簡展開、貼上整串標題時的退階搜尋、比對用正規化。

站方搜尋逐字比對：繁體查不到簡體標題，整串標題中的附註或標點也可能導致
查無結果，因此依序嘗試「原字串 → 去附註 → 再去標點」。
"""
import re
from typing import List, Tuple

from zhconv import convert

_NAMESPACES = ("language|parody|parodies|character|char|group|circle|creator|artist|cosplayer|"
               "male|m|female|f|mixed|x|other|o|reclass|location|loc|"
               "uploader|uploaduid|gid|title|tag|weak|comment|favnote")
# language:chinese、artist:"foo bar$"、-female:xxx；只認已知命名空間，避免誤判 "Re:Zero"
_QUALIFIER_RE = re.compile(rf'(?<!\S)[-~]?(?:{_NAMESPACES}):(?:"[^"]*"\$?|\S+)', re.I)
# 標題裡成對的 "-副標題-"；站方會把開頭的 - 當成排除條件，需先拆掉
_DASHED_RE = re.compile(r"(?<!\S)-([^-\n]+)-(?!\S)")
# 使用者輸入的排除條件：-word、-"some phrase"
_EXCLUDE_RE = re.compile(r'(?<!\S)-(?:"[^"]*"|[^\s\-"]\S*)')
# [社團 (作者)]、(C99)、{譯者} 等標題附註
_BRACKETS_RE = re.compile(r"\[[^\]]*\]|\([^)]*\)|\{[^}]*\}")
_LENTICULAR_RE = re.compile(r"【[^】]*】")
# 只剩集數（第10巻、vol.2）不足以當作標題
_VOLUME_RE = re.compile(r"(?:第|[巻卷話话集]|vol|[\W\d_])+", re.I)
_SYMBOLS_RE = re.compile(r"[\W_]+")
_HAN_RE = re.compile(r"[\u4e00-\u9fff]")
_KANA_HANGUL_RE = re.compile(r"[\u3040-\u30ff\uac00-\ud7af]")


def _squash(text: str) -> str:
    return " ".join(text.split())


def split(q: str) -> Tuple[str, List[str]]:
    """拆成 (標題文字, 標籤與排除條件)。"""
    quals = _QUALIFIER_RE.findall(q)
    text = _DASHED_RE.sub(r"\1", _QUALIFIER_RE.sub(" ", q))
    return _squash(_EXCLUDE_RE.sub(" ", text)), quals + _EXCLUDE_RE.findall(text)


def strip_notes(title: str) -> str:
    """去掉附註。【】多半也是附註，但有些作品的標題本身就寫在裡面。"""
    text = _squash(_BRACKETS_RE.sub(" ", title))
    bare = _squash(_LENTICULAR_RE.sub(" ", text))
    return bare if _VOLUME_RE.sub("", bare) else _squash(re.sub("[【】]", " ", text))


def segments(title: str) -> List[str]:
    """去附註後，把 "羅馬字 | 中文" 這類多語標題拆開。"""
    return [s for s in map(_squash, strip_notes(title).split("|")) if s]


def is_chinese(text: str) -> bool:
    """含漢字且不含假名、韓文。"""
    return bool(_HAN_RE.search(text)) and not _KANA_HANGUL_RE.search(text)


def fold(text: str) -> str:
    """比對用：統一為簡體小寫，讓繁簡標題能互相比對。"""
    return convert(text, "zh-cn").lower()


def _scripts(text: str) -> List[str]:
    """繁簡兩種寫法；含假名或韓文時不轉換。"""
    if not is_chinese(text):
        return [text]
    return list(dict.fromkeys([text, convert(text, "zh-cn"), convert(text, "zh-tw")]))


def rounds(q: str) -> List[List[str]]:
    """依序嘗試的搜尋字串；前一輪有結果就不需要下一輪。"""
    text, quals = split(q)
    core = strip_notes(text)
    forms = [text] + [f for f in (core, _squash(_SYMBOLS_RE.sub(" ", core or text))) if f]
    # 站方逐字比對連空格都算：「姪 続」查不到「姪続」，補一輪去空格
    forms += [f.replace(" ", "") for f in (text, core) if " " in f]
    return [[" ".join([v, *quals]).strip() for v in _scripts(f)] for f in dict.fromkeys(forms)]

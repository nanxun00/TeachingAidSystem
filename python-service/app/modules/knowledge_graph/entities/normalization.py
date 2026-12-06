"""知识点名称的规范化、别名拆分与轻量相似度。

规范化只用于比较、去重和生成确定性 ID，不改写对外展示的规范名称。展示名保留
原始大小写与措辞，别名单独记录，避免合并后丢失教师熟悉的叫法。
"""

from __future__ import annotations

import re
import unicodedata
from typing import Final

# 章节/小节标题常见前缀：第 3 章、3.2、三、、（二）、IV.
_HEADING_PREFIX: Final = re.compile(
    r"^\s*(?:"
    r"第[一二三四五六七八九十百零〇\d]+[章节讲课部篇]"
    r"|\d+(?:[.．]\d+)*[.．、)）]?"
    r"|[（(][一二三四五六七八九十百零〇\d]+[）)]"
    r"|[一二三四五六七八九十]+[、.]"
    r"|[IVXivx]+[.、]"
    r")\s*"
)

_TRAILING_PUNCT: Final = "：:，,。.、；;！!？?～~… \t"
_KEY_DROP: Final = frozenset(
    " \t\r\n\u3000：:，,。.、；;！!？?～~…·（）()【】[]〈〉《》<>\"'“”‘’-－_/\\|+*"
)

MAX_TERM_LENGTH: Final = 24

# 通用词和虚词不能作为知识点名称候选；单字只排除高频功能字。
STOP_TERMS: Final[frozenset[str]] = frozenset(
    {
        "本章",
        "本节",
        "小结",
        "总结",
        "练习",
        "习题",
        "思考题",
        "参考文献",
        "目录",
        "前言",
        "引言",
        "概述",
        "复习",
        "例题",
        "作业",
        "本课程",
        "课程",
        "目标",
        "要求",
        "重点",
        "难点",
        "举例",
        "注意",
        "说明",
        "结论",
        "问题",
        "内容",
        "部分",
        "情况",
        "过程",
        "方式",
        "时间",
        "时候",
        "方法",
        "我们",
        "它们",
    }
)
_SINGLE_CHAR_BLOCKLIST: Final[frozenset[str]] = frozenset(
    "的了和与及或等其这那该本此各首末中上下时后前为是在有可以对由从到每并也都就"
    "还又但而则若因此所以更最太将已被把给让使它们他她我你大小多少"
)
_CJK: Final = re.compile(r"[\u4e00-\u9fff]")
_LATIN_WORD: Final = re.compile(r"[A-Za-z][A-Za-z0-9_\-]*")

_ALIAS_PATTERNS: Final[tuple[re.Pattern[str], ...]] = (
    re.compile(r"^(?P<name>[^（(]+)[（(]\s*(?:简称|缩写为|又称|亦称|又名|俗称)[:：]?\s*(?P<alias>[^）)]{1,30})[）)]"),
    re.compile(r"^(?P<name>[^（(]+)[（(]\s*(?P<alias>[A-Za-z][A-Za-z0-9 \-]{1,29})\s*[）)]"),
    re.compile(r"^(?P<name>[^，,。；;]{1,40})[，,](?:又称|亦称|又名|简称)(?P<alias>[^，,。；;]{1,30})$"),
)


def strip_heading_prefix(text: str) -> str:
    """去掉“第 3 章”“3.2”“一、”等编号，保留标题正文。"""
    return _HEADING_PREFIX.sub("", text).strip()


def normalize_display_name(text: str) -> str:
    """生成用于展示的规范名称：去编号、压缩空白、去首尾标点。

    只做 NFC 归一化，保留全角括号等原始写法；比较用的 `name_key` 才做 NFKC。
    """
    collapsed = re.sub(r"\s+", " ", unicodedata.normalize("NFC", text)).strip()
    stripped = strip_heading_prefix(collapsed)
    return stripped.strip(_TRAILING_PUNCT) or collapsed.strip(_TRAILING_PUNCT)


def name_key(text: str) -> str:
    """生成比较键：NFKC、大小写折叠并删除空白与标点，只用于判等和 ID。"""
    normalized = unicodedata.normalize("NFKC", text).casefold()
    return "".join(ch for ch in normalized if ch not in _KEY_DROP)


def split_name_and_aliases(text: str) -> tuple[str, tuple[str, ...]]:
    """把“最短路径（Dijkstra）”“又称…”拆成规范名与别名。"""
    cleaned = normalize_display_name(text)
    for pattern in _ALIAS_PATTERNS:
        match = pattern.match(cleaned)
        if match is None:
            continue
        name = normalize_display_name(match.group("name"))
        alias = match.group("alias").strip().strip(_TRAILING_PUNCT)
        if name and alias and name_key(alias) != name_key(name):
            return name, (alias,)
    return cleaned, ()


def contains_cjk(text: str) -> bool:
    """判断文本是否含中文字符，用于区分中文术语与纯拉丁缩写。"""
    return bool(_CJK.search(text))


def is_valid_term(text: str) -> bool:
    """判断候选是否为可进入图谱的术语，过滤空串、纯数字和功能字。"""
    cleaned = text.strip()
    if not cleaned or len(cleaned) > MAX_TERM_LENGTH:
        return False
    if cleaned in STOP_TERMS:
        return False
    # “本章小结”“本节要点”一类结构标签不是知识点。
    if cleaned.startswith(("本章", "本节", "本讲", "本篇", "本篇小结")):
        return False
    if len(cleaned) == 1:
        if cleaned in _SINGLE_CHAR_BLOCKLIST or not _CJK.match(cleaned):
            return False
        return True
    if not (_CJK.search(cleaned) or _LATIN_WORD.match(cleaned)):
        return False
    # 纯数字、日期、页码等不含语义字符的片段不作为术语。
    if not any(_CJK.match(ch) or ch.isalpha() for ch in cleaned):
        return False
    return True


def term_tokens(text: str) -> frozenset[str]:
    """产生比较用词元：中文按二元组切分，英文按单词切分。"""
    normalized = unicodedata.normalize("NFKC", text).casefold()
    tokens: set[str] = set()
    cjk_only = "".join(ch for ch in normalized if _CJK.match(ch))
    if len(cjk_only) == 1:
        tokens.add(cjk_only)
    for index in range(len(cjk_only) - 1):
        tokens.add(cjk_only[index : index + 2])
    tokens.update(match.group(0) for match in _LATIN_WORD.finditer(normalized))
    return frozenset(tokens)


def dice_similarity(left: str, right: str) -> float:
    """按词元集合计算 Dice 系数；完全相同返回 1.0，一方为空返回 0.0。"""
    left_tokens, right_tokens = term_tokens(left), term_tokens(right)
    if not left_tokens or not right_tokens:
        return 0.0
    overlap = len(left_tokens & right_tokens)
    return round(2 * overlap / (len(left_tokens) + len(right_tokens)), 4)


def contains_term(haystack: str, needle: str) -> bool:
    """判断问题文本是否直接包含知识点名称或别名（忽略大小写与标点）。"""
    key = name_key(needle)
    return bool(key) and key in name_key(haystack)

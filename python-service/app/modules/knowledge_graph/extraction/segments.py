"""把文档块正文切成适合规则抽取的句子与标题。

切分保持原文顺序与标点，只用于定位候选，不回写原文。标题识别覆盖 Markdown
标题和“第 3 章”“3.2”“一、”“（二）”等常见教材编号。
"""

from __future__ import annotations

import re
from typing import Final

_SENTENCE_SEPARATORS: Final = re.compile(r"(?<=[。！？!?；;])")
_MARKDOWN_HEADING: Final = re.compile(r"^\s{0,3}#{1,6}\s+(?P<title>.+?)\s*#*\s*$")
_NUMBERED_HEADING: Final = re.compile(
    r"^\s*(?:"
    r"第[一二三四五六七八九十百零〇\d]+[章节讲课篇]"
    r"|\d+(?:[.．]\d+){0,3}[.．、]?\s+"
    r"|\d+(?:[.．]\d+)+[.．、]?"
    r"|[一二三四五六七八九十]+、"
    r"|[（(][一二三四五六七八九十\d]+[）)]"
    r")\s*(?P<title>.+)$"
)
_TERMINAL_PUNCT: Final = "。！？!?；;：:，,"
_MAX_HEADING_LENGTH: Final = 40
# 中文正文里夹在 CJK 与其它字符之间的空格通常是排版习惯，匹配前去掉。
_SPACE_AROUND_CJK: Final = re.compile(r"(?<=[\u4e00-\u9fff])\s+|\s+(?=[\u4e00-\u9fff])")


def normalize_spacing(text: str) -> str:
    """去掉紧邻中文字符的空格，使“IP 地址”“HTTPS 与 HTTP”能按句式匹配。"""
    return _SPACE_AROUND_CJK.sub("", text)


def split_sentences(text: str) -> list[str]:
    """按中英文句末标点切句，保留标点并丢弃空白片段。"""
    sentences: list[str] = []
    for line in text.splitlines():
        for piece in _SENTENCE_SEPARATORS.split(line):
            cleaned = piece.strip()
            if cleaned:
                sentences.append(cleaned)
    return sentences


def heading_title(line: str) -> str | None:
    """若整行是标题，返回去编号后的标题文本，否则返回 None。"""
    candidate = line.strip()
    if not candidate or len(candidate) > _MAX_HEADING_LENGTH:
        return None
    markdown = _MARKDOWN_HEADING.match(candidate)
    if markdown is not None:
        return markdown.group("title").strip() or None
    numbered = _NUMBERED_HEADING.match(candidate)
    if numbered is not None:
        title = numbered.group("title").strip()
        # 编号行必须以非句末标点结尾，否则更像正文列表项。
        if title and title[-1] not in _TERMINAL_PUNCT:
            return title
    return None


def split_heading_lines(text: str) -> tuple[list[str], str]:
    """拆出块内的标题行与剩余正文，供结构化候选使用。"""
    headings: list[str] = []
    body_lines: list[str] = []
    for line in text.splitlines():
        title = heading_title(line)
        if title is None:
            body_lines.append(line)
        else:
            headings.append(title)
    return headings, "\n".join(body_lines)

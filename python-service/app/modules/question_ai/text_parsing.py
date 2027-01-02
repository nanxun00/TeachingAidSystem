"""C1「AI 读取题目」的确定性规则解析（首版）。

对应 Java 五路契约 ``POST /paper/parse``：把教师粘贴的题目文本解析为
``questions`` / ``confidences`` / ``warnings`` / ``rawText``。

边界：
- 首版只处理结构清楚的文本（题号 + 题干 + 选项 + 答案）；不调用模型、不写库。
- 识别不了的字段留空并写入 warnings，不猜答案、不静默丢题。
- 置信度是规则完整度的提示，不是准确率。
- ``inferMeta`` 首版不参与推断：没有可以可信推断的模型或词典，元数据只取
  文本中明确写出的字段与 ``defaultPoint``。

后续在负责人确认归属、字段缺省值及上限后，再接入 HTTP 路由与（按需的）模型。
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.schemas.ai_contracts import ParseRequest, ParseResponse

MAX_TEXT_CHARS = 20_000
DEFAULT_SCORE = 5

_TYPE_LABELS = {
    "单项选择题": "single",
    "多项选择题": "multi",
    "单选题": "single",
    "多选题": "multi",
    "判断题": "judge",
    "简答题": "short",
    "填空题": "blank",
    "单选": "single",
    "多选": "multi",
    "判断": "judge",
    "简答": "short",
    "填空": "blank",
}

_TYPE_LABEL_PATTERN = "|".join(sorted(_TYPE_LABELS, key=len, reverse=True))

# 题型提示只从开头识别：括号型（【单选题】）或带冒号的前缀（判断题：）。
_TYPE_BRACKET = re.compile(
    r"^[ \t]*[【\[［（(][ \t]*(?P<label>" + _TYPE_LABEL_PATTERN + r")[ \t]*[】\]］）)][ \t]*[:：]?[ \t]*"
)
_TYPE_PREFIX = re.compile(
    r"^[ \t]*(?P<label>" + _TYPE_LABEL_PATTERN + r")[ \t]*[:：][ \t]*"
)

# 题号：1. / 1、/ 1．/ 1：/ 1） / （1） / 第1题：
_NUMBER_LINE = re.compile(
    r"^[ \t]*(?P<num>\d{1,3})[ \t]*[.．、:：)）][ \t]*(?P<rest>.*)$"
)
_PAREN_LINE = re.compile(
    r"^[ \t]*[（(][ \t]*(?P<num>\d{1,3})[ \t]*[)）][ \t]*(?P<rest>.*)$"
)
_CN_NUMBER_LINE = re.compile(
    r"^[ \t]*第[ \t]*(?P<num>\d{1,3})[ \t]*题[ \t]*[：:.．、]?[ \t]*(?P<rest>.*)$"
)
# 单独一行只有“单选题 / 判断题……”时是章节标题，不是题目。
_SECTION_TITLE = re.compile(
    r"^[ \t]*[（(【\[]?[ \t]*(?:" + _TYPE_LABEL_PATTERN + r"|选择题)[ \t]*[)）】\]]?[ \t]*$"
)

_ANSWER_MARK = re.compile(r"【[ \t]*(?:参考|正确)?[ \t]*答案[ \t]*】[ \t]*|(?:参考|正确)?[ \t]*答案[ \t]*[:：][ \t]*")
_META_CUT = re.compile(r"(?:解析|分析|知识点|分值|难度)[ \t]*[:：]")
_POINT_LABEL = re.compile(r"(?:所属[ \t]*)?(?:知识点|考点)[ \t]*[:：][ \t]*([^\n]+)")
_SCORE_LABEL = re.compile(r"(?:本题[ \t]*)?(?:满分|分值|共)[ \t]*[:：]?[ \t]*(\d+(?:\.\d+)?)[ \t]*分?")
_SCORE_BRACKET = re.compile(r"[（(【\[［][ \t]*(?:本题[ \t]*)?(?:共[ \t]*)?(\d+(?:\.\d+)?)[ \t]*分[ \t]*[）)】\]］]")

# 选项：A. / A、/ A：/ A) / （A），要求前后不紧贴字母数字。
_OPTION_MARK = re.compile(
    r"(?<![A-Za-z0-9])(?:[（(][ \t]*(?P<letter1>[A-Ha-h])[ \t]*[)）]|(?P<letter2>[A-Ha-h])[ \t]*[.．、:：)）])[ \t]*"
)

_TRUE_TOKENS = {"正确", "对", "√", "T", "TRUE", "1", "是"}
_FALSE_TOKENS = {"错误", "错", "×", "F", "FALSE", "0", "否"}


@dataclass
class _Parsed:
    question: dict[str, object]
    confidence: float
    warnings: list[str]


def _to_number(text: str) -> int | float:
    value = float(text)
    return int(value) if value.is_integer() else value


def _compact(text: str) -> str:
    """把多行 / 多空格压成一行，保留文本内容。"""
    return " ".join(text.split())


def _take_type_hint(content: str) -> tuple[str | None, str]:
    m = _TYPE_BRACKET.match(content) or _TYPE_PREFIX.match(content)
    if not m:
        return None, content
    return _TYPE_LABELS[m.group("label")], content[m.end():]


def _take_score(content: str) -> tuple[object, str, bool]:
    """从文本里抠掉一个分值标记；返回 (score, 去掉标记的文本, 是否明确)。"""
    m = _SCORE_LABEL.search(content) or _SCORE_BRACKET.search(content)
    if not m:
        return DEFAULT_SCORE, content, False
    text = content[:m.start()] + " " + content[m.end():]
    return _to_number(m.group(1)), text, True


def _take_point(content: str) -> tuple[str, str, bool]:
    m = _POINT_LABEL.search(content)
    if not m:
        return "", content, False
    value = m.group(1).strip().strip("，,；;。 ")
    text = content[:m.start()] + " " + content[m.end():]
    return value, text, True


def _read_answer(tail: str) -> str:
    """读答案：第一条非空行起，遇到“解析 / 知识点 / 分值 / 难度”就停。"""
    collected: list[str] = []
    for raw_line in tail.splitlines():
        line = raw_line.strip()
        if not line:
            if collected:
                break
            continue
        next_answer = _ANSWER_MARK.search(line)
        if next_answer:
            line = line[:next_answer.start()].strip()
            if not line:
                break
        cut = _META_CUT.search(line)
        if cut:
            line = line[:cut.start()].strip()
            if not line:
                break
        if not line:
            break
        collected.append(line)
    return _compact(" ".join(collected))


def _split_options(text: str) -> tuple[list[str], str]:
    """从题干区找从 A 开始的连续选项字母；返回 (选项, 题干)。"""
    matches = list(_OPTION_MARK.finditer(text))
    best: list[re.Match[str]] = []

    for start_index, first in enumerate(matches):
        if _letter(first) != "A":
            continue
        chain = [first]
        expected = "B"
        for candidate in matches[start_index + 1:]:
            letter = _letter(candidate)
            if letter == expected:
                chain.append(candidate)
                expected = chr(ord(expected) + 1)
            elif letter == "A":
                break
        if len(chain) > len(best):
            best = chain

    if len(best) < 2:
        return [], text

    options: list[str] = []
    for index, match in enumerate(best):
        end = best[index + 1].start() if index + 1 < len(best) else len(text)
        option = _compact(text[match.end():end])
        options.append(option)
    stem = text[:best[0].start()].strip()
    return options, stem


def _letter(match: re.Match[str]) -> str:
    return (match.group("letter1") or match.group("letter2") or "").upper()


def _normalize_judge(value: str) -> str | None:
    token = value.strip().strip("。 .").upper()
    if token in _TRUE_TOKENS:
        return "正确"
    if token in _FALSE_TOKENS:
        return "错误"
    return None


def _normalize_choice_answer(qtype: str, raw: str, options: list[str]) -> tuple[str, str | None]:
    """返回 (规范答案, 问题描述)。问题描述非空表示歧义/越界，答案按原值保留。"""
    if qtype == "single":
        m = re.fullmatch(r"[ \t]*[（(]?[ \t]*([A-Ha-h])[ \t]*[)）]?[ \t]*", raw)
        if not m:
            return raw, "单选题答案不是单个选项字母"
        letter = m.group(1).upper()
        if ord(letter) - ord("A") >= len(options):
            return letter, "答案字母超出选项范围"
        return letter, None

    # multi：把 A、B、D / ABD / A,B,D 统一成 A,B,D
    body = raw.strip()
    if not body:
        return raw, None
    letters = [c.upper() for c in re.findall(r"[A-Ha-h]", body)]
    leftovers = re.sub(r"[A-Ha-h]", "", body)
    leftovers = re.sub(r"[\s,，、;；.。()（）]", "", leftovers)
    if not letters or leftovers:
        return raw, "多选题答案无法识别"
    if any(ord(c) - ord("A") >= len(options) for c in letters):
        return raw, "答案字母超出选项范围"
    return ",".join(sorted(set(letters), key=ord)), None


def _looks_like_multi_answer(answer: str, option_count: int) -> bool:
    """答案是否明确由多个选项字母组成（如 ABC / A、B、C / A,B,C）。

    “A或B”这类不确定/歧义写法不算——它仍按单选题的歧义处理，交给人工复核。
    """
    body = re.sub(r"[\s,，、;；.。()（）]", "", answer.strip())
    if len(body) < 2 or not re.fullmatch(r"[A-Ha-h]+", body):
        return False
    letters = {c.upper() for c in body}
    return len(letters) >= 2 and all(ord(c) - ord("A") < option_count for c in letters)


def _parse_block(number: str | None, content: str, default_point: str) -> _Parsed:
    work = content.strip()

    qtype, work = _take_type_hint(work)
    score, work, score_explicit = _take_score(work)
    point, work, _ = _take_point(work)
    # 去掉分数 / 知识点后，题型提示可能才露出来（例如 “（5分）单选题：…”）
    if qtype is None:
        qtype, work = _take_type_hint(work.strip())

    marks = list(_ANSWER_MARK.finditer(work))
    answers: list[str] = []
    if marks:
        for mark in marks:
            answers.append(_read_answer(work[mark.end():]))
        work = work[:marks[0].start()]
    answer_raw = next((a for a in answers if a), "")
    distinct = sorted({a for a in answers if a})

    options, stem = _split_options(work)
    stem = _compact(stem).strip(" ：:：")

    warnings: list[str] = []
    label = f"第{number}题" if number else "本题"

    # ---- 题型 ----
    type_inferred = False
    if qtype is None:
        if len(options) >= 2:
            if _looks_like_multi_answer(answer_raw, len(options)):
                qtype = "multi"
                type_inferred = True
                warnings.append(f"{label}：未标注题型但答案含多个选项字母，按多选题处理，请确认")
            else:
                qtype = "single"
                type_inferred = True
        elif answer_raw and not options and _normalize_judge(answer_raw):
            qtype = "judge"
            type_inferred = True
        else:
            qtype = "short"
            type_inferred = True
    elif qtype == "single" and _looks_like_multi_answer(answer_raw, len(options)):
        # 题干也明确写了“单选题”，但答案是多字母：不能把它悄悄当单选判错。
        qtype = "multi"
        type_inferred = True
        warnings.append(f"{label}：题干标注为单选但答案含多个选项字母，按多选题处理，请确认")

    if qtype == "blank":
        # 首版不专门支持填空题；按简答题保留内容，交人工确认
        qtype = "short"
        warnings.append(f"{label}：填空题暂按简答题保留，请人工确认")

    if not stem:
        # 别静默丢题：把剩余内容当题干保留，标为简答
        stem = _compact(work).strip()
        if not stem:
            stem = _compact(content)
        if qtype != "short":
            warnings.append(f"{label}：未能识别题干，请人工复核")
        qtype = "short"
        type_inferred = True

    # ---- 选项 / 答案校验 ----
    answer_out: str | bool | int | float = answer_raw
    missing_answer = not answer_raw

    if qtype == "single":
        if len(options) < 2:
            warnings.append(f"{label}：单选题缺少选项，需人工复核")
        if answer_raw:
            normalized, issue = _normalize_choice_answer("single", answer_raw, options)
            if issue:
                warnings.append(f"{label}：{issue}（原值：{answer_raw}），需人工复核")
                answer_out = answer_raw
            else:
                answer_out = normalized
    elif qtype == "multi":
        if len(options) < 2:
            warnings.append(f"{label}：多选题缺少选项，需人工复核")
        if answer_raw:
            normalized, issue = _normalize_choice_answer("multi", answer_raw, options)
            if issue:
                warnings.append(f"{label}：{issue}（原值：{answer_raw}），需人工复核")
                answer_out = answer_raw
            else:
                answer_out = normalized
    elif qtype == "judge":
        if answer_raw:
            normalized_judge = _normalize_judge(answer_raw)
            if normalized_judge is None and options and re.fullmatch(r"[A-Ha-h]", answer_raw.strip()):
                # 答案给的是选项字母（常见于 A. 正确 B. 错误），映射到选项文字
                idx = ord(answer_raw.strip().upper()) - ord("A")
                if 0 <= idx < len(options):
                    normalized_judge = _normalize_judge(options[idx])
            if normalized_judge is None:
                warnings.append(f"{label}：无法识别判断题答案（原值：{answer_raw}），需人工复核")
                answer_out = answer_raw
            else:
                answer_out = normalized_judge
    if missing_answer:
        warnings.append(f"{label}：未找到答案，需人工复核")
    if len(distinct) > 1:
        warnings.append(f"{label}：出现多个不一致的答案（{' / '.join(distinct)}），需人工复核")

    # ---- 知识点 / 分值缺省 ----
    point_out = point
    if not point_out:
        point_out = default_point.strip()
        if not point_out:
            warnings.append(f"{label}：未识别到知识点，已留空，请人工填写")
    if not score_explicit:
        warnings.append(f"{label}：未识别到分值，已按默认 {DEFAULT_SCORE} 分，请确认")

    # ---- 置信度：规则完整度提示，不是准确率 ----
    confidence = 0.95
    if type_inferred:
        confidence -= 0.05
    if not score_explicit:
        confidence -= 0.05
    if not point_out:
        confidence -= 0.10
    if qtype in ("single", "multi") and len(options) < 2:
        confidence -= 0.25
    if missing_answer:
        confidence -= 0.55
    elif any("需人工复核" in w for w in warnings):
        confidence -= 0.30
    confidence = max(0.05, round(confidence, 2))

    question: dict[str, object] = {
        "type": qtype,
        "point": point_out,
        "stem": stem,
        "options": options,
        "answer": answer_out,
        "score": score,
    }
    return _Parsed(question=question, confidence=confidence, warnings=warnings)


def _split_blocks(text: str) -> tuple[list[tuple[str | None, str]], str]:
    """优先按行首题号切题；没有题号时按空行/整段兜底。"""
    lines = text.splitlines()
    starts: list[tuple[int, str, str]] = []  # (line_index, number, rest)
    for index, line in enumerate(lines):
        m = _NUMBER_LINE.match(line) or _PAREN_LINE.match(line) or _CN_NUMBER_LINE.match(line)
        if m and not _SECTION_TITLE.match(m.group("rest")):
            starts.append((index, m.group("num"), m.group("rest")))

    if starts:
        blocks: list[tuple[str | None, str]] = []
        for i, (index, number, rest) in enumerate(starts):
            end = starts[i + 1][0] if i + 1 < len(starts) else len(lines)
            middle = "\n".join(lines[index + 1:end])
            content = rest + ("\n" + middle if middle else "")
            blocks.append((number, content))
        return blocks, "numbered"

    stripped = text.strip()
    if not stripped:
        return [], "empty"
    chunks = [chunk.strip() for chunk in re.split(r"\n[ \t]*\n", text) if chunk.strip()]
    if len(chunks) > 1:
        return [(None, chunk) for chunk in chunks], "paragraph"
    return [(None, stripped)], "raw"


def _numbering_warnings(blocks: list[tuple[str | None, str]]) -> list[str]:
    numbers = [int(n) for n, _ in blocks if n is not None and n.isdigit()]
    warnings: list[str] = []
    if not numbers:
        return warnings
    seen: set[int] = set()
    duplicates: list[int] = []
    for n in numbers:
        if n in seen and n not in duplicates:
            duplicates.append(n)
        seen.add(n)
    if duplicates:
        warnings.append("题号重复：" + "、".join(str(n) for n in duplicates) + "，请核对")
    expected = list(range(numbers[0], numbers[0] + len(numbers)))
    if numbers != expected:
        warnings.append("题号不连续：" + "、".join(str(n) for n in numbers) + "，请核对")
    return warnings


def parse_paper(request: ParseRequest) -> ParseResponse:
    """规则解析入口；只返回候选，不写库、不改正式状态。"""
    text = request.text
    raw_text = text

    if not text.strip():
        return ParseResponse.model_validate({
            "questions": [],
            "confidences": [],
            "warnings": ["文本为空，未解析到题目"],
            "rawText": raw_text,
        })

    if len(text) > MAX_TEXT_CHARS:
        return ParseResponse.model_validate({
            "questions": [],
            "confidences": [],
            "warnings": [
                f"文本过长（{len(text)} 字符，上限 {MAX_TEXT_CHARS}），本次未解析，请拆分后重试"
            ],
            "rawText": raw_text,
        })

    blocks, mode = _split_blocks(text)
    warnings: list[str] = []
    if mode == "paragraph":
        warnings.append(f"未识别到题号，按空行切分为 {len(blocks)} 题，请核对题序")
    elif mode == "raw":
        warnings.append("未识别到题号，整段按 1 题处理，请核对")
    warnings.extend(_numbering_warnings(blocks))

    questions: list[dict[str, object]] = []
    confidences: list[float] = []
    for number, content in blocks:
        parsed = _parse_block(number, content, request.default_point)
        questions.append(parsed.question)
        confidences.append(parsed.confidence)
        warnings.extend(parsed.warnings)

    return ParseResponse.model_validate({
        "questions": questions,
        "confidences": confidences,
        "warnings": warnings,
        "rawText": raw_text,
    })

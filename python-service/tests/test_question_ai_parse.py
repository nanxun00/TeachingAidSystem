"""C1 /paper/parse 规则解析：样例、缺省与异常边界。

样例为合成文本；不调用模型、不访问网络或数据库。
"""

import json
from pathlib import Path

from app.modules.question_ai.text_parsing import DEFAULT_SCORE, MAX_TEXT_CHARS, parse_paper
from app.schemas.ai_contracts import ParseRequest


def _parse(text: str, default_point: str = "", infer_meta: bool = True):
    return parse_paper(
        ParseRequest.model_validate(
            {"text": text, "defaultPoint": default_point, "inferMeta": infer_meta}
        )
    )


def _question(result, index=0):
    return result.questions[index].model_dump()


def test_contract_fixture_inline_single_choice() -> None:
    fixture = (
        Path(__file__).resolve().parents[1]
        / "docs/fixtures/contracts.json"
    )
    cases = json.loads(fixture.read_text(encoding="utf-8"))["cases"]
    sample = next(case for case in cases if case["path"] == "/paper/parse")

    result = _parse(sample["request"]["text"], sample["request"]["defaultPoint"])

    # 五路契约示例的题目字段应逐项解析出来（置信度是规则分，不拿示例值比）。
    assert [q.model_dump() for q in result.questions] == sample["expected_example"]["questions"]
    assert result.raw_text == sample["request"]["text"]
    assert len(result.confidences) == len(result.questions) == 1
    assert any("分值" in w for w in result.warnings)  # 没写分值，按默认 5 分并提示


def test_multiline_single_choice_with_score_and_point() -> None:
    text = (
        "1.（5分）下列关于栈的叙述中，正确的是（  ）\n"
        "A. 栈是先进先出\n"
        "B. 栈是后进先出\n"
        "C. 栈只能在队尾插入\n"
        "D. 栈只能在栈顶删除\n"
        "答案：B\n"
        "知识点：栈"
    )
    result = _parse(text, default_point="数据结构")

    assert _question(result) == {
        "type": "single",
        "point": "栈",
        "stem": "下列关于栈的叙述中，正确的是（ ）",
        "options": ["栈是先进先出", "栈是后进先出", "栈只能在队尾插入", "栈只能在栈顶删除"],
        "answer": "B",
        "score": 5,
    }
    assert result.warnings == []
    assert result.confidences == [0.9]
    assert result.raw_text == text


def test_judge_with_direct_answer_and_with_option_letters() -> None:
    direct = _parse("2. 栈是一种先进先出的数据结构。（ ）\n答案：错误\n（3分）\n知识点：栈")
    assert _question(direct)["type"] == "judge"
    assert _question(direct)["answer"] == "错误"
    assert _question(direct)["options"] == []
    assert _question(direct)["score"] == 3

    with_options = _parse(
        "1. 判断题：堆是优先级队列的一种实现。\nA. 正确\nB. 错误\n答案：A\n（2分）"
    )
    assert _question(with_options)["type"] == "judge"
    assert _question(with_options)["options"] == ["正确", "错误"]
    assert _question(with_options)["answer"] == "正确"


def test_short_answer_keeps_answer_text_and_metadata() -> None:
    text = (
        "3. 简述栈和队列的主要区别。\n"
        "答案：栈是后进先出，队列是先进先出。\n"
        "（10分）\n"
        "知识点：线性表"
    )
    result = _parse(text)

    assert _question(result) == {
        "type": "short",
        "point": "线性表",
        "stem": "简述栈和队列的主要区别。",
        "options": [],
        "answer": "栈是后进先出，队列是先进先出。",
        "score": 10,
    }
    assert result.warnings == []


def test_mixed_types_with_three_numbering_styles() -> None:
    text = (
        "1、 在数据结构中，与所使用的计算机无关的是数据的（ ）。\n"
        "A. 存储结构 B. 逻辑结构 C. 物理结构 D. 逻辑和存储结构\n"
        "答案：B\n\n"
        "2） 判断：哈夫曼树是带权路径长度最短的二叉树。（ ）\n"
        "答案：正确\n\n"
        "(3) 什么是算法？请写出算法的五个特性。\n"
        "参考答案：算法是解决问题的步骤；有穷性、确定性、可行性、输入、输出。"
    )
    result = _parse(text, default_point="数据结构")

    assert [q.type for q in result.questions] == ["single", "judge", "short"]
    assert [q.answer for q in result.questions] == [
        "B",
        "正确",
        "算法是解决问题的步骤；有穷性、确定性、可行性、输入、输出。",
    ]
    assert [q.point for q in result.questions] == ["数据结构"] * 3
    assert len(result.confidences) == 3
    assert result.raw_text == text
    assert not any("题号" in w for w in result.warnings)


def test_missing_answer_still_returns_question_with_warning() -> None:
    text = "1. 下列哪个不是线性表？\nA. 栈 B. 队列 C. 二叉树 D. 数组"
    result = _parse(text, default_point="数据结构")

    assert len(result.questions) == 1
    assert result.questions[0].type == "single"
    assert result.questions[0].answer == ""
    assert result.questions[0].options == ["栈", "队列", "二叉树", "数组"]
    assert any("未找到答案" in w for w in result.warnings)
    assert result.confidences[0] < 0.5


def test_ambiguous_answer_is_flagged_and_not_guessed() -> None:
    result = _parse(
        "1. 下列属于线性表的是（ ）。\nA. 栈 B. 队列 C. 树 D. 图\n答案：A或B",
        default_point="数据结构",
    )

    assert result.questions[0].answer == "A或B"
    assert result.questions[0].type == "single"
    assert any("参考答案" not in w and "需人工复核" in w for w in result.warnings)


def test_single_choice_without_options_is_not_dropped() -> None:
    result = _parse(
        "1. 单选题：数据结构的研究对象是什么？\n"
        "答案：数据结构研究数据元素之间的关系。",
        default_point="数据结构",
    )

    assert len(result.questions) == 1
    assert result.questions[0].type == "single"
    assert result.questions[0].options == []
    assert any("缺少选项" in w for w in result.warnings)


def test_duplicate_and_nonconsecutive_numbers_warn_but_keep_every_question() -> None:
    text = (
        "1. 判断：空树是二叉树的特例。\n答案：正确\n"
        "1. 判断：二叉树的每个结点至多有两棵子树。\n答案：正确\n"
        "3. 判断：满二叉树一定是完全二叉树。\n答案：正确"
    )
    result = _parse(text, default_point="数据结构")

    assert [q.type for q in result.questions] == ["judge"] * 3
    assert any("题号重复" in w for w in result.warnings)
    assert any("题号不连续" in w for w in result.warnings)
    assert len(result.questions) == 3


def test_blank_text_returns_no_question_but_keeps_raw_text() -> None:
    text = "   \n  "
    result = _parse(text)

    assert result.questions == []
    assert result.confidences == []
    assert result.warnings == ["文本为空，未解析到题目"]
    assert result.raw_text == text


def test_overlong_text_returns_explicit_warning_not_silent_drop() -> None:
    text = "1. " + "题" * (MAX_TEXT_CHARS + 1) + "\n答案：A"
    result = _parse(text)

    assert result.questions == []
    assert any("过长" in w for w in result.warnings)
    assert result.raw_text == text


def test_unnumbered_judge_is_parsed_with_a_numbering_warning() -> None:
    result = _parse("判断：堆是优先级队列的一种实现。\n答案：正确", default_point="数据结构")

    assert len(result.questions) == 1
    assert result.questions[0].type == "judge"
    assert result.questions[0].answer == "正确"
    assert any("未识别到题号" in w for w in result.warnings)


def test_unrecognized_numbered_block_is_kept_as_low_confidence_short_answer() -> None:
    text = "1. 这是一段没有答案也没有选项的说明文字"
    result = _parse(text)

    assert len(result.questions) == 1
    assert result.questions[0].type == "short"
    assert result.questions[0].stem == "这是一段没有答案也没有选项的说明文字"
    assert result.questions[0].answer == ""
    assert any("未找到答案" in w for w in result.warnings)
    assert result.confidences[0] < 0.5


def test_two_conflicting_answers_are_flagged() -> None:
    result = _parse("1. 栈的特点是什么？\n答案：后进先出\n答案：先进先出")

    assert result.questions[0].answer == "后进先出"
    assert any("多个不一致的答案" in w for w in result.warnings)


def test_multi_choice_answer_is_normalized_when_explicit_type_given() -> None:
    result = _parse(
        "1. 多选题：下列属于线性结构的有（ ）。\n"
        "A. 数组 B. 栈 C. 队列 D. 树\n答案：A、B、C\n（6分）"
    )

    assert result.questions[0].type == "multi"
    assert result.questions[0].answer == "A,B,C"


def test_unlabeled_multi_letter_answer_is_not_misclassified_as_single() -> None:
    result = _parse(
        "1. 下列属于线性结构的有（ ）。\n"
        "A. 数组 B. 栈 C. 队列 D. 树\n答案：ABD"
    )

    assert result.questions[0].type == "multi"
    assert result.questions[0].answer == "A,B,D"
    assert any("按多选题处理" in w for w in result.warnings)


def test_explicit_single_label_with_multi_letter_answer_is_reclassified_with_warning() -> None:
    result = _parse(
        "1. 单选题：下列属于线性结构的有（ ）。\n"
        "A. 数组 B. 栈 C. 队列 D. 树\n答案：A、B、C\n（6分）"
    )

    assert result.questions[0].type == "multi"
    assert result.questions[0].answer == "A,B,C"
    assert any("题干标注为单选" in w for w in result.warnings)


def test_default_score_constant_and_crlf_text_preserved() -> None:
    text = "1. 栈的特点是什么？\r\n答案：后进先出\r\n"
    result = _parse(text)

    assert result.questions[0].score == DEFAULT_SCORE
    assert result.raw_text == text

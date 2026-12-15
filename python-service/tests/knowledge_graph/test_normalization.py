"""名称规范化、别名拆分与相似度。"""

from __future__ import annotations

import pytest

from app.modules.knowledge_graph.entities import normalization as norm


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("第3章 树", "树"),
        ("3.2 二叉搜索树", "二叉搜索树"),
        ("（二）队列", "队列"),
        ("一、递归", "递归"),
    ],
)
def test_display_name_strips_heading_numbering(raw: str, expected: str) -> None:
    assert norm.normalize_display_name(raw) == expected


def test_display_name_keeps_original_wording() -> None:
    assert norm.normalize_display_name("  二叉树（BST）  ") == "二叉树（BST）"


def test_name_key_ignores_case_space_and_punctuation() -> None:
    assert norm.name_key(" 二叉 搜索树（BST）") == norm.name_key("二叉搜索树bst")
    assert norm.name_key("LIFO") == norm.name_key("lifo")


def test_split_name_and_aliases() -> None:
    assert norm.split_name_and_aliases("二叉搜索树（BST）") == ("二叉搜索树", ("BST",))
    assert norm.split_name_and_aliases("堆，又称优先队列") == ("堆", ("优先队列",))
    assert norm.split_name_and_aliases("普通名称") == ("普通名称", ())


@pytest.mark.parametrize(
    "text",
    ["", "本章", "小结", "3.14", "的", "我们", "a" * 40],
)
def test_invalid_terms(text: str) -> None:
    assert norm.is_valid_term(text) is False


@pytest.mark.parametrize("text", ["图", "树", "栈", "递归", "二叉搜索树", "BST"])
def test_valid_terms(text: str) -> None:
    assert norm.is_valid_term(text) is True


def test_dice_similarity_orders_similar_names() -> None:
    same = norm.dice_similarity("二叉搜索树", "二叉搜索树")
    near = norm.dice_similarity("二叉搜索树", "二叉排序树")
    far = norm.dice_similarity("二叉搜索树", "快速排序")
    assert same == 1.0
    assert same > near > far


def test_contains_term_ignores_punctuation() -> None:
    assert norm.contains_term("二叉搜索树和递归有什么关系？", "二叉搜索树")
    assert norm.contains_term("学习递归之前需要先掌握栈", "递归")
    assert not norm.contains_term("快速排序与归并排序", "二叉搜索树")

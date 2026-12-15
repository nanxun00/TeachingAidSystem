"""确定性 ID 生成。

ID 由课程、知识点规范名（以及关系的起点/类型/终点）派生，因此同一批输入重复
构建会命中同一 ID，写入退化为更新而不是重复节点。ID 规则仍属内部草案，
跨系统冻结前需与 Java 确认。
"""

from __future__ import annotations

import hashlib

_SEPARATOR = "\x1f"


def _digest(*parts: str) -> str:
    payload = _SEPARATOR.join(parts)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def knowledge_point_id(course_id: str, canonical_name_key: str) -> str:
    """按课程和规范名键生成稳定知识点 ID。"""
    return f"kp_{_digest('knowledge-point', course_id, canonical_name_key)}"


def relation_id(
    course_id: str, source_id: str, relation_type: str, target_id: str
) -> str:
    """按课程、规范化后的起点/类型/终点生成稳定关系 ID。"""
    return f"rel_{_digest('relation', course_id, source_id, relation_type, target_id)}"


def evidence_id(course_id: str, query: str, graph_version: str) -> str:
    """同一次查询在同一版本上可复现的证据 ID。"""
    return f"ev_{_digest('evidence', course_id, graph_version, query.strip())}"


def revision_id(course_id: str, graph_version: str, kind: str) -> str:
    """一次版本变更只对应一条修订记录。"""
    return f"rv_{_digest('revision', course_id, graph_version, kind)}"


def graph_version_label(number: int) -> str:
    """把递增序号渲染为对外图谱版本，例如 3 -> v3。"""
    if number < 0:
        raise ValueError("graph version number must not be negative")
    return f"v{number}"

"""关系类型的方向语义、等价写法折叠与合法性校验。

项目只承认一种存储方向：`PREREQUISITE` 表示“起点是终点的先修”，`CONTAINS`
表示“起点包含终点”。`SUCCESSOR` 与 `PART_OF` 作为输入写法保留，但在入库前
折叠为反向的规范边，避免同一语义出现两条方向相反的边。
"""

from __future__ import annotations

from app.modules.knowledge_graph.errors import GraphValidationError
from app.modules.knowledge_graph.schemas import RelationType

DIRECTION_DESCRIPTIONS: dict[RelationType, str] = {
    RelationType.PREREQUISITE: "起点是终点的先修知识，例如“递归 → 树的遍历”。",
    RelationType.SUCCESSOR: "起点的后继是终点，入库前折叠为反向 PREREQUISITE。",
    RelationType.CONTAINS: "起点包含终点，例如“二叉树 → 二叉搜索树”。",
    RelationType.PART_OF: "起点从属于终点，入库前折叠为反向 CONTAINS。",
    RelationType.RELATED: "两个知识点语义相关，按抽取顺序保存。",
    RelationType.PARALLEL: "两个知识点地位并列，例如同层的两种实现。",
}

_FLIPPED_INPUT: dict[RelationType, RelationType] = {
    RelationType.SUCCESSOR: RelationType.PREREQUISITE,
    RelationType.PART_OF: RelationType.CONTAINS,
}

SYMMETRIC_TYPES: frozenset[RelationType] = frozenset(
    {RelationType.RELATED, RelationType.PARALLEL}
)

# 自环只对成对语义无意义，因此先修、包含类关系禁止 A→A。
SELF_LOOP_FORBIDDEN: frozenset[RelationType] = frozenset(
    {RelationType.PREREQUISITE, RelationType.CONTAINS}
)

# 扩展时优先沿先修/包含关系走，相关和并列关系优先级最低。
_EXPANSION_PRIORITY: dict[RelationType, int] = {
    RelationType.PREREQUISITE: 0,
    RelationType.CONTAINS: 1,
    RelationType.RELATED: 2,
    RelationType.PARALLEL: 3,
}

_TEXT_ALIASES: dict[str, RelationType] = {
    "prerequisite": RelationType.PREREQUISITE,
    "prereq": RelationType.PREREQUISITE,
    "先修": RelationType.PREREQUISITE,
    "前置": RelationType.PREREQUISITE,
    "successor": RelationType.SUCCESSOR,
    "后继": RelationType.SUCCESSOR,
    "contains": RelationType.CONTAINS,
    "includes": RelationType.CONTAINS,
    "包含": RelationType.CONTAINS,
    "part_of": RelationType.PART_OF,
    "partof": RelationType.PART_OF,
    "belongs_to": RelationType.PART_OF,
    "belongsto": RelationType.PART_OF,
    "从属": RelationType.PART_OF,
    "属于": RelationType.PART_OF,
    "related": RelationType.RELATED,
    "相关": RelationType.RELATED,
    "parallel": RelationType.PARALLEL,
    "并列": RelationType.PARALLEL,
}


def parse_relation_type(text: str) -> RelationType:
    """把任务书的小写写法、中文写法或枚举值解析为关系类型。"""
    normalized = text.strip()
    if not normalized:
        raise GraphValidationError("relation type must not be empty")
    try:
        return RelationType(normalized.upper())
    except ValueError:
        pass
    alias = _TEXT_ALIASES.get(normalized.lower())
    if alias is None:
        raise GraphValidationError(f"unknown relation type: {normalized}")
    return alias


def canonical_edge(
    relation_type: RelationType, source_id: str, target_id: str
) -> tuple[RelationType, str, str]:
    """把输入写法折叠为规范方向，返回（类型、起点、终点）。"""
    flipped = _FLIPPED_INPUT.get(relation_type)
    if flipped is None:
        return relation_type, source_id, target_id
    return flipped, target_id, source_id


def is_symmetric(relation_type: RelationType) -> bool:
    return relation_type in SYMMETRIC_TYPES


def describe_direction(relation_type: RelationType) -> str:
    return DIRECTION_DESCRIPTIONS[relation_type]


def relation_priority(relation_type: RelationType) -> int:
    """数值越小越优先，用于控制图谱扩展顺序。"""
    return _EXPANSION_PRIORITY.get(relation_type, len(_EXPANSION_PRIORITY))


def validate_edge(relation_type: RelationType, source_id: str, target_id: str) -> None:
    """校验规范的边：端点 ID 必须非空，先修/包含关系不允许自环。"""
    if not source_id or not target_id:
        raise GraphValidationError("relation endpoints must not be empty")
    if source_id == target_id and relation_type in SELF_LOOP_FORBIDDEN:
        raise GraphValidationError(
            f"self loop is not allowed for {relation_type.value}"
        )

"""知识图谱模块的可配置阈值。

阈值集中在模块内，通过 `KG_` 前缀的环境变量或显式注入覆盖，不散落为硬编码常量。
默认策略偏保守：抽取结果一律进入待确认，只有显式开启自动确认并按阈值判定后
才会写为 `CONFIRMED`。
"""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class KnowledgeGraphSettings(BaseSettings):
    """抽取、对齐、扩展和校核使用的阈值与预算。

    省略 `env_file` 时只读取进程环境变量，因此测试与导入不会受仓库 `.env` 影响。
    """

    model_config = SettingsConfigDict(
        env_prefix="KG_",
        env_file=None,
        extra="ignore",
        hide_input_in_errors=True,
    )

    # 低于阈值的候选一律进入 PENDING_CONFIRMATION，供教师校准查看。
    min_point_confidence: float = Field(default=0.55, ge=0.0, le=1.0, allow_inf_nan=False)
    min_relation_confidence: float = Field(default=0.60, ge=0.0, le=1.0, allow_inf_nan=False)

    # 默认关闭自动确认：LLM/规则输出是候选，不是事实。
    allow_auto_confirm: bool = False
    auto_confirm_confidence: float = Field(
        default=0.90, ge=0.0, le=1.0, allow_inf_nan=False
    )

    # 实体对齐阈值：达到阈值才有资格进入合并候选。
    alignment_merge_threshold: float = Field(
        default=0.82, ge=0.0, le=1.0, allow_inf_nan=False
    )
    alignment_alias_threshold: float = Field(
        default=0.95, ge=0.0, le=1.0, allow_inf_nan=False
    )
    # 低于合并阈值但不低于该下界的一对候选会进入“待人工判断”清单。
    alignment_candidate_floor: float = Field(
        default=0.60, ge=0.0, le=1.0, allow_inf_nan=False
    )
    description_similarity_weight: float = Field(
        default=0.30, ge=0.0, le=1.0, allow_inf_nan=False
    )

    # 图谱扩展预算，控制单次 GraphRAG 证据的规模。
    expansion_max_depth: int = Field(default=2, ge=0, le=6)
    expansion_max_nodes: int = Field(default=25, ge=1, le=500)
    expansion_max_edges: int = Field(default=60, ge=0, le=2000)
    evidence_max_seeds: int = Field(default=5, ge=1, le=50)
    evidence_min_seed_score: float = Field(
        default=0.45, ge=0.0, le=1.0, allow_inf_nan=False
    )

    # 查询与导出上限，防止一次返回整张课程图。
    query_default_depth: int = Field(default=1, ge=0, le=6)
    export_max_nodes: int = Field(default=500, ge=1, le=10000)

    # 单次抽取允许的最大文档块数量，避免误用造成超长同步调用。
    max_chunks_per_build: int = Field(default=500, ge=1, le=5000)

    # Neo4j 适配器参数；为空时服务默认使用内存图存储。
    neo4j_uri: str | None = None
    neo4j_user: str | None = None
    neo4j_password: str | None = None
    neo4j_database: str | None = None

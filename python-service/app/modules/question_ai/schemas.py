"""C 模块（智能题库）的草稿、知识点标签、查重与质量报告契约。

字段归属：
- course_id、question_id 等业务 ID 由 Java 生成，C 只引用；
- kp_id 由 B 的知识图谱生成，C 只引用；
- 课程证据复用公共 RetrievalEvidence，C 不复制 A 的检索结构。
"""

from enum import StrEnum

from pydantic import Field, JsonValue

from app.contracts.common import Contract, Identifier, NonNegativeInt, PositiveInt, UTCTimestamp
from app.contracts.resources import RetrievalEvidence


class QuestionType(StrEnum):
    """题型。客观题由 Java 规则判分，主观题只出建议。"""

    SINGLE_CHOICE = "SINGLE_CHOICE"
    MULTIPLE_CHOICE = "MULTIPLE_CHOICE"
    TRUE_FALSE = "TRUE_FALSE"
    FILL_BLANK = "FILL_BLANK"
    SHORT_ANSWER = "SHORT_ANSWER"


class DraftStatus(StrEnum):
    """C 侧草稿状态，不是 Java 的审核状态机。"""

    DRAFT = "DRAFT"
    PENDING_REVIEW = "PENDING_REVIEW"
    REJECTED = "REJECTED"


class KnowledgePointStatus(StrEnum):
    """与 B 的 KnowledgePoint 状态保持一致，避免跨模块语义漂移。"""

    CANDIDATE = "CANDIDATE"
    PENDING_CONFIRM = "PENDING_CONFIRM"
    CONFIRMED = "CONFIRMED"
    DEPRECATED = "DEPRECATED"


class DifficultyLevel(StrEnum):
    EASY = "EASY"
    MEDIUM = "MEDIUM"
    HARD = "HARD"


class QualitySeverity(StrEnum):
    """ERROR 阻止送审，WARNING 只提示审核员。"""

    ERROR = "ERROR"
    WARNING = "WARNING"


class QuestionOption(Contract):
    key: Identifier
    content: str


class KnowledgePointTag(Contract):
    """题目挂接的知识点。候选态标签只能作为提示，不能当作确定事实。"""

    kp_id: Identifier
    name: Identifier
    course_id: Identifier
    chapter_path: list[str] = Field(default_factory=list)
    weight: float | None = None
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    status: KnowledgePointStatus = KnowledgePointStatus.CANDIDATE


class DuplicateCandidate(Contract):
    draft_id: Identifier | None = None
    question_id: Identifier | None = None
    stem_excerpt: str
    similarity: float
    reason: str


class DuplicateCheckResult(Contract):
    """精确查重与语义查重分开报告。阈值可配置，不是重复概率。"""

    exact_duplicate: bool = False
    exact_matched_question_ids: list[Identifier] = Field(default_factory=list)
    semantic_threshold: float = Field(default=0.85, ge=0.0, le=1.0)
    semantic_candidates: list[DuplicateCandidate] = Field(default_factory=list)
    checked_scope: str
    checked_at: UTCTimestamp


class QualityCheck(Contract):
    check_id: Identifier
    name: str
    passed: bool
    message: str = ""
    severity: QualitySeverity = QualitySeverity.ERROR


class QuestionQualityReport(Contract):
    overall_passed: bool
    checks: list[QualityCheck]
    difficulty_score: float = Field(default=0.0, ge=0.0, le=1.0)
    evaluated_at: UTCTimestamp


class GeneratorMeta(Contract):
    """记录模型与提示词版本，便于复核和后续评测对比。"""

    generator: str
    model_name: str | None = None
    prompt_version: str | None = None
    created_at: UTCTimestamp
    latency_ms: NonNegativeInt | None = None


class GenerationRequest(Contract):
    """一次出题请求。证据和知识点由上游给出，C 不自行编造。"""

    course_id: Identifier
    question_type: QuestionType
    requirement: str
    knowledge_points: list[KnowledgePointTag] = Field(default_factory=list)
    source_evidence: list[RetrievalEvidence] = Field(default_factory=list)
    count: PositiveInt = 1


class QuestionDraft(Contract):
    """AI 生成的试题草稿，是审核输入，不是正式题库记录。"""

    draft_id: Identifier
    question_type: QuestionType
    stem: str
    standard_answer: dict[str, JsonValue]
    explanation: str
    score: float = Field(gt=0.0)
    difficulty: DifficultyLevel = DifficultyLevel.MEDIUM
    difficulty_coefficient: float = Field(default=0.5, ge=0.0, le=1.0)
    options: list[QuestionOption] = Field(default_factory=list)
    knowledge_points: list[KnowledgePointTag] = Field(default_factory=list)
    source_evidence: list[RetrievalEvidence] = Field(default_factory=list)
    status: DraftStatus = DraftStatus.DRAFT
    duplicate_check: DuplicateCheckResult | None = None
    quality_report: QuestionQualityReport | None = None
    warnings: list[str] = Field(default_factory=list)
    generator_meta: GeneratorMeta

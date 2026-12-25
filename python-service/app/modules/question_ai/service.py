"""QuestionAIService：生成草稿、确定性校验与查重。

模型只负责产出 QuestionDraft；是否送审、是否疑似重复，全部由本模块的
确定性规则判断。C 不写正式题库，也不决定客观题得分。
"""

import unicodedata
from collections.abc import Callable, Sequence
from datetime import UTC, datetime

from app.modules.question_ai.draft_validation import validate_draft
from app.modules.question_ai.schemas import (
    DraftStatus,
    DuplicateCandidate,
    DuplicateCheckResult,
    GenerationRequest,
    QuestionDraft,
    QuestionQualityReport,
    QualityCheck,
)

# 模型接入点：实现方接统一模型网关；测试注入确定性替身，不访问网络。
type DraftGenerator = Callable[[GenerationRequest], QuestionDraft]
# 语义查重接入点：返回 0~1 的相似度，实现方复用 A 的向量能力或 Java 授权索引。
type SimilarityFn = Callable[[str, str], float]

_EXCERPT_LIMIT = 120


def _normalize(text: str) -> str:
    """精确查重前抹平空白与标点，避免全角半角差异漏判。"""
    return "".join(
        char
        for char in text
        if not char.isspace() and not unicodedata.category(char).startswith("P")
    ).lower()


def _excerpt(text: str) -> str:
    """审核界面只展示题干前若干字，避免长文本撑爆列表。"""
    trimmed = text.strip()
    return trimmed if len(trimmed) <= _EXCERPT_LIMIT else trimmed[:_EXCERPT_LIMIT] + "…"


class QuestionAIService:
    """对外只暴露这三个动作，传统 API 与 Agent Tool 共用同一套逻辑。"""

    def __init__(
        self,
        generator: DraftGenerator,
        *,
        semantic_similarity: SimilarityFn | None = None,
        semantic_threshold: float = 0.85,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        self._generator = generator
        self._semantic = semantic_similarity
        self._threshold = semantic_threshold
        self._now = now or (lambda: datetime.now(UTC))

    def generate(
        self,
        request: GenerationRequest,
        *,
        existing_drafts: Sequence[QuestionDraft] = (),
    ) -> QuestionDraft:
        """生成一条草稿，评估后决定送审还是打回。

        `count > 1` 的请求请走 `generate_many()`，避免静默只出一条。
        """
        if request.count != 1:
            raise ValueError("批量出题请使用 generate_many()，单条请把 count 设为 1")
        return self._generate_one(request, existing_drafts)

    def generate_many(
        self,
        request: GenerationRequest,
        *,
        existing_drafts: Sequence[QuestionDraft] = (),
    ) -> list[QuestionDraft]:
        """按 `request.count` 生成多条草稿。

        每条草稿分别评估；先前的同批草稿会作为查重候选传给后面的生成，
        所以同一批内部的重复会被标出来，而不是互相看不见。
        """
        drafts: list[QuestionDraft] = []
        for index in range(request.count):
            single = request.model_copy(update={"count": 1})
            draft = self._generate_one(single, [*existing_drafts, *drafts])
            if request.count > 1:
                # 生成器一次只返回一条，draftId 会重复；同批补上序号保证唯一。
                draft = draft.model_copy(
                    update={"draft_id": f"{draft.draft_id}-{index + 1}"}
                )
            drafts.append(draft)
        return drafts

    def _generate_one(
        self,
        request: GenerationRequest,
        existing_drafts: Sequence[QuestionDraft],
    ) -> QuestionDraft:
        draft = self._generator(request)
        report = self.evaluate(draft)
        draft.quality_report = report
        draft.warnings = [check.message for check in report.checks if not check.passed]
        draft.status = DraftStatus.PENDING_REVIEW if report.overall_passed else DraftStatus.REJECTED

        if existing_drafts:
            result = self.check_duplicates(draft, existing_drafts)
            draft.duplicate_check = result
            # 相似只是提示，不自动删除，也不替审核员下结论。
            draft.warnings.extend(
                f"疑似重复：similarity={candidate.similarity:.2f} ≥ {result.semantic_threshold:.2f}"
                f"（候选 {candidate.draft_id}）"
                for candidate in result.semantic_candidates
            )
            for exact in result.exact_matched_question_ids:
                draft.warnings.append(f"疑似重复：题干与 {exact} 完全相同")
        return draft

    def evaluate(self, draft: QuestionDraft) -> QuestionQualityReport:
        """把确定性校验结果整理成质量报告。"""
        validation = validate_draft(draft)
        checks = [
            QualityCheck(
                check_id=issue.code,
                name=issue.code,
                passed=False,
                message=issue.message,
                severity=issue.severity,
            )
            for issue in validation.issues
        ]
        return QuestionQualityReport(
            overall_passed=validation.can_submit,
            checks=checks,
            difficulty_score=draft.difficulty_coefficient,
            evaluated_at=self._now(),
        )

    def check_duplicates(
        self,
        draft: QuestionDraft,
        existing: Sequence[QuestionDraft],
        *,
        checked_scope: str = "JAVA_AUTHORIZED_INDEX",
    ) -> DuplicateCheckResult:
        """先做精确查重，再对未命中的题目做语义查重。"""
        target = _normalize(draft.stem)
        exact_hits: list[str] = []
        candidates: list[DuplicateCandidate] = []

        for other in existing:
            if _normalize(other.stem) == target:
                exact_hits.append(other.draft_id)
            elif self._semantic is not None:
                score = self._semantic(draft.stem, other.stem)
                if score >= self._threshold:
                    candidates.append(
                        DuplicateCandidate(
                            draft_id=other.draft_id,
                            stem_excerpt=_excerpt(other.stem),
                            similarity=score,
                            reason="题干语义相似度超过阈值，需人工确认是否重复",
                        )
                    )

        return DuplicateCheckResult(
            exact_duplicate=bool(exact_hits),
            exact_matched_question_ids=exact_hits,
            semantic_threshold=self._threshold,
            semantic_candidates=candidates,
            checked_scope=checked_scope,
            checked_at=self._now(),
        )

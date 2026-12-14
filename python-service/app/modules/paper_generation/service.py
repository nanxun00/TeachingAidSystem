"""Deterministic, explainable paper generation over a supplied candidate snapshot."""

from collections import Counter
from decimal import Decimal
from uuid import NAMESPACE_URL, uuid5

from app.modules.paper_generation.schemas import (
    CandidateQuestion,
    ConstraintCheck,
    ConstraintDiagnostic,
    PaperConstraint,
    PaperDraft,
    PaperGenerationResult,
)

_SEARCH_BUDGET = 250_000
def _score(value: float) -> Decimal:
    """Preserve supplied score precision; the external contract has no fixed scale."""
    return Decimal(str(value))


class PaperGenerationService:
    """Build paper drafts without relaxing hard constraints or inventing questions.

    The first version uses bounded deterministic depth-first search. If its search
    budget is exhausted, it returns an explicit non-feasible diagnostic rather
    than claiming no mathematical solution exists.
    """

    def __init__(self, *, search_budget: int = _SEARCH_BUDGET) -> None:
        if search_budget < 1:
            raise ValueError("search_budget must be positive")
        self._search_budget = search_budget

    def generate(
        self,
        candidates: tuple[CandidateQuestion, ...] | list[CandidateQuestion],
        constraints: PaperConstraint,
    ) -> PaperGenerationResult:
        issues = self._validate_constraints(constraints)
        if issues:
            return PaperGenerationResult(diagnostic=ConstraintDiagnostic(
                feasible=False,
                hard_constraint_violations=tuple(issues),
                diagnostic_summary="组卷约束本身不合法，未生成试卷。",
            ))

        expected_types = dict(constraints.question_count_by_type)
        question_count = sum(expected_types.values())
        target_score = _score(constraints.total_score)
        candidate_ids = [item.question_id for item in candidates]
        duplicate_ids = sorted(qid for qid, n in Counter(candidate_ids).items() if n > 1)
        if duplicate_ids:
            return PaperGenerationResult(diagnostic=ConstraintDiagnostic(
                feasible=False,
                hard_constraint_violations=("候选题 ID 重复，无法建立唯一题目快照。",),
                diagnostic_summary=f"候选快照含重复 ID：{', '.join(duplicate_ids)}。",
            ))

        usable = [
            item for item in candidates
            if item.active and (item.course_id is None or item.course_id == constraints.course_id)
            and item.question_type in expected_types
        ]
        shortages = {
            kind: count - sum(item.question_type == kind for item in usable)
            for kind, count in expected_types.items()
            if sum(item.question_type == kind for item in usable) < count
        }
        if shortages:
            return PaperGenerationResult(diagnostic=ConstraintDiagnostic(
                feasible=False,
                candidate_shortages=shortages,
                diagnostic_summary="符合课程、状态和题型范围的候选题不足。",
                relaxation_suggestions=("请由教师或 Java 业务流程补充候选题或调整题型数量。",),
            ))

        required = set(constraints.required_knowledge_point_ids)
        available = {point for item in usable for point in item.knowledge_point_ids}
        missing = tuple(sorted(required - available))
        if missing:
            return PaperGenerationResult(diagnostic=ConstraintDiagnostic(
                feasible=False,
                missing_knowledge_points=missing,
                diagnostic_summary="候选题中没有覆盖全部必考知识点。",
                relaxation_suggestions=("请补充相应知识点的候选题，或由教师调整覆盖要求。",),
            ))

        # Prefer candidates matching difficulty targets and mandatory coverage;
        # the final tie-break is the authoritative question ID.
        targets = constraints.target_difficulty_ratio
        total_weight = sum(targets.values()) or 1.0
        desired = {key: value / total_weight for key, value in targets.items()}
        preference = lambda item: (
            0 if item.difficulty in desired else 1,
            -desired.get(item.difficulty or "", 0.0),
            0 if required.intersection(item.knowledge_point_ids) else 1,
            item.question_id,
        )
        ordered = sorted(usable, key=preference)
        prior_sets = [set(paper) for paper in constraints.previous_question_sets]
        drafts: list[PaperDraft] = []
        total_nodes = 0

        for variant in range(1, constraints.variants + 1):
            remaining_types = dict(expected_types)
            selected: list[CandidateQuestion] = []
            selected_score = Decimal(0)
            selected_points: set[str] = set()
            solution: list[CandidateQuestion] | None = None
            exhausted = False
            generated_sets = [set(d.selected_question_ids) for d in drafts]
            comparison_sets = prior_sets + generated_sets
            max_overlap_count = (
                constraints.max_overlap_ratio * question_count
                if constraints.max_overlap_ratio is not None else None
            )

            def search(start: int) -> bool:
                nonlocal total_nodes, exhausted, solution, selected_score
                total_nodes += 1
                if total_nodes > self._search_budget:
                    exhausted = True
                    return False
                slots = sum(remaining_types.values())
                if slots == 0:
                    if selected_score != target_score or not required.issubset(selected_points):
                        return False
                    ids = {item.question_id for item in selected}
                    if constraints.max_overlap_ratio is not None:
                        for previous in comparison_sets:
                            if ids and len(ids & previous) / len(ids) > constraints.max_overlap_ratio:
                                return False
                    elif any(ids == previous for previous in generated_sets):
                        # Multiple requested variants must not be identical even when
                        # no overlap ceiling against historical papers was provided.
                        return False
                    solution = selected.copy()
                    return True
                if start >= len(ordered):
                    return False

                available_types = Counter(item.question_type for item in ordered[start:])
                if any(available_types[kind] < count for kind, count in remaining_types.items()):
                    return False
                need = slots
                score_values = sorted(_score(item.score) for item in ordered[start:])
                if len(score_values) < need or selected_score + sum(score_values[:need]) > target_score:
                    return False
                if selected_score + sum(score_values[-need:]) < target_score:
                    return False
                possible_points = selected_points | {
                    point for item in ordered[start:] for point in item.knowledge_point_ids
                }
                if not required.issubset(possible_points):
                    return False

                for index in range(start, len(ordered)):
                    item = ordered[index]
                    if remaining_types.get(item.question_type, 0) <= 0:
                        continue
                    points_before = selected_points.copy()
                    remaining_types[item.question_type] -= 1
                    selected.append(item)
                    selected_score += _score(item.score)
                    selected_points.update(item.knowledge_point_ids)
                    exceeds_overlap = (
                        max_overlap_count is not None
                        and any(
                            sum(question.question_id in previous for question in selected)
                            > max_overlap_count
                            for previous in comparison_sets
                        )
                    )
                    if selected_score <= target_score and not exceeds_overlap and search(index + 1):
                        return True
                    selected_points.clear()
                    selected_points.update(points_before)
                    selected_score -= _score(item.score)
                    selected.pop()
                    remaining_types[item.question_type] += 1
                    if exhausted:
                        return False
                return False

            if not search(0):
                summary = (
                    "搜索预算用尽；当前未找到可验证解，不能据此断言数学上无解。"
                    if exhausted else "在给定候选题和硬约束下未找到可行试卷。"
                )
                return PaperGenerationResult(
                    drafts=tuple(drafts),
                    diagnostic=ConstraintDiagnostic(
                        feasible=False,
                        hard_constraint_violations=(summary,),
                        diagnostic_summary=summary,
                        relaxation_suggestions=("请补充候选题或由教师调整硬约束后重试。",),
                    ),
                )

            assert solution is not None
            ids = tuple(item.question_id for item in solution)
            actual_types = dict(Counter(item.question_type for item in solution))
            actual_difficulties = Counter((item.difficulty or "unknown") for item in solution)
            difficulty_ratio = {
                key: count / question_count for key, count in sorted(actual_difficulties.items())
            }
            covered = tuple(sorted({p for item in solution for p in item.knowledge_point_ids}))
            overlap_ok = all(
                not ids or len(set(ids) & previous) / len(ids) <= constraints.max_overlap_ratio
                for previous in prior_sets + [set(d.selected_question_ids) for d in drafts]
            ) if constraints.max_overlap_ratio is not None else True
            deviations = [abs(difficulty_ratio.get(key, 0.0) - value) for key, value in desired.items()]
            warnings = ("实际难度分布与目标比例存在偏差。",) if deviations and max(deviations) > 0.10 else ()
            check = ConstraintCheck(
                total_score_satisfied=(
                    sum((_score(item.score) for item in solution), Decimal(0)) == target_score
                ),
                type_counts_satisfied=actual_types == {k: v for k, v in expected_types.items() if v > 0},
                knowledge_coverage_satisfied=required.issubset(covered),
                candidate_membership_satisfied=set(ids).issubset(set(candidate_ids)),
                no_duplicate_questions=len(ids) == len(set(ids)),
                overlap_satisfied=overlap_ok,
                actual_total_score=sum(item.score for item in solution),
                actual_type_counts=actual_types,
                actual_difficulty_ratio=difficulty_ratio,
                covered_knowledge_point_ids=covered,
            )
            # Refuse any draft that fails a hard postcondition.
            if not all((check.total_score_satisfied, check.type_counts_satisfied,
                        check.knowledge_coverage_satisfied, check.candidate_membership_satisfied,
                        check.no_duplicate_questions, check.overlap_satisfied)):
                return PaperGenerationResult(drafts=tuple(drafts), diagnostic=ConstraintDiagnostic(
                    feasible=False,
                    hard_constraint_violations=("独立后置校验失败，草稿已拦截。",),
                    diagnostic_summary="组卷输出未通过硬约束复核。",
                ))
            draft_id = str(uuid5(NAMESPACE_URL, f"{constraints.course_id}:{variant}:{constraints.random_seed}:{','.join(ids)}"))
            drafts.append(PaperDraft(
                paper_draft_id=draft_id,
                course_id=constraints.course_id,
                candidate_set_version=constraints.candidate_set_version,
                variant_index=variant,
                selected_question_ids=ids,
                selected_questions=tuple(solution),
                total_score=check.actual_total_score,
                duration_minutes=constraints.duration_minutes,
                constraint_check=check,
                random_seed=constraints.random_seed,
            ))
            prior_sets.extend([set(ids)])

        return PaperGenerationResult(drafts=tuple(drafts), diagnostic=ConstraintDiagnostic(
            feasible=True,
            soft_constraint_warnings=tuple(dict.fromkeys(
                warning for _draft in drafts for warning in (
                    ("实际难度分布与目标比例存在偏差。",)
                    if constraints.target_difficulty_ratio and any(
                        abs(_draft.constraint_check.actual_difficulty_ratio.get(key, 0.0) - value) > 0.10
                        for key, value in desired.items()
                    ) else ()
                )
            )),
            diagnostic_summary=f"已生成 {len(drafts)} 套草稿，所有硬约束均通过复核。",
        ))

    @staticmethod
    def _validate_constraints(constraints: PaperConstraint) -> list[str]:
        issues: list[str] = []
        if not constraints.question_count_by_type:
            issues.append("必须指定至少一种题型数量。")
        if any(count < 0 for count in constraints.question_count_by_type.values()):
            issues.append("题型数量不能为负数。")
        if sum(constraints.question_count_by_type.values()) <= 0:
            issues.append("总题量必须大于零。")
        if not constraints.question_count_by_type or _score(constraints.total_score) <= 0:
            issues.append("总分必须大于零。")
        ratio = sum(constraints.target_difficulty_ratio.values())
        if any(value < 0 for value in constraints.target_difficulty_ratio.values()):
            issues.append("难度目标比例不能为负数。")
        if constraints.target_difficulty_ratio and ratio <= 0:
            issues.append("难度目标比例之和必须大于零。")
        return issues

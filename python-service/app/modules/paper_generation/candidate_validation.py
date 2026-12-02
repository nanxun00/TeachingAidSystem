"""在单次 GenerateRequest 内建立候选快照并检查题目 ID。"""

import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Literal

from app.schemas.ai_contracts import Candidate, GenerateRequest

type IssueCode = Literal[
    "EMPTY_BANK", "EMPTY_ID", "DUPLICATE_ID", "CONFLICTING_ID"
]


@dataclass(frozen=True, slots=True)
class CandidateIssue:
    """index 指向问题行，first_index 指向同 ID 首行，索引从零起算。"""

    code: IssueCode
    index: int | None = None
    question_id: str | None = None
    first_index: int | None = None


@dataclass(frozen=True, slots=True)
class CandidateSnapshot:
    """保存全部输入行和诊断。组卷调用方应先检查 can_proceed。"""

    _candidates: tuple[Candidate, ...] = field(repr=False)
    valid_candidate_count: int
    issues: tuple[CandidateIssue, ...]
    candidate_ids: frozenset[str] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        # 冻结 dataclass 后，题目的选项和嵌套答案依然可变。先复制整行，再从副本固定本次可引用的 ID。
        rows = tuple(row.model_copy(deep=True) for row in self._candidates)
        object.__setattr__(self, "_candidates", rows)
        object.__setattr__(self, "candidate_ids", frozenset(row.id for row in rows))

    def validate_output_ids(self, question_ids: Sequence[str]) -> None:
        """按建快照时的完整 ID 匹配，诊断失败的题库不能用于输出。"""
        if not self.can_proceed:
            raise ValueError("候选题库快照未通过校验")
        selected = set(question_ids)
        if len(selected) != len(question_ids):
            raise ValueError("questionIds 包含重复 ID")
        if not selected.issubset(self.candidate_ids):
            raise ValueError("questionIds 含候选题库之外的 ID")

    @property
    def candidates(self) -> tuple[Candidate, ...]:
        """按输入顺序读取独立副本，调用方可以安全地处理嵌套答案和选项。"""
        return tuple(candidate.model_copy(deep=True) for candidate in self._candidates)

    @property
    def candidate_count(self) -> int:
        return len(self._candidates)

    @property
    def can_proceed(self) -> bool:
        return not self.issues


def validate_candidate_bank(request: GenerateRequest) -> CandidateSnapshot:
    """收集全部 ID 问题。有效候选是 ID 非空且在本次输入中唯一的题目。"""
    candidates = tuple(request.question_bank)
    if not candidates:
        return CandidateSnapshot(candidates, 0, (CandidateIssue("EMPTY_BANK"),))

    issues: list[CandidateIssue] = []
    first_by_id: dict[str, tuple[int, str]] = {}
    repeated_ids: set[str] = set()
    for index, candidate in enumerate(candidates):
        question_id = candidate.id
        # strip 只用于识别全空白 ID。后面用原串比较，因此前后空格和大小写都有意义。
        if not question_id.strip():
            issues.append(CandidateIssue("EMPTY_ID", index, question_id))
            continue

        # 保留显式 null、数组顺序以及 JSON 值类型，忽略对象键顺序。
        content = json.dumps(candidate.model_dump(exclude_unset=True), sort_keys=True)
        if question_id not in first_by_id:
            first_by_id[question_id] = (index, content)
            continue

        first_index, first_content = first_by_id[question_id]
        repeated_ids.add(question_id)
        code: IssueCode = "DUPLICATE_ID" if content == first_content else "CONFLICTING_ID"
        issues.append(CandidateIssue(code, index, question_id, first_index))

    # 同一 ID 出现多次时，首行也无法唯一标识一道题，整组都从有效计数中扣除。
    valid_count = len(first_by_id) - len(repeated_ids)
    return CandidateSnapshot(candidates, valid_count, tuple(issues))

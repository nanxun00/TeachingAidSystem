"""D-only adapter for the Java student analysis snapshot with recordId."""

from app.contracts.identity import VerifiedUserContext
from app.modules.knowledge_engine.retrieval.service import RetrievalApplicationService
from app.modules.knowledge_graph.service import KnowledgeGraphService
from app.modules.learning_analytics.java_snapshot import student_response
from app.modules.learning_analytics.schemas import (
    AnswerRecord, LearningAnalysisInput, LearningAnalysisReport,
)
from app.modules.learning_analytics.service import LearningService
from app.modules.learning_analytics.workflow import analyze_course
from app.schemas.ai_contracts import AnalysisResponse, Report
from app.schemas.student_analysis import StudentAnalysisPayload, StudentAttempt


class StudentAnalysisRequest(StudentAnalysisPayload):
    def snapshot(self, *, authorized_course_id: str) -> LearningAnalysisInput:
        """recordId identifies one student's attempt, never a class-wide exam."""
        attempts: set[str] = set()
        rows: list[AnswerRecord] = []
        for attempt in self.test_records:
            if attempt.record_id in attempts:
                raise ValueError("考试记录重复")
            attempts.add(attempt.record_id)
            if self.paper_scope == "papers" and attempt.paper_id not in self.paper_ids:
                raise ValueError("作答超出指定试卷范围")
            for answer in attempt.answers:
                if answer.course_id != authorized_course_id:
                    raise ValueError("作答超出授权课程范围")
                rows.append(AnswerRecord(
                    answer_record_id=answer.answer_id,
                    exam_id=attempt.record_id,
                    question_id=answer.qid,
                    submitted_at_ms=attempt.ts,
                    is_correct=answer.correct,
                    earned_score=answer.got_score,
                    max_score=answer.full_score,
                    duration_seconds=answer.time_seconds,
                    knowledge_point_ids=(answer.point_id,),
                ))
        return LearningAnalysisInput(
            course_id=authorized_course_id, scope="STUDENT", answer_records=tuple(rows),
        )

    def analyze(self, *, authorized_course_id: str) -> AnalysisResponse:
        """Caller must verify ownership of all attempts before calling."""
        data = self.snapshot(authorized_course_id=authorized_course_id)
        return self._render(LearningService().analyze(data), authorized_course_id)

    async def analyze_with_resources(
        self,
        *,
        authorized_course_id: str,
        principal: VerifiedUserContext,
        graph: KnowledgeGraphService,
        retrieval: RetrievalApplicationService,
        timeout_seconds: float = 5.0,
    ) -> AnalysisResponse:
        """Use only attempts already authorized for this student by the caller."""
        report = await analyze_course(
            self.snapshot(authorized_course_id=authorized_course_id),
            authorized_course_id=authorized_course_id,
            principal=principal,
            graph=graph,
            retrieval=retrieval,
            timeout_seconds=timeout_seconds,
        )
        return self._render(report, authorized_course_id)

    def _render(
        self, report: LearningAnalysisReport, authorized_course_id: str,
    ) -> AnalysisResponse:
        names = {a.point_id: a.point for r in self.test_records for a in r.answers}
        response = student_response(
            report,
            authorized_course_id=authorized_course_id,
            point_names=names,
        )
        lines = self._summary()
        lines.append(response.report.full)
        for rec in report.recommendations:
            hit = rec.retrieval_evidence
            if hit is None:
                continue
            loc = hit.source_locator
            position = ""
            if loc.page_start is not None:
                position = f"，第 {loc.page_start} 页"
            elif loc.slide_start is not None:
                position = f"，第 {loc.slide_start} 张幻灯片"
            elif loc.timestamp_start_ms is not None:
                position = f"，从 {loc.timestamp_start_ms / 1000:g} 秒开始"
            elif loc.paragraph_index is not None:
                position = f"，段落索引 {loc.paragraph_index}"
            lines.append(
                f"{names[rec.knowledge_point_id]}推荐资料《{hit.resource_id}》"
                f"（版本 {hit.resource_version}{position}）。"
            )
        response.report.full = "\n".join(lines)
        return response

    def _summary(self) -> list[str]:
        lines: list[str] = []
        for i, attempt in enumerate(sorted(self.test_records, key=lambda r: r.ts), 1):
            count = attempt.question_count
            rate = f"{attempt.correct_count / count:.1%}" if count else "暂无"
            score_rate = f"{attempt.accuracy:g}%" if attempt.full_score else "暂无"
            prefix = f"第 {i} 次记录 · " if len(self.test_records) > 1 else ""
            lines.append(
                f"{prefix}{attempt.paper_name}：得分 {attempt.earned_score:g}/{attempt.full_score:g}，"
                f"得分率 {score_rate}，答对 {attempt.correct_count}/{count} 题，"
                f"正确率 {rate}。"
            )
            if len(attempt.answers) < count:
                lines.append("作答明细不完整，知识点统计仅覆盖已提供的题目。")
            elif count:
                marks = [a.correct for a in attempt.answers if a.correct is not None]
                scores = [a.got_score for a in attempt.answers if a.got_score is not None]
                if (len(marks) == count and sum(marks) != attempt.correct_count) or (
                    len(scores) == count and abs(sum(scores) - attempt.earned_score) > 1e-6
                ):
                    lines.append("试卷汇总与逐题明细不一致，请核对成绩。")
            if attempt.full_score and abs(
                attempt.earned_score / attempt.full_score * 100 - attempt.accuracy
            ) > 0.5:
                lines.append("试卷得分率与分值不一致，请核对成绩。")
            if any(a.correct is None or a.got_score is None for a in attempt.answers):
                lines.append("部分题目缺少判分信息，知识点统计分别跳过未知的对错或得分。")
        return lines

    def analyze_java_records(self) -> AnalysisResponse:
        """Java filters by student, so one request can span several courses."""
        groups: dict[str, list[StudentAttempt]] = {}
        records: set[str] = set()
        answers: set[str] = set()
        missing = 0
        for attempt in self.test_records:
            if attempt.record_id in records:
                raise ValueError("考试记录重复")
            records.add(attempt.record_id)
            if self.paper_scope == "papers" and attempt.paper_id not in self.paper_ids:
                raise ValueError("作答超出指定试卷范围")
            by_course = {}
            for answer in attempt.answers:
                if answer.answer_id in answers:
                    raise ValueError("作答记录重复")
                answers.add(answer.answer_id)
                if not answer.course_id.strip() or not answer.point_id.strip():
                    missing += 1
                    continue
                by_course.setdefault(answer.course_id, []).append(answer)
            for course, rows in by_course.items():
                groups.setdefault(course, []).append(attempt.model_copy(update={"answers": rows}))

        lines = self._summary()
        if missing:
            lines.append(f"{missing} 道题缺少课程或知识点编号，未计入知识点统计。")
        if not groups:
            lines.append("暂无可分析的知识点作答记录。")
        for i, (course, attempts) in enumerate(groups.items(), 1):
            subset = self.model_copy(update={"test_records": attempts})
            snapshot = subset.snapshot(authorized_course_id=course)
            result = student_response(
                LearningService().analyze(snapshot),
                authorized_course_id=course,
                point_names={a.point_id: a.point for r in attempts for a in r.answers},
            )
            if len(groups) > 1:
                lines.append(f"课程 {i}")
            lines.append(result.report.full)
        return AnalysisResponse(report=Report(full="\n".join(lines)))

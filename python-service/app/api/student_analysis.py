"""Student snapshot endpoint for trusted Java calls."""

from fastapi import APIRouter
from fastapi.exceptions import RequestValidationError

from app.modules.learning_analytics.java_analysis import StudentAnalysisRequest
from app.schemas.ai_contracts import AnalysisResponse

router = APIRouter(tags=["student-analysis"])


@router.post("/analysis", response_model=AnalysisResponse)
def analyze_student(payload: StudentAnalysisRequest) -> AnalysisResponse:
    """仅分析 Java 已按学生权限过滤的作答快照。"""
    try:
        return payload.analyze_java_records()
    except ValueError as exc:
        raise RequestValidationError([{"loc": ("body",), "msg": "Invalid snapshot"}]) from exc

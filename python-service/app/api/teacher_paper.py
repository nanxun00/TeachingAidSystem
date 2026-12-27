"""Java teacher-paper endpoint and compatibility factory for local demos."""

from fastapi import APIRouter, FastAPI

from app.modules.paper_generation.java_snapshot import generate_teacher_response
from app.schemas.ai_contracts import GenerateResponse
from app.schemas.teacher_paper import TeacherGenerateRequest

router = APIRouter(tags=["teacher-paper"])


@router.post("/paper/generate/teacher", response_model=GenerateResponse)
def generate_teacher_paper(payload: TeacherGenerateRequest) -> GenerateResponse:
    """从 Java 已授权的单课程候选集生成单套试卷。无草稿时返回空列表。"""
    return generate_teacher_response(payload)


def create_teacher_app() -> FastAPI:
    """Run on loopback for integration until the delegated service identity is agreed."""
    from app.main import create_app

    app = create_app()
    app.add_api_route("/paper/generate", generate_teacher_paper, methods=["POST"],
                      response_model=GenerateResponse)
    return app

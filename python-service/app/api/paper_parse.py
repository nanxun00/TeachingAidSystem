"""C1 的 HTTP 入口：Java 五路契约 ``POST /paper/parse``。

对应 Java ``EduAiService.parseQuestions`` → ``POST /paper/parse``（JSON 直传）。
请求与响应模型保持 ``app.schemas.ai_contracts`` 原样，不套平台 Envelope。
"""

from fastapi import APIRouter

from app.api.responses import platform_router
from app.modules.question_ai.text_parsing import parse_paper
from app.schemas.ai_contracts import ParseRequest, ParseResponse

router: APIRouter = platform_router()


@router.post("/paper/parse", response_model=ParseResponse, tags=["question-ai"])
async def parse_paper_text(payload: ParseRequest) -> ParseResponse:
    """把教师粘贴的题目文本解析为候选题目；只返回草稿，不写库。"""
    return parse_paper(payload)

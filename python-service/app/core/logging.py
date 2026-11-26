"""logging.py 配置 teaching_aid 日志，并提供追踪中间件与日志处理器共享的 ContextVar。

app.main 在生命周期启动时调用 configure_logging，随后应用事件和访问事件
都可以通过同一个 Request ID 关联。请求外的启停日志使用默认标记「-」。
"""

import logging
from contextvars import ContextVar

# 同一线程可以交错执行多个请求。ContextVar 让每个异步任务读取自己上下文中的值。
request_id_context: ContextVar[str] = ContextVar("request_id", default="-")


class RequestIdFilter(logging.Filter):
    """在处理器格式化日志前，从中间件设置的上下文补入 request_id 字段。"""

    def filter(self, record: logging.LogRecord) -> bool:
        """就地补全待输出的 record，返回 True 让处理器继续写出。"""
        record.request_id = request_id_context.get()
        return True


def configure_logging(level: str) -> None:
    """按 Settings 提供的 level 配置应用记录器，重复调用时复用处理器。

    Uvicorn 的原生访问日志可能包含查询串。在此关闭该记录器，使遗漏
    --no-access-log 的启动命令也由追踪中间件统一记录访问事件。
    """
    logging.getLogger("uvicorn.access").disabled = True
    logger = logging.getLogger("teaching_aid")
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.addFilter(RequestIdFilter())
        handler.setFormatter(logging.Formatter(
            "%(asctime)s %(levelname)s %(name)s request_id=%(request_id)s %(message)s"
        ))
        logger.addHandler(handler)
    logger.setLevel(level)
    logger.propagate = False

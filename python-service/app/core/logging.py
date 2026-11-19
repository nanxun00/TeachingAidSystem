"""配置 teaching_aid 应用日志，输出到标准错误流。"""

import logging


def configure_logging(level: str) -> None:
    """复用已有处理器，并关闭向根记录器的传播，避免同一事件输出两次。"""
    logger = logging.getLogger("teaching_aid")
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
        logger.addHandler(handler)
    logger.setLevel(level)
    logger.propagate = False

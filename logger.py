import logging
import os
from logging.handlers import TimedRotatingFileHandler

_loggers: dict[str, logging.Logger] = {}
DEFAULT_LOGGER_NAME = "fire40x2discord"


def setup_logger(name: str = DEFAULT_LOGGER_NAME,
                 log_path: str = None,
                 level: int = logging.INFO) -> logging.Logger:
    """设置并返回一个带按日轮转文件处理器的日志器。"""
    if log_path is None:
        log_dir = os.path.join(os.path.dirname(__file__), "logs")
        log_path = os.path.join(log_dir, f"{DEFAULT_LOGGER_NAME}.log")

    logger = logging.getLogger(name)
    logger.setLevel(level)

    if not logger.handlers:
        formatter = logging.Formatter(
            "[%(asctime)s] %(levelname)s - %(name)s - %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )

        try:
            os.makedirs(os.path.dirname(log_path), exist_ok=True)
            file_handler = TimedRotatingFileHandler(
                log_path, when="midnight", backupCount=30, encoding="utf-8"
            )
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)
        except (OSError, PermissionError):
            # 日志目录不可写时，回退到仅控制台日志
            pass

        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

        _loggers[name] = logger

    return logger


def get_logger(name: str = DEFAULT_LOGGER_NAME) -> logging.Logger:
    """获取已有日志器，若不存在则创建新日志器。"""
    if name not in _loggers:
        return setup_logger(name)
    return _loggers[name]

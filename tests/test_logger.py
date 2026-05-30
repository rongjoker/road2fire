import pytest
import os
import logging
import tempfile
from logger import setup_logger, get_logger


def test_setup_logger_creates_file():
    log_path = os.path.join(tempfile.gettempdir(), "test_fire40x2discord.log")
    if os.path.exists(log_path):
        os.remove(log_path)
    logger = setup_logger("test_app", log_path)
    logger.info("测试消息")
    for h in logger.handlers:
        h.flush()
    assert os.path.exists(log_path)
    with open(log_path, "r", encoding="utf-8") as f:
        content = f.read()
    assert "测试消息" in content


def test_get_logger_returns_same_instance():
    logger1 = get_logger()
    logger2 = get_logger()
    assert logger1 is logger2


def test_logger_level_setting():
    log_path = os.path.join(tempfile.gettempdir(), "test_level.log")
    logger = setup_logger("test_level", log_path, level=logging.INFO)
    assert logger.level == logging.INFO

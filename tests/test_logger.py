import pytest
import os
import logging
from logger import setup_logger, get_logger


def test_setup_logger_创建文件():
    log_path = "/tmp/test_fire40x2discord.log"
    if os.path.exists(log_path):
        os.remove(log_path)
    logger = setup_logger("test_app", log_path)
    logger.info("测试消息")
    assert os.path.exists(log_path)


def test_get_logger_返回相同实例():
    logger1 = get_logger()
    logger2 = get_logger()
    assert logger1 is logger2


def test_logger_级别设置():
    logger = setup_logger("test_level", "/tmp/test_level.log", level=logging.INFO)
    assert logger.level == logging.INFO

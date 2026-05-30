import pytest
import os
import json
from login_manager import LoginManager


@pytest.fixture
def temp_cookie_path(tmp_path):
    return str(tmp_path / "test_cookies.json")


def test_save_and_load_cookies(temp_cookie_path):
    manager = LoginManager(cookie_file=temp_cookie_path)
    test_cookies = [{"name": "auth_token", "value": "abc123"}]
    manager.save_cookies(test_cookies)
    assert os.path.exists(temp_cookie_path)
    loaded = manager.load_cookies()
    assert len(loaded) == 1
    assert loaded[0]["name"] == "auth_token"


def test_load_nonexistent_cookie_file_returns_empty_list(temp_cookie_path):
    manager = LoginManager(cookie_file=temp_cookie_path)
    assert manager.load_cookies() == []


def test_has_valid_cookies_returns_true_when_file_exists(temp_cookie_path):
    manager = LoginManager(cookie_file=temp_cookie_path)
    test_cookies = [{"name": "auth_token", "value": "valid"}]
    manager.save_cookies(test_cookies)
    assert manager.has_valid_cookies() is True


def test_has_valid_cookies_returns_false_when_file_missing(temp_cookie_path):
    manager = LoginManager(cookie_file=temp_cookie_path)
    assert manager.has_valid_cookies() is False

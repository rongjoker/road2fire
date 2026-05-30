import json
import os
from typing import List, Dict, Any
from logger import get_logger

logger = get_logger(__name__)


class LoginManager:
    """管理 X 登录状态，负责 Cookie 的保存与加载。"""

    def __init__(self, cookie_file: str = "cookies/x_cookies.json"):
        self.cookie_file = cookie_file

    def save_cookies(self, cookies: List[Dict[str, Any]]):
        """将浏览器 Cookie 保存到文件。"""
        os.makedirs(os.path.dirname(self.cookie_file), exist_ok=True)
        with open(self.cookie_file, "w", encoding="utf-8") as f:
            json.dump(cookies, f, ensure_ascii=False, indent=2)
        logger.info(f"Cookie 已保存到 {self.cookie_file}（共 {len(cookies)} 条）")

    def load_cookies(self) -> List[Dict[str, Any]]:
        """从文件加载 Cookie，文件不存在时返回空列表。"""
        if not os.path.exists(self.cookie_file):
            logger.warning(f"Cookie 文件不存在: {self.cookie_file}")
            return []
        with open(self.cookie_file, "r", encoding="utf-8") as f:
            return json.load(f)

    def has_valid_cookies(self) -> bool:
        """检查是否存在有效的 Cookie 文件。"""
        cookies = self.load_cookies()
        return len(cookies) > 0

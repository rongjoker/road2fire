import json
from datetime import datetime
from typing import List
import requests
from models import Tweet
from logger import get_logger

logger = get_logger(__name__)

MAX_CONTENT_LENGTH = 200  # 每条推文在 Discord 消息中最多显示的字符数
INDEX_MARKS = "①②③④⑤⑥⑦⑧⑨⑩"


class DiscordNotifier:
    """Discord Webhook 推送器。"""

    def __init__(self, webhook_url: str):
        self.webhook_url = webhook_url

    def build_summary(self, tweets: List[Tweet], max_chars: int = 0) -> str:
        """将推文列表格式化为 Discord 摘要消息。

        Args:
            tweets: 推文列表
            max_chars: 最大字符数限制（0 表示不限制）。
                       超出时自动截断末尾博主群组并追加 "… 以及更多推文"。
        """
        if not tweets:
            return ""

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        header = f"📡 fire40x2discord 抓取报告 — {now_str}\n"

        # 按博主分组
        grouped = {}
        for t in tweets:
            grouped.setdefault(t.username, []).append(t)

        # 预构建每个博主的数据块，便于在群组边界处截断
        blocks = []  # list of list[str]
        for username, user_tweets in grouped.items():
            block_lines = [
                f"━━━━━━━━━━━━━━━━━━━━",
                f"🟦 @{username}（{len(user_tweets)} 条新推文）",
                f"━━━━━━━━━━━━━━━━━━━━\n",
            ]
            for idx, t in enumerate(user_tweets, 1):
                content = t.content
                if len(content) > MAX_CONTENT_LENGTH:
                    content = content[:MAX_CONTENT_LENGTH] + "..."

                if idx <= 10:
                    prefix = INDEX_MARKS[idx - 1]
                else:
                    prefix = f"[{idx}]"
                block_lines.append(f"{prefix} {content}")

                if t.media_info:
                    media_str = " ".join(f"[{m}]" for m in t.media_info)
                    block_lines.append(media_str)

                if t.posted_at:
                    time_str = t.posted_at.strftime("%Y-%m-%d %H:%M")
                    block_lines.append(f"🕐 {time_str}")

                block_lines.append("")
            block_lines.append("")
            blocks.append(block_lines)

        if max_chars > 0:
            # 逐块添加，超限时截断并追加提示
            result_lines = [header]
            for block_lines in blocks:
                candidate = result_lines + block_lines
                if len("\n".join(candidate).strip()) > max_chars:
                    result = "\n".join(result_lines).strip()
                    result += "\n\n… 以及更多推文"
                    return result
                result_lines.extend(block_lines)
            return "\n".join(result_lines).strip()

        # 无限制：合并所有块
        lines = [header]
        for block_lines in blocks:
            lines.extend(block_lines)
        return "\n".join(lines).strip()

    def send(self, tweets: List[Tweet]) -> bool:
        """将新推文推送到 Discord。没有新推文时不发送。"""
        if not tweets:
            logger.info("本轮无新推文，跳过 Discord 推送")
            return True

        # Discord Webhook 消息上限 2000 字符，保留 50 字符缓冲区
        message = self.build_summary(tweets, max_chars=1950)
        if not message:
            return True

        payload = {"content": message}
        try:
            resp = requests.post(
                self.webhook_url,
                data=json.dumps(payload),
                headers={"Content-Type": "application/json"},
                timeout=15,
            )
            if resp.status_code in (200, 204):
                logger.info(f"Discord 推送成功（{len(tweets)} 条推文）")
                return True
            else:
                logger.error(f"Discord Webhook 失败: {resp.status_code} {resp.text}")
                return False
        except requests.RequestException as e:
            logger.error(f"Discord Webhook 请求异常: {e}")
            return False

    def send_auth_failure(self) -> bool:
        """发送登录失效告警到 Discord。"""
        payload = {
            "content": "⚠️ fire40x2discord：X 登录已过期，请执行 `python main.py --login` 重新登录"
        }
        try:
            resp = requests.post(
                self.webhook_url,
                data=json.dumps(payload),
                headers={"Content-Type": "application/json"},
                timeout=15,
            )
            return resp.status_code in (200, 204)
        except requests.RequestException:
            return False

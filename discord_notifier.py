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

    def build_user_summary(self, username: str, tweets: List[Tweet]) -> str:
        """将某个博主的多条推文格式化为一条 Discord 摘要消息。"""
        if not tweets:
            return ""

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        lines = [f"📡 fire40x2discord 抓取报告 — {now_str}\n"]
        lines.append(f"━━━━━━━━━━━━━━━━━━━━")
        lines.append(f"🟦 @{username}（{len(tweets)} 条新推文）")
        lines.append(f"━━━━━━━━━━━━━━━━━━━━\n")

        for idx, t in enumerate(tweets, 1):
            content = t.content
            if len(content) > MAX_CONTENT_LENGTH:
                content = content[:MAX_CONTENT_LENGTH] + "..."

            if idx <= 10:
                prefix = INDEX_MARKS[idx - 1]
            else:
                prefix = f"[{idx}]"

            # 媒体标记拼接到内容末尾
            media_str = ""
            if t.media_info:
                media_str = " " + " ".join(f"[{m}]" for m in t.media_info)

            lines.append(f"{prefix} {content}{media_str}")

            if t.posted_at:
                time_str = t.posted_at.strftime("%Y-%m-%d %H:%M")
                lines.append(f"🕐 {time_str}")

            lines.append("")

        return "\n".join(lines).strip()

    def _send_message(self, message: str) -> bool:
        """发送单条消息到 Discord Webhook。"""
        if not message:
            return True

        # Discord Webhook 消息上限 2000 字符，超出则截断
        if len(message) > 1950:
            message = message[:1947] + "..."

        payload = {"content": message}
        try:
            resp = requests.post(
                self.webhook_url,
                data=json.dumps(payload),
                headers={"Content-Type": "application/json"},
                timeout=15,
            )
            if resp.status_code in (200, 204):
                return True
            else:
                logger.error(f"Discord Webhook 失败: {resp.status_code} {resp.text}")
                return False
        except requests.RequestException as e:
            logger.error(f"Discord Webhook 请求异常: {e}")
            return False

    def send(self, tweets: List[Tweet]) -> bool:
        """将新推文推送到 Discord，每个博主独立发送一条消息。"""
        if not tweets:
            logger.info("本轮无新推文，跳过 Discord 推送")
            return True

        # 按博主分组
        grouped = {}
        for t in tweets:
            grouped.setdefault(t.username, []).append(t)

        all_success = True
        for username, user_tweets in grouped.items():
            message = self.build_user_summary(username, user_tweets)
            success = self._send_message(message)
            if success:
                logger.info(f"@{username}: Discord 推送成功（{len(user_tweets)} 条推文）")
            else:
                logger.error(f"@{username}: Discord 推送失败")
                all_success = False

        return all_success

    def send_auth_failure(self) -> bool:
        """发送登录失效告警到 Discord。"""
        return self._send_message(
            "⚠️ fire40x2discord：X 登录已过期，请执行 `python main.py --login` 重新登录"
        )

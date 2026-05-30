import pytest
from datetime import datetime
from models import Tweet
from discord_notifier import DiscordNotifier


def test_构建摘要_单用户():
    notifier = DiscordNotifier(webhook_url="https://discord.com/api/webhooks/test")
    tweets = [
        Tweet(tweet_id="1", username="user1", content="你好",
              posted_at=datetime(2026, 5, 30, 14, 0, 0)),
        Tweet(tweet_id="2", username="user1", content="世界",
              posted_at=datetime(2026, 5, 30, 14, 5, 0)),
    ]
    summary = notifier.build_summary(tweets)
    assert "@user1" in summary
    assert "2 条新推文" in summary
    assert "①" in summary
    assert "②" in summary


def test_构建摘要_多用户():
    notifier = DiscordNotifier(webhook_url="https://discord.com/api/webhooks/test")
    tweets = [
        Tweet(tweet_id="1", username="user_a", content="A 的消息",
              posted_at=datetime(2026, 5, 30, 14, 0, 0)),
        Tweet(tweet_id="2", username="user_b", content="B 的消息",
              posted_at=datetime(2026, 5, 30, 14, 0, 0)),
    ]
    summary = notifier.build_summary(tweets)
    assert "@user_a" in summary
    assert "@user_b" in summary


def test_构建摘要_包含媒体标记():
    notifier = DiscordNotifier(webhook_url="https://discord.com/api/webhooks/test")
    tweets = [
        Tweet(tweet_id="1", username="u", content="查看 [img] [video]",
              media_info=["img", "video"],
              posted_at=datetime(2026, 5, 30, 14, 0, 0)),
    ]
    summary = notifier.build_summary(tweets)
    assert "[img]" in summary
    assert "[video]" in summary


def test_构建摘要_空列表返回空字符串():
    notifier = DiscordNotifier(webhook_url="https://discord.com/api/webhooks/test")
    summary = notifier.build_summary([])
    assert summary == ""


def test_长内容截断():
    notifier = DiscordNotifier(webhook_url="https://discord.com/api/webhooks/test")
    long = "a" * 500
    tweet = Tweet(tweet_id="1", username="u", content=long,
                  posted_at=datetime(2026, 5, 30, 14, 0, 0))
    summary = notifier.build_summary([tweet])
    assert "..." in summary
    assert len(summary) < 700


def test_推文序号_超过10条使用数字():
    notifier = DiscordNotifier(webhook_url="https://discord.com/api/webhooks/test")
    tweets = [
        Tweet(tweet_id=str(i), username="u", content=f"推文{i}",
              posted_at=datetime(2026, 5, 30, 14, 0, 0))
        for i in range(15)
    ]
    summary = notifier.build_summary(tweets)
    assert "[11]" in summary  # 第11条使用数字编号

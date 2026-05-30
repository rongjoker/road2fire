import json
import pytest
from datetime import datetime
from models import Tweet
from discord_notifier import DiscordNotifier


def test_build_user_summary_single_user():
    notifier = DiscordNotifier(webhook_url="https://discord.com/api/webhooks/test")
    tweets = [
        Tweet(tweet_id="1", username="user1", content="你好",
              posted_at=datetime(2026, 5, 30, 14, 0, 0)),
        Tweet(tweet_id="2", username="user1", content="世界",
              posted_at=datetime(2026, 5, 30, 14, 5, 0)),
    ]
    summary = notifier.build_user_summary("user1", tweets)
    assert "@user1" in summary
    assert "2 条新推文" in summary
    assert "①" in summary
    assert "②" in summary


def test_build_user_summary_with_media_markers():
    notifier = DiscordNotifier(webhook_url="https://discord.com/api/webhooks/test")
    tweets = [
        Tweet(tweet_id="1", username="u", content="查看 [img] [video]",
              media_info=["img", "video"],
              posted_at=datetime(2026, 5, 30, 14, 0, 0)),
    ]
    summary = notifier.build_user_summary("u", tweets)
    assert "[img]" in summary
    assert "[video]" in summary


def test_build_user_summary_empty_list_returns_empty_string():
    notifier = DiscordNotifier(webhook_url="https://discord.com/api/webhooks/test")
    summary = notifier.build_user_summary("u", [])
    assert summary == ""


def test_long_content_truncated():
    notifier = DiscordNotifier(webhook_url="https://discord.com/api/webhooks/test")
    long = "a" * 500
    tweet = Tweet(tweet_id="1", username="u", content=long,
                  posted_at=datetime(2026, 5, 30, 14, 0, 0))
    summary = notifier.build_user_summary("u", [tweet])
    assert "..." in summary
    assert len(summary) < 700


def test_tweet_index_uses_numbers_after_10():
    notifier = DiscordNotifier(webhook_url="https://discord.com/api/webhooks/test")
    tweets = [
        Tweet(tweet_id=str(i), username="u", content=f"推文{i}",
              posted_at=datetime(2026, 5, 30, 14, 0, 0))
        for i in range(15)
    ]
    summary = notifier.build_user_summary("u", tweets)
    assert "[11]" in summary


def test_send_groups_by_user(monkeypatch):
    """send() 应该为每个博主单独发送一条消息。"""
    sent_messages = []

    def fake_post(url, data, headers, timeout):
        sent_messages.append(json.loads(data))
        return type("Resp", (), {"status_code": 204})()

    monkeypatch.setattr("discord_notifier.requests.post", fake_post)

    notifier = DiscordNotifier(webhook_url="https://discord.com/api/webhooks/test")
    tweets = [
        Tweet(tweet_id="1", username="user_a", content="A1",
              posted_at=datetime(2026, 5, 30, 14, 0, 0)),
        Tweet(tweet_id="2", username="user_a", content="A2",
              posted_at=datetime(2026, 5, 30, 14, 0, 0)),
        Tweet(tweet_id="3", username="user_b", content="B1",
              posted_at=datetime(2026, 5, 30, 14, 0, 0)),
    ]
    notifier.send(tweets)
    # 应该发送了 2 条消息（user_a 和 user_b 各一条）
    assert len(sent_messages) == 2
    assert "@user_a" in sent_messages[0]["content"]
    assert "@user_b" in sent_messages[1]["content"]


def test_send_no_tweets_does_nothing(monkeypatch):
    """没有推文时不发送任何消息。"""
    sent = []

    def fake_post(url, data, headers, timeout):
        sent.append(json.loads(data))
        return type("Resp", (), {"status_code": 204})()

    monkeypatch.setattr("discord_notifier.requests.post", fake_post)
    notifier = DiscordNotifier(webhook_url="https://discord.com/api/webhooks/test")
    notifier.send([])
    assert len(sent) == 0

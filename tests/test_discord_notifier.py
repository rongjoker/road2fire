import pytest
from datetime import datetime
from models import Tweet
from discord_notifier import DiscordNotifier


def test_build_summary_single_user():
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


def test_build_summary_multiple_users():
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


def test_build_summary_with_media_markers():
    notifier = DiscordNotifier(webhook_url="https://discord.com/api/webhooks/test")
    tweets = [
        Tweet(tweet_id="1", username="u", content="查看 [img] [video]",
              media_info=["img", "video"],
              posted_at=datetime(2026, 5, 30, 14, 0, 0)),
    ]
    summary = notifier.build_summary(tweets)
    assert "[img]" in summary
    assert "[video]" in summary


def test_build_summary_empty_list_returns_empty_string():
    notifier = DiscordNotifier(webhook_url="https://discord.com/api/webhooks/test")
    summary = notifier.build_summary([])
    assert summary == ""


def test_long_content_truncated():
    notifier = DiscordNotifier(webhook_url="https://discord.com/api/webhooks/test")
    long = "a" * 500
    tweet = Tweet(tweet_id="1", username="u", content=long,
                  posted_at=datetime(2026, 5, 30, 14, 0, 0))
    summary = notifier.build_summary([tweet])
    assert "..." in summary
    assert len(summary) < 700


def test_tweet_index_uses_numbers_after_10():
    notifier = DiscordNotifier(webhook_url="https://discord.com/api/webhooks/test")
    tweets = [
        Tweet(tweet_id=str(i), username="u", content=f"推文{i}",
              posted_at=datetime(2026, 5, 30, 14, 0, 0))
        for i in range(15)
    ]
    summary = notifier.build_summary(tweets)
    assert "[11]" in summary


def test_max_chars_truncates_last_group():
    notifier = DiscordNotifier(webhook_url="https://discord.com/api/webhooks/test")
    tweets = []
    for user in ["user_a", "user_b"]:
        for i in range(5):
            tweets.append(
                Tweet(
                    tweet_id=f"{user}_{i}", username=user,
                    content=f"这是一条来自 {user} 的长推文，编号 {i}。" * 3,
                    posted_at=datetime(2026, 5, 30, 14, 0, 0),
                )
            )
    summary = notifier.build_summary(tweets, max_chars=800)
    assert "user_a" in summary
    assert "user_b" not in summary
    assert "… 以及更多推文" in summary


def test_max_chars_does_not_truncate_under_limit():
    notifier = DiscordNotifier(webhook_url="https://discord.com/api/webhooks/test")
    tweets = [
        Tweet(tweet_id="1", username="u", content="短消息",
              posted_at=datetime(2026, 5, 30, 14, 0, 0)),
    ]
    summary = notifier.build_summary(tweets, max_chars=2000)
    assert "短消息" in summary
    assert "以及更多推文" not in summary


def test_max_chars_zero_means_no_limit():
    notifier = DiscordNotifier(webhook_url="https://discord.com/api/webhooks/test")
    tweets = [
        Tweet(tweet_id="1", username="u", content="消息",
              posted_at=datetime(2026, 5, 30, 14, 0, 0)),
    ]
    summary = notifier.build_summary(tweets, max_chars=0)
    assert "消息" in summary

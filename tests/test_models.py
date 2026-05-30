import pytest
from datetime import datetime
from models import Tweet


def test_tweet_创建():
    t = Tweet(
        tweet_id="123456",
        username="elonmusk",
        content="Hello world",
        media_info=["img"],
        posted_at=datetime(2026, 5, 30, 12, 0, 0),
        tweet_url="https://x.com/elonmusk/status/123456",
    )
    assert t.tweet_id == "123456"
    assert t.username == "elonmusk"
    assert t.content == "Hello world"


def test_tweet_media_info_默认空列表():
    t = Tweet(
        tweet_id="789",
        username="jack",
        content="无媒体",
        posted_at=datetime(2026, 5, 30, 12, 0, 0),
    )
    assert t.media_info == []


def test_tweet_to_dict():
    t = Tweet(
        tweet_id="1",
        username="user",
        content="test",
        posted_at=datetime(2026, 5, 30, 12, 0, 0),
    )
    d = t.to_dict()
    assert d["tweet_id"] == "1"
    assert d["username"] == "user"
    assert d["pushed"] == 0


def test_tweet_from_dict():
    data = {
        "tweet_id": "2",
        "username": "user2",
        "content": "来自字典",
        "media_info": '["video"]',
        "posted_at": "2026-05-30 12:00:00",
        "tweet_url": "https://x.com/user2/status/2",
        "pushed": 0,
    }
    t = Tweet.from_dict(data)
    assert t.tweet_id == "2"
    assert t.media_info == ["video"]
    assert t.posted_at == datetime(2026, 5, 30, 12, 0, 0)

import json
import pytest
from datetime import datetime
from models import Tweet


def test_tweet_creation():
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


def test_tweet_media_info_defaults_to_empty_list():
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
        media_info=["img", "video"],
        posted_at=datetime(2026, 5, 30, 12, 0, 0),
        fetched_at=datetime(2026, 5, 30, 12, 5, 0),
    )
    d = t.to_dict()
    assert d["tweet_id"] == "1"
    assert d["username"] == "user"
    assert d["pushed"] == 0
    assert d["posted_at"] == "2026-05-30 12:00:00"
    assert d["fetched_at"] == "2026-05-30 12:05:00"
    assert d["media_info"] == json.dumps(["img", "video"])


def test_tweet_to_dict_none_datetimes():
    """to_dict keeps None when posted_at and fetched_at are None."""
    t = Tweet(
        tweet_id="1",
        username="user",
        content="test",
    )
    d = t.to_dict()
    assert d["posted_at"] is None
    assert d["fetched_at"] is None
    assert d["media_info"] == json.dumps([])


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
    assert t.content == "来自字典"
    assert t.tweet_url == "https://x.com/user2/status/2"
    assert t.pushed == 0


def test_tweet_from_dict_missing_optional_keys():
    """from_dict handles missing optional keys gracefully."""
    data = {
        "tweet_id": "3",
        "username": "user3",
    }
    t = Tweet.from_dict(data)
    assert t.tweet_id == "3"
    assert t.username == "user3"
    assert t.content == ""
    assert t.media_info == []
    assert t.posted_at is None
    assert t.fetched_at is None
    assert t.tweet_url == ""
    assert t.pushed == 0


def test_tweet_from_dict_media_info_already_list():
    """from_dict handles when media_info is already a Python list."""
    data = {
        "tweet_id": "4",
        "username": "user4",
        "content": "列表媒体",
        "media_info": ["photo"],
        "posted_at": "2026-05-30 12:00:00",
        "tweet_url": "https://x.com/user4/status/4",
        "pushed": 1,
    }
    t = Tweet.from_dict(data)
    assert t.media_info == ["photo"]
    assert t.pushed == 1


def test_tweet_roundtrip():
    """Serialization roundtrip preserves all fields."""
    original = Tweet(
        tweet_id="42",
        username="roundtrip",
        content="往返测试",
        media_info=["img", "video"],
        posted_at=datetime(2026, 5, 30, 12, 30, 0),
        tweet_url="https://x.com/roundtrip/status/42",
        fetched_at=datetime(2026, 5, 30, 12, 35, 0),
        pushed=1,
    )
    d = original.to_dict()
    restored = Tweet.from_dict(d)
    assert restored.tweet_id == original.tweet_id
    assert restored.username == original.username
    assert restored.content == original.content
    assert restored.media_info == original.media_info
    assert restored.posted_at == original.posted_at
    assert restored.tweet_url == original.tweet_url
    assert restored.fetched_at == original.fetched_at
    assert restored.pushed == original.pushed

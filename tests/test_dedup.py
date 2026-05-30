import pytest
from datetime import datetime
from models import Tweet
from dedup import DedupEngine


class MockDatabase:
    """模拟数据库，用于去重测试。"""
    def __init__(self, existing_ids=None):
        self.existing_ids = existing_ids or set()

    def get_tweet_ids_by_username(self, username):
        return self.existing_ids


def test_全部新推文_不过滤():
    db = MockDatabase(existing_ids=set())
    engine = DedupEngine(db)
    tweets = [
        Tweet(tweet_id="1", username="u", content="a",
              posted_at=datetime(2026, 5, 30, 12, 0, 0)),
        Tweet(tweet_id="2", username="u", content="b",
              posted_at=datetime(2026, 5, 30, 12, 0, 0)),
    ]
    result = engine.filter_new(tweets)
    assert len(result) == 2


def test_部分重复_只返回新的():
    db = MockDatabase(existing_ids={"1"})
    engine = DedupEngine(db)
    tweets = [
        Tweet(tweet_id="1", username="u", content="a",
              posted_at=datetime(2026, 5, 30, 12, 0, 0)),
        Tweet(tweet_id="2", username="u", content="b",
              posted_at=datetime(2026, 5, 30, 12, 0, 0)),
    ]
    result = engine.filter_new(tweets)
    assert len(result) == 1
    assert result[0].tweet_id == "2"


def test_全部重复_返回空():
    db = MockDatabase(existing_ids={"1", "2"})
    engine = DedupEngine(db)
    tweets = [
        Tweet(tweet_id="1", username="u", content="a",
              posted_at=datetime(2026, 5, 30, 12, 0, 0)),
        Tweet(tweet_id="2", username="u", content="b",
              posted_at=datetime(2026, 5, 30, 12, 0, 0)),
    ]
    result = engine.filter_new(tweets)
    assert len(result) == 0


def test_空输入_返回空():
    db = MockDatabase(existing_ids=set())
    engine = DedupEngine(db)
    result = engine.filter_new([])
    assert result == []


def test_多个用户名_各自去重():
    """测试跨用户时，不同用户的推文不会被误判为重复。"""
    db = MockDatabase(existing_ids={"a1"})
    engine = DedupEngine(db)
    tweets = [
        Tweet(tweet_id="a1", username="user_a", content="已存在",
              posted_at=datetime(2026, 5, 30, 12, 0, 0)),
        Tweet(tweet_id="b1", username="user_b", content="新推文",
              posted_at=datetime(2026, 5, 30, 12, 0, 0)),
    ]
    result = engine.filter_new(tweets)
    assert len(result) == 1
    assert result[0].tweet_id == "b1"

import pytest
from datetime import datetime
from database import Database
from models import Tweet


@pytest.fixture
def db():
    """Integration test: requires a running MySQL with fire40x2discord DB."""
    d = Database(
        host="127.0.0.1",
        port=3306,
        user="root",
        password="your_password",
        database="fire40x2discord",
    )
    d.create_table()
    yield d
    d.execute("DELETE FROM tweets")
    d.close()


def test_insert_and_check_exists(db):
    t = Tweet(
        tweet_id="test_001",
        username="testuser",
        content="测试内容",
        posted_at=datetime(2026, 5, 30, 12, 0, 0),
        tweet_url="https://x.com/testuser/status/test_001",
    )
    db.insert_tweet(t)
    assert db.tweet_exists("test_001") is True
    assert db.tweet_exists("nonexistent_id") is False


def test_duplicate_insertion_graceful(db):
    t1 = Tweet(tweet_id="dup_001", username="u1", content="第一条",
               posted_at=datetime(2026, 5, 30, 12, 0, 0))
    t2 = Tweet(tweet_id="dup_001", username="u1", content="第二条",
               posted_at=datetime(2026, 5, 30, 12, 0, 0))
    db.insert_tweet(t1)
    db.insert_tweet(t2)
    count = db.execute("SELECT COUNT(*) as cnt FROM tweets WHERE tweet_id='dup_001'")
    assert count[0]["cnt"] == 1


def test_get_tweet_ids_by_username(db):
    t1 = Tweet(tweet_id="a1", username="user_a", content="a1",
               posted_at=datetime(2026, 5, 30, 12, 0, 0))
    t2 = Tweet(tweet_id="a2", username="user_a", content="a2",
               posted_at=datetime(2026, 5, 30, 12, 0, 0))
    t3 = Tweet(tweet_id="b1", username="user_b", content="b1",
               posted_at=datetime(2026, 5, 30, 12, 0, 0))
    db.insert_tweet(t1)
    db.insert_tweet(t2)
    db.insert_tweet(t3)
    ids = db.get_tweet_ids_by_username("user_a")
    assert "a1" in ids
    assert "a2" in ids
    assert "b1" not in ids

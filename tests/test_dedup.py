import pytest
from datetime import datetime
from models import Tweet
from dedup import DedupEngine


class MockDatabase:
    """Mock database for dedup testing."""
    def __init__(self, existing_ids=None):
        self.existing_ids = existing_ids or set()

    def get_tweet_ids_by_username(self, username):
        return self.existing_ids


def test_all_new_tweets_no_filter():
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


def test_partial_duplicates_returns_only_new():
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


def test_all_duplicates_returns_empty():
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


def test_empty_input_returns_empty():
    db = MockDatabase(existing_ids=set())
    engine = DedupEngine(db)
    result = engine.filter_new([])
    assert result == []


def test_multiple_users_dedup_separately():
    """Cross-user tweet IDs should not be mistaken as duplicates."""
    db = MockDatabase(existing_ids={"a1"})
    engine = DedupEngine(db)
    tweets = [
        Tweet(tweet_id="a1", username="user_a", content="existing",
              posted_at=datetime(2026, 5, 30, 12, 0, 0)),
        Tweet(tweet_id="b1", username="user_b", content="new_tweet",
              posted_at=datetime(2026, 5, 30, 12, 0, 0)),
    ]
    result = engine.filter_new(tweets)
    assert len(result) == 1
    assert result[0].tweet_id == "b1"

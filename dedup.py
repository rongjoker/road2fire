from typing import List, Set
from models import Tweet
from database import Database


class DedupEngine:
    """推文去重引擎，与数据库比对过滤出新增推文。"""

    def __init__(self, db: Database):
        self.db = db

    def filter_new(self, tweets: List[Tweet]) -> List[Tweet]:
        """过滤出数据库中不存在的推文。"""
        if not tweets:
            return []

        # 按用户名批量查询已存在的推文 ID
        usernames: Set[str] = {t.username for t in tweets}
        existing_ids: Set[str] = set()
        for username in usernames:
            existing_ids.update(self.db.get_tweet_ids_by_username(username))

        new_tweets = [t for t in tweets if t.tweet_id not in existing_ids]
        return new_tweets

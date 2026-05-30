import mysql.connector
from mysql.connector import Error
from typing import List, Set, Dict, Any
from models import Tweet
from logger import get_logger

logger = get_logger(__name__)


class Database:
    """MySQL 数据库操作封装。"""

    def __init__(self, host: str, port: int, user: str, password: str, database: str):
        self.config = {
            "host": host,
            "port": port,
            "user": user,
            "password": password,
            "database": database,
        }
        self._connection = None

    def _connect(self):
        if self._connection is None or not self._connection.is_connected():
            self._connection = mysql.connector.connect(**self.config)
        return self._connection

    def execute(self, query: str, params: tuple = None) -> List[Dict[str, Any]]:
        """执行 SQL 语句。SELECT 返回结果列表，其他返回空列表。"""
        conn = self._connect()
        cursor = None
        try:
            cursor = conn.cursor(dictionary=True)
            cursor.execute(query, params)
            if query.strip().upper().startswith("SELECT"):
                return cursor.fetchall()
            conn.commit()
            return []
        except Error as e:
            logger.debug(f"数据库错误: {e}")
            conn.rollback()
            raise
        finally:
            if cursor:
                cursor.close()

    def create_table(self):
        """确保 tweets 表存在。"""
        self.execute("""
            CREATE TABLE IF NOT EXISTS tweets (
              id INT AUTO_INCREMENT PRIMARY KEY,
              tweet_id VARCHAR(50) NOT NULL UNIQUE,
              username VARCHAR(50) NOT NULL,
              content TEXT,
              media_info JSON,
              posted_at DATETIME,
              tweet_url VARCHAR(255),
              fetched_at DATETIME DEFAULT CURRENT_TIMESTAMP,
              pushed TINYINT(1) DEFAULT 0,
              INDEX idx_username (username),
              INDEX idx_tweet_id (tweet_id),
              INDEX idx_pushed (pushed)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """)
        logger.info("数据库表 tweets 已确认存在")

    def tweet_exists(self, tweet_id: str) -> bool:
        """检查推文是否已存在于数据库。"""
        result = self.execute(
            "SELECT COUNT(*) as cnt FROM tweets WHERE tweet_id = %s", (tweet_id,)
        )
        return result[0]["cnt"] > 0

    def get_tweet_ids_by_username(self, username: str) -> Set[str]:
        """获取某个博主的所有已存推文 ID 集合。"""
        result = self.execute(
            "SELECT tweet_id FROM tweets WHERE username = %s", (username,)
        )
        return {row["tweet_id"] for row in result}

    def insert_tweet(self, tweet: Tweet):
        """插入一条推文，若重复则静默跳过。"""
        data = tweet.to_dict()
        try:
            self.execute(
                """INSERT INTO tweets (tweet_id, username, content, media_info,
                   posted_at, tweet_url, pushed)
                   VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                (
                    data["tweet_id"],
                    data["username"],
                    data["content"],
                    data.get("media_info", "[]"),
                    data.get("posted_at"),
                    data.get("tweet_url", ""),
                    tweet.pushed,
                ),
            )
            logger.debug(f"已插入推文 {tweet.tweet_id}")
        except Error as e:
            if "Duplicate entry" in str(e):
                logger.debug(f"重复推文 {tweet.tweet_id}，已跳过")
            else:
                raise

    def get_unpushed_tweets(self) -> List[Tweet]:
        """获取所有未推送的推文，按用户名和发布时间排序。"""
        rows = self.execute(
            "SELECT * FROM tweets WHERE pushed = 0 ORDER BY username, posted_at"
        )
        return [Tweet.from_dict(row) for row in rows]

    def mark_tweets_pushed(self, tweet_ids: List[str]):
        """将指定推文标记为已推送。"""
        if not tweet_ids:
            return
        # 使用参数化查询，一次性更新所有 ID
        placeholders = ",".join(["%s"] * len(tweet_ids))
        self.execute(
            f"UPDATE tweets SET pushed = 1 WHERE tweet_id IN ({placeholders})",
            tuple(tweet_ids),
        )
        logger.debug(f"已将 {len(tweet_ids)} 条推文标记为已推送")

    def close(self):
        """关闭数据库连接。"""
        if self._connection:
            try:
                if self._connection.is_connected():
                    self._connection.close()
                    logger.info("数据库连接已关闭")
            except Error:
                pass
        self._connection = None

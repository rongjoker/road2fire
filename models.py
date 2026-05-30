from dataclasses import dataclass, field, asdict
from datetime import datetime
import json
from typing import List, Optional


@dataclass
class Tweet:
    """推文数据模型。"""
    tweet_id: str                         # X 推文唯一 ID
    username: str                         # 博主用户名
    content: str = ""                     # 推文内容（已替换媒体为占位符）
    media_info: List[str] = field(default_factory=list)  # 媒体类型，如 ["img","video"]
    posted_at: Optional[datetime] = None  # 推文发布时间
    tweet_url: str = ""                   # 推文原始链接
    fetched_at: Optional[datetime] = None # 抓取时间
    pushed: int = 0                       # 是否已推送（0/1）

    def to_dict(self) -> dict:
        """转为字典，供数据库插入使用。"""
        d = asdict(self)
        if self.posted_at and isinstance(self.posted_at, datetime):
            d["posted_at"] = self.posted_at.strftime("%Y-%m-%d %H:%M:%S")
        if self.fetched_at and isinstance(self.fetched_at, datetime):
            d["fetched_at"] = self.fetched_at.strftime("%Y-%m-%d %H:%M:%S")
        if isinstance(d["media_info"], list):
            d["media_info"] = json.dumps(d["media_info"])
        return d

    @classmethod
    def from_dict(cls, data: dict) -> "Tweet":
        """从数据库查询结果字典还原 Tweet 对象。"""
        media_info = data.get("media_info", "[]")
        if isinstance(media_info, str):
            media_info = json.loads(media_info)
        posted_at = data.get("posted_at")
        if posted_at and isinstance(posted_at, str):
            posted_at = datetime.strptime(posted_at, "%Y-%m-%d %H:%M:%S")
        fetched_at = data.get("fetched_at")
        if fetched_at and isinstance(fetched_at, str):
            fetched_at = datetime.strptime(fetched_at, "%Y-%m-%d %H:%M:%S")
        return cls(
            tweet_id=data["tweet_id"],
            username=data["username"],
            content=data.get("content", ""),
            media_info=media_info,
            posted_at=posted_at,
            tweet_url=data.get("tweet_url", ""),
            fetched_at=fetched_at,
            pushed=data.get("pushed", 0),
        )

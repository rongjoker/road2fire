CREATE DATABASE IF NOT EXISTS fire40x2discord
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE fire40x2discord;

CREATE TABLE IF NOT EXISTS tweets (
  id INT AUTO_INCREMENT PRIMARY KEY,
  tweet_id VARCHAR(50) NOT NULL UNIQUE COMMENT 'X 推文唯一 ID',
  username VARCHAR(50) NOT NULL COMMENT '博主用户名',
  content TEXT COMMENT '推文内容（已替换媒体为占位符）',
  media_info JSON COMMENT '媒体类型标记，如 ["img","video"]',
  posted_at DATETIME COMMENT '推文发布时间',
  tweet_url VARCHAR(255) COMMENT '推文原始链接',
  fetched_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '抓取时间',
  pushed TINYINT(1) DEFAULT 0 COMMENT '是否已推送到 Discord',
  INDEX idx_username (username),
  INDEX idx_tweet_id (tweet_id),
  INDEX idx_pushed (pushed)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

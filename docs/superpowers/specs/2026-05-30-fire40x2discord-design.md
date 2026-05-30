# fire40x2discord 设计文档

> X(Twitter) 推文监控工具 — 定时抓取指定博主推文，去重后推送至 Discord

## 1. 项目概述

一个 Python 后台守护进程，使用 Playwright 自动化抓取 X 上指定博主的推文，存储到本地 MySQL 数据库进行去重，并将新推文汇总推送到 Discord 频道。抓取间隔精确到分钟，可配置。

## 2. 项目结构

```
fire40x2discord/
├── main.py                   # 入口，守护进程调度
├── config.yaml               # 配置文件
├── crawler.py                # Playwright 抓取逻辑
├── login_manager.py          # 登录/Cookie 管理
├── database.py               # MySQL 连接与操作
├── dedup.py                  # 推文去重逻辑
├── discord_notifier.py       # Discord 推送
├── models.py                 # 数据模型
├── requirements.txt          # Python 依赖
├── schema.sql                # 建表语句
├── cookies/                  # Cookie 文件存储目录
└── logs/                     # 日志文件目录
```

## 3. 模块职责

| 模块 | 职责 |
|------|------|
| `main.py` | 读取配置、初始化各模块、守护进程循环调度、协调全流程 |
| `crawler.py` | 用 Playwright 打开博主页面、等待推文加载、解析提取结构化数据 |
| `login_manager.py` | 管理 X 登录状态：检测 cookie 有效性、过期时提示用户重新登录 |
| `database.py` | MySQL 连接池管理、建表、增删查操作 |
| `dedup.py` | 将新抓取推文与数据库比对，过滤出真正新增的推文 |
| `discord_notifier.py` | 将新增推文列表格式化，通过 Webhook 发送到 Discord |
| `models.py` | 推文数据模型定义，统一结构化接口 |

## 4. 数据流

```
main.py 开始一个抓取轮次
    ↓
crawler.py 逐个抓取博主的最新推文 (首次加载可见，约15-20条，不滚动)
    ↓
models.py 将原始数据转为结构化对象
    ↓
dedup.py 与 MySQL 中 tweets 表比对 (按 tweet_id) → 过滤出新推文
    ↓
database.py 将新推文插入 tweets 表
    ↓ (有新推文)
discord_notifier.py 格式化并推送到 Discord
    ↓ (无新推文)
仅记录日志，不推送
    ↓
main.py 循环，间隔 config.interval_minutes 分钟后开始下一轮
```

## 5. 数据库设计

### 数据库名：`fire40x2discord`

### 唯一表：`tweets`

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | INT AUTO_INCREMENT PK | 自增主键 |
| `tweet_id` | VARCHAR(50) UNIQUE | X 推文唯一 ID，去重依据 |
| `username` | VARCHAR(50) NOT NULL | 博主用户名 |
| `content` | TEXT | 推文内容文本 |
| `media_info` | JSON | 媒体类型标记 (`["img", "video", "link"]`) |
| `posted_at` | DATETIME | 推文发布时间 |
| `tweet_url` | VARCHAR(255) | 推文原始链接 |
| `fetched_at` | DATETIME DEFAULT CURRENT_TIMESTAMP | 抓取时间 |
| `pushed` | TINYINT(1) DEFAULT 0 | 是否已推送到 Discord |

索引：`tweet_id`(UNIQUE)、`username`、`pushed`

### 建表语句

```sql
CREATE DATABASE IF NOT EXISTS fire40x2discord
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE fire40x2discord;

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
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
```

## 6. 配置文件 (`config.yaml`)

```yaml
# 抓取间隔（分钟），精确到分钟
interval_minutes: 60

# Discord Webhook 配置
discord:
  webhook_url: "https://discord.com/api/webhooks/..."

# MySQL 数据库配置
database:
  host: "127.0.0.1"
  port: 3306
  user: "root"
  password: "your_password"
  database: "fire40x2discord"

# Cookie 文件路径（默认值）
cookie_file: "cookies/x_cookies.json"

# Playwright 配置
playwright:
  headless: true
  timeout_ms: 30000

# 博主列表（X 用户名）
followed_users:
  - elonmusk
  - jack
```

## 7. Discord 推送格式

### 有新推文时

```
📡 fire40x2discord 抓取报告 — 2026-05-30 14:00

━━━━━━━━━━━━━━━━━━━━
🟦 @elonmusk (2 条新推文)
━━━━━━━━━━━━━━━━━━━━

① 刚刚发布了新版本的更新说明...
[img] [video]
🕐 2026-05-30 13:45

② 感谢大家的支持...
[img]
🕐 2026-05-30 13:22

━━━━━━━━━━━━━━━━━━━━
🟩 @jack (1 条新推文)
━━━━━━━━━━━━━━━━━━━━

① 今天天气真好
🕐 2026-05-30 12:30
```

- 图片/视频/链接分别替换为 `[img]` `[video]` `[link]` 占位符，避免 Discord 渲染
- 按博主分组，每条推文显示内容摘要、媒体标记和发布时间
- 抓取失败的博主标注 ❌

### 无新推文时

不推送任何 Discord 消息，仅记录到日志。

## 8. 登录与 Cookie 管理

- 首次运行：通过 `python main.py --login` 启动
- Playwright 打开浏览器窗口 → 用户手动登录 X → 按 Enter 保存 cookies
- Cookie 保存到 `cookies/x_cookies.json`
- 守护进程启动时自动加载 cookie，若失效：
  - 终端打印醒目提示
  - 推送 Discord 告警
  - 每 5 分钟自动重试
- 用户执行 `python main.py --login` 重新登录覆盖 cookie，主进程自动恢复

## 9. 命令行接口

| 命令 | 说明 |
|------|------|
| `python main.py` | 启动守护进程 |
| `python main.py --login` | 登录/重新登录 X |
| `python main.py --check` | 立即执行一次抓取+推送（测试用） |

## 10. 抓取策略

- 每次打开博主主页，仅抓取首次加载可见的推文（约 15-20 条），不滚动页面
- 随机 User-Agent，请求间随机延迟 3-7 秒，模拟自然用户行为
- 优先拦截 X 内部 API 响应以获取结构化推文数据；失败时回退到 DOM 解析
- 媒体内容（图片/视频/链接）替换为 `[img]` / `[video]` / `[link]` 占位符

## 11. 日志

- 存储路径：`logs/fire40x2discord.log`
- 按日期自动轮转：`logs/fire40x2discord.2026-05-30.log`
- 最多保留 30 天历史日志
- 记录内容：每次抓取的开始/结束、各博主抓取结果、新增推文数量、推送结果、异常错误

## 12. 错误处理

| 场景 | 处理方式 |
|------|----------|
| 单个博主抓取失败 | 跳过该博主，继续其他，日志记录原因 |
| 全部博主抓取失败 | 日志记录 + Discord 推送告警 |
| Discord 推送失败 | 日志记录，不影响下一轮（推文已存，可后续补推） |
| MySQL 断开 | 重试 3 次（间隔 5 秒），仍失败则退出进程 |
| Cookie 过期 | 日志记录 + Discord 推送告警，等待手动重新登录 |
| 程序意外退出 | 重启后自动清理半拉子状态 |

## 13. 依赖

```
playwright>=1.40.0
PyYAML>=6.0
mysql-connector-python>=8.0
requests>=2.28.0
```

## 14. 后续可扩展方向

- 支持按博主单独配置抓取频率
- 支持多 Discord 频道推送
- 支持推文中的关键词过滤/告警
- 支持推文评论抓取
- 提供 Web 管理界面

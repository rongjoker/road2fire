# fire40x2discord 设计文档（最新实现）

> X(Twitter) 推文监控工具 — 定时抓取指定博主推文，去重后推送至 Discord

## 1. 项目概述

一个 Python 后台守护进程，使用 Playwright + 真实 Chrome（`channel="chrome"`）自动化抓取 X 上指定博主的推文，存储到本地 MySQL 数据库进行去重，并将新推文按博主分组分别推送到 Discord 频道。抓取间隔精确到分钟，可配置。

## 2. 项目结构

```
fire40x2discord/
├── main.py                 # 入口，守护进程调度，CLI 参数解析
├── config.yaml             # 配置文件
├── crawler.py              # Playwright 抓取逻辑（持久上下文模式）
├── database.py             # MySQL 连接与 CRUD 操作
├── dedup.py                # 推文去重逻辑
├── discord_notifier.py     # Discord 推送（ANSI 格式，按人独立推送）
├── models.py               # Tweet 数据模型
├── logger.py               # 日志（按日轮转，保留30天）
├── login_manager.py        # （未使用，保留旧代码）
├── requirements.txt        # Python 依赖
├── schema.sql              # 建表语句
├── README.md               # 使用说明
├── playwright_profile/     # Playwright 专用浏览器配置目录（自动创建）
├── cookies/                # Cookie 文件存储目录（备用）
└── logs/                   # 日志文件目录
```

## 3. 模块职责

| 模块 | 职责 |
|------|------|
| `main.py` | 读取配置、初始化各模块、守护进程循环调度、启动时补推未推送推文 |
| `crawler.py` | 用 Playwright + 真实 Chrome 启动持久上下文，抓取博主页面试图可见推文 |
| `database.py` | MySQL 连接管理、建表、增删查、标记已推送、获取未推送推文 |
| `dedup.py` | 将新抓取推文与数据库比对（按 tweet_id），过滤出新增推文 |
| `discord_notifier.py` | 按博主分组，每条消息独立推送到 Discord，ANSI 蓝色时间戳 |
| `models.py` | Tweet 数据类定义，序列化/反序列化 |
| `logger.py` | 按日轮转日志，保留 30 天，控制台+文件双输出 |

## 4. 数据流

```
main.py 启动
  ↓
push_unpushed_tweets() — 检查数据库中有无 pushed=0 的推文，有则补推
  ↓
进入循环：
  run_once() 逐个博主：
    crawler.fetch_user_tweets(username)
      → playwright_profile/ 中的已登录会话
      → 打开 x.com/{username}
      → 等待推文加载，提取 tweet_id/content/media_info/posted_at
      → sanitize_content() 替换媒体标签、移除 URL
      → 返回 List[Tweet]
    ↓
    dedup.filter_new(tweets) — 按 tweet_id 对比 DB
      ↓ 新增推文
    database.insert_tweet() — 存入 MySQL
  ↓
  notifier.send(all_new_tweets)
    → 按 username 分组
    → 每组调用 build_user_summary() 生成 ANSI 格式消息
    → 每条消息独立发送到 Discord Webhook
  ↓
  sleep(interval_minutes * 60 - elapsed)
```

## 5. 数据库设计

### 数据库名：`fire40x2discord`

### 唯一表：`tweets`

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | INT AUTO_INCREMENT PK | 自增主键 |
| `tweet_id` | VARCHAR(50) UNIQUE | X 推文唯一 ID，去重依据 |
| `username` | VARCHAR(50) NOT NULL | 博主用户名 |
| `content` | TEXT | 推文内容（已替换媒体为占位符、移除URL） |
| `media_info` | JSON | 媒体类型标记 (`["img", "video"]`) |
| `posted_at` | DATETIME | 推文发布时间 |
| `tweet_url` | VARCHAR(255) | 推文原始链接 |
| `fetched_at` | DATETIME DEFAULT CURRENT_TIMESTAMP | 抓取时间 |
| `pushed` | TINYINT(1) DEFAULT 0 | 是否已推送到 Discord |

## 6. 配置文件 (`config.yaml`)

```yaml
interval_minutes: 60

discord:
  webhook_url: "https://discord.com/api/webhooks/..."

database:
  host: "127.0.0.1"
  port: 3306
  user: "root"
  password: "your_password"
  database: "fire40x2discord"

playwright:
  headless: false
  timeout_ms: 30000
  persistent_dir: "playwright_profile"

followed_users:
  - SRxTrades
```

## 7. Discord 推送格式

### 有新推文时（每博主独立推送一条）

````ansi
📡 fire40x2discord 抓取报告 — 2026-05-30 20:41
━━━━━━━━━━━━━━━━━━━━
🟦 @SRxTrades（3 条新推文）
━━━━━━━━━━━━━━━━━━━━

① Every Superhero needs a Sidekick [img]
🕐 2026-05-29 14:30  ← ANSI 蓝色

② Sweet mother of bull flags
🕐 2026-05-30 02:00  ← ANSI 蓝色
````

- 推文间的 URL 被直接移除，不显示 `[link]`
- 图片/视频标记为 `[img]` `[video]`，拼接到内容末尾
- 时间戳使用 ANSI 蓝色代码，需要 Discord 的 ansi 代码块支持
- 每条消息独立推送，不被其他博主的内容挤占 2000 字符限制

### 无新推文时

不推送任何 Discord 消息，仅记录到日志。

## 8. 登录方案

当前使用 **Playwright 持久上下文** + **真实 Chrome（channel="chrome"）**：

- 首次运行 `python main.py --login`，打开浏览器手动登录 X
- 登录状态自动保存到 `playwright_profile/` 目录
- 后续运行直接读取该目录的已登录会话，无需重复登录
- 备选方案：`python main.py --import-cookies x_cookies.json` 从 Chrome 扩展导出的 Cookie 文件导入

反检测措施：
- `channel="chrome"` 使用真实 Chrome 浏览器（而非 Playwright 内置 Chromium）
- `--disable-blink-features=AutomationControlled` 隐藏自动化标志
- `add_init_script()` 覆盖 `navigator.webdriver`

## 9. 命令行接口

| 命令 | 说明 |
|------|------|
| `python main.py` | 启动守护进程 |
| `python main.py --login` | 登录 X（浏览器手动登录，会话存到持久目录） |
| `python main.py --check` | 立即执行一次抓取+推送 |
| `python main.py --import-cookies FILE` | 从 JSON 文件导入 Cookie |
| `python main.py --config path` | 指定配置文件路径 |

## 10. 抓取策略

- 每次打开博主主页，仅抓取首次加载可见的推文（约 15-20 条），不滚动页面
- 每次请求随机延迟 3-7 秒，博主之间间隔 3 秒，模拟自然用户行为
- 从 DOM 元素提取推文 ID、文本、媒体类型、发布时间
- 媒体标签（`<img>` `<video>`）替换为 `[img]` `[video]`，URL 直接移除

## 11. 日志

- 存储路径：`logs/fire40x2discord.log`
- 按日期自动轮转，保留 30 天
- 控制台 + 文件双输出

## 12. 错误处理

| 场景 | 处理方式 |
|------|----------|
| 单个博主抓取失败 | 跳过该博主，继续其他，日志记录原因 |
| 全部博主抓取失败 | 日志记录 |
| Discord 推送失败 | 日志记录，不影响下一轮（推文已存，标记为未推送，后续自动补推） |
| MySQL 断开 | 抛出异常退出进程（重启后自动恢复） |
| 程序意外退出 | 重启时自动补推未推送的推文 |

## 13. 测试（35 个测试）

| 测试文件 | 测试数 | 说明 |
|----------|--------|------|
| `test_crawler.py` | 8 | `sanitize_content` 全覆盖（img/video/URL/多行URL/空字符串） |
| `test_dedup.py` | 5 | 全新建/部分重复/全重复/空输入/跨用户去重 |
| `test_discord_notifier.py` | 7 | 摘要构建/媒体标记/截断/序号/按人分组发送 |
| `test_logger.py` | 3 | 文件创建/单例/级别设置 |
| `test_login_manager.py` | 4 | Cookie 保存加载/文件不存在/有效性检查 |
| `test_models.py` | 8 | 创建/默认值/序列化/反序列化/边界值/往返测试 |
| `test_database.py` | 3 | 插入/重复/按用户名查询（需要 MySQL 运行） |

## 14. 依赖

```
playwright>=1.40.0
PyYAML>=6.0
mysql-connector-python>=8.0
requests>=2.28.0
```

## 15. 已知问题与待优化

- `login_manager.py` 文件已不再被任何模块引用，属于死代码
- `cookies/` 目录不再用于登录（已改用持久配置目录）
- 推文内容中的 `<img>` 标签可能出现在 `inner_text()` 返回值中，`sanitize_content` 处理之
- X 的 DOM 结构可能随时变化，`_extract_tweet` 依赖的 CSS 选择器可能需要维护
- `playwright_profile/` 和 `logs/` 已在 `.gitignore` 中排除

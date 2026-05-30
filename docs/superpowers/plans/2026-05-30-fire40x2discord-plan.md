# fire40x2discord 实施计划（基于当前代码状态）

> **状态：** 项目已完整实现，本文档基于实际代码反推生成，反映当前真实架构。

**目标：** Python 守护进程，通过 Playwright + 真实 Chrome 抓取 X 博主推文，MySQL 去重，按博主独立推送 Discord。

**架构：** 单体项目按职责拆分为 7 个 Python 模块。Playwright 持久上下文（`launch_persistent_context` + `channel="chrome"`）管理浏览器会话。推文提取基于 DOM 选择器。推送使用 Discord Webhook，ANSI 格式蓝色时间戳。

**技术栈：** Python 3.10+, Playwright, mysql-connector-python, PyYAML, requests

---

## 当前文件结构

```
fire40x2discord/
├── main.py                 # 入口（守护进程/登录/检查/导入Cookie 四种模式）
├── config.yaml             # 用户配置
├── crawler.py              # Playwright 爬虫
├── database.py             # MySQL CRUD
├── dedup.py                # 去重引擎
├── discord_notifier.py     # Discord 推送（ANSI 格式）
├── models.py               # Tweet 数据类
├── logger.py               # 日志（按日轮转）
├── login_manager.py        # ⚠️ 死代码，已不被任何模块引用
├── requirements.txt
├── schema.sql
├── README.md
├── playwright_profile/     # 浏览器配置目录（运行时自动创建）
├── cookies/
├── logs/
└── tests/
    ├── test_crawler.py              # 8 测试（sanitize_content 全覆盖）
    ├── test_database.py             # 3 测试（需 MySQL 运行）
    ├── test_dedup.py                # 5 测试（去重逻辑全覆盖）
    ├── test_discord_notifier.py     # 7 测试（推送格式/分组）
    ├── test_logger.py               # 3 测试（日志创建/单例/级别）
    ├── test_login_manager.py        # 4 测试（Cookie 操作）
    └── test_models.py               # 8 测试（序列化/反序列化）
```

**共 35 个测试，32 个单元测试可离线运行，3 个集成测试需 MySQL。**

---

## 模块详解

### main.py — 入口与调度

四种模式：
- **`python main.py`** — 守护进程：启动 → 补推未推送推文 → 循环抓取
- **`python main.py --login`** — 登录：打开 Chrome，用户手动登录 X
- **`python main.py --check`** — 单次抓取测试
- **`python main.py --import-cookies FILE`** — 从 Chrome 扩展导出的 JSON 导入 Cookie

核心流程：
1. `push_unpushed_tweets(db, notifier)` — 查 `pushed=0` 的推文补推
2. `run_once()` — 依次抓取每个博主 → 去重 → 入库
3. `notifier.send(all_new_tweets)` — 按博主分组，独立推送
4. `sleep(interval * 60 - elapsed)` — 精确计时

### crawler.py — 爬虫

- `sanitize_content(text)` — 替换 `<img>` → `[img]`，`<video>` → `[video]`，移除 URL
- `Crawler.__init__(persistent_dir, headless, timeout_ms)` — 接收持久配置目录路径
- `Crawler.start()` — 启动 Playwright，`launch_persistent_context` + 反检测配置
- `Crawler.fetch_user_tweets(username)` — 抓取博主推文（DOM 提取）
- `Crawler._extract_tweet(element, username)` — 从 article 元素提取结构化数据
- `Crawler.run_login_flow()` — 打开 X 登录页，用户手动登录
- `Crawler.import_cookies(file)` — 从 JSON 文件导入 Cookie

反检测措施：
```python
channel="chrome",
args=['--disable-blink-features=AutomationControlled']
add_init_script("Object.defineProperty(navigator, 'webdriver', ...)")
```

### database.py — 数据库

方法：
- `create_table()` — 建表（幂等）
- `execute(query, params)` — 通用查询（参数化防注入）
- `tweet_exists(tweet_id)` / `get_tweet_ids_by_username(username)` — 查询
- `insert_tweet(tweet)` — 插入（重复跳过）
- `get_unpushed_tweets()` — 查 `pushed=0` 的推文（启动补推用）
- `mark_tweets_pushed(tweet_ids)` — 批量标记已推送
- `close()` — 关闭连接

### discord_notifier.py — Discord 推送

- `build_user_summary(username, tweets)` — 单博主摘要（ANSI 格式，外层包 ````ansi```` 代码块）
- `_send_message(message)` — 发送单条消息（超 1950 字符自动截断，确保代码块闭合）
- `send(tweets)` — 按用户名分组，逐个独立推送
- `send_auth_failure()` — 登录失效告警

推送格式：
```
📡 fire40x2discord 抓取报告 — 2026-05-30 20:41
━━━━━━━━━━━━━━━━━━━━
🟦 @SRxTrades（3 条新推文）
━━━━━━━━━━━━━━━━━━━━

① 推文内容 [img] [video]
🕐 2026-05-29 14:30  ← ANSI 蓝色
```

### models.py / dedup.py / logger.py

- `models.Tweet` — 8 字段 dataclass，`to_dict()` / `from_dict()` 序列化
- `dedup.DedupEngine` — `filter_new(tweets)` 对比 DB 返回新增推文
- `logger.setup_logger()` — `TimedRotatingFileHandler` 午夜轮转，保留 30 天

---

## 待清理任务

以下任务可优化代码质量：

### 任务 A：移除死代码

**说明：** `login_manager.py`（4 个方法、1 个类、34 行）已不被任何模块引用。原用于 Cookie 文件的保存/加载，当前架构已改用 `launch_persistent_context` + `playwright_profile/`，该文件可安全删除。

**涉及文件：**
- 删除：`login_manager.py`
- 删除：`tests/test_login_manager.py`（4 个测试随文件一起删除）
- 修改：更新总测试计数

### 任务 B：移除 `cookies/` 目录

**说明：** `cookies/` 目录用于旧的 Cookie 文件方案，当前不使用。`.gitkeep` 可以移除，目录删除。

**涉及文件：**
- 删除：`cookies/.gitkeep`
- 删除：`cookies/` 目录

### 任务 C：config.yaml 清理

**说明：** 配置文件中 `cookie_file` 已不在代码中读取，可以移除。重复行清理。

**涉及文件：**
- 修改：`config.yaml`

### 任务 D：更新 README

**说明：** README 提到的 "Cookie 过期" 等内容已不适用当前架构。应更新为持久上下文模式说明。

**涉及文件：**
- 修改：`README.md` — 更新登录/错误处理部分

---

## 技术债记录

1. **DOM 选择器脆弱性**：`_extract_tweet` 依赖 X 的 `article[data-testid="tweet"]`、`div[data-testid="tweetText"]` 等 CSS 选择器，X 前端改版可能导致抓取失效
2. **无连接池**：`Database` 每次查询创建新连接，无连接池管理
3. **SIGTERM 处理**：只有 `KeyboardInterrupt` 触发优雅关闭，`SIGTERM` 会跳过 `finally` 块
4. **多行 URL 处理**：`sanitize_content` 处理被换行打断的 URL 依赖特定正则，可能漏掉边界情况
5. **`database.py:test_database.py`**：测试硬编码了 `your_password`，需要手动替换为实际密码才能运行

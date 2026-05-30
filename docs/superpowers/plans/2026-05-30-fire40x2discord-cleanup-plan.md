# fire40x2discord 清理与优化实施计划

> **给执行代理的说明：** 使用 `superpowers:subagent-driven-development`（推荐）按任务逐步执行。

**目标：** 清理死代码、移除无用目录、对齐配置文件与实际实现、更新文档、增强健壮性。

**架构：** 7 个 Python 模块（不变），每个任务修改 1-2 个文件，互不依赖，可任意顺序执行。

**技术栈：** Python 3.10+

---

### 任务 1：移除死代码 `login_manager.py`

**文件：**
- 删除：`login_manager.py`
- 删除：`tests/test_login_manager.py`

- [ ] **步骤 1：确认无引用**

确认结果：`login_manager.py` 仅被 `tests/test_login_manager.py` 引用，无生产代码依赖。

- [ ] **步骤 2：删除文件**

```bash
cd D:\360Downloads\idea\road2fire
git rm login_manager.py tests/test_login_manager.py
```

- [ ] **步骤 3：运行测试确认不受影响**

```bash
pytest -v --ignore=tests/test_database.py
```

预期结果：31 passed（35 → 31，删掉了 4 个测试）

- [ ] **步骤 4：提交**

```bash
git commit -m "chore: 移除死代码 login_manager.py 及其测试"
```

---

### 任务 2：移除无用 `cookies/` 目录

**文件：**
- 删除：`cookies/.gitkeep`

- [ ] **步骤 1：删除目录**

```bash
cd D:\360Downloads\idea\road2fire
git rm cookies/.gitkeep
rmdir cookies 2>/dev/null || rm -rf cookies
```

- [ ] **步骤 2：提交**

```bash
git commit -m "chore: 移除不再使用的 cookies/ 目录"
```

---

### 任务 3：清理 `config.yaml`

**文件：**
- 修改：`config.yaml`

- [ ] **步骤 1：移除 `cookie_file` 配置项**

```yaml
# 抓取间隔（分钟），精确到分钟
interval_minutes: 60

# Discord Webhook 配置
discord:
  webhook_url: ""

# MySQL 数据库配置
database:
  host: "127.0.0.1"
  port: 3306
  user: "root"
  password: ""
  database: "fire40x2discord"

# Playwright 配置
playwright:
  headless: false
  timeout_ms: 30000
  persistent_dir: "playwright_profile"

# 要监控的博主列表（X 用户名）
followed_users:
  - SRxTrades
```

- [ ] **步骤 2：提交**

```bash
git add config.yaml
git commit -m "chore: 清理 config.yaml，移除废弃的 cookie_file 配置"
```

---

### 任务 4：更新 `README.md`

**文件：**
- 修改：`README.md`

- [ ] **步骤 1：更新登录方案说明**

旧 README 提到 "Cookie 过期" 等 Cookie 文件管理内容，应替换为持久上下文模式说明。

写入 `README.md`：

```markdown
# fire40x2discord

X(Twitter) 推文监控工具 — 定时抓取指定博主推文，去重后推送至 Discord。

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
playwright install chromium
```

### 2. 初始化数据库

```bash
mysql -u root -p < schema.sql
```

### 3. 修改配置

编辑 `config.yaml`，填写：

- `discord.webhook_url` — Discord Webhook 地址
- `database` — MySQL 连接信息
- `followed_users` — 要监控的 X 用户名列表（X 用户名，如 `elonmusk`）
- `interval_minutes` — 抓取间隔（分钟）

### 4. 登录 X

Playwright 使用独立浏览器配置目录（`playwright_profile/`）保存登录会话。

- **方式一（推荐）：手动登录**
```bash
python main.py --login
```
浏览器打开 → 登录 X → 终端按 Enter，会话自动保存。

- **方式二：导入 Cookie**
  - 在 Chrome 中安装 "Cookie-Editor" 扩展
  - 打开 https://x.com → 导出 Cookies → 保存为 `x_cookies.json`
```bash
python main.py --import-cookies x_cookies.json
```

### 5. 启动

```bash
# 守护进程模式（后台持续运行）
python main.py

# 单次检查测试
python main.py --check

# 仅补推未推送的推文（不抓取）
python main.py --resend
```

## 命令行参数

| 参数 | 说明 |
|------|------|
| `python main.py` | 启动守护进程 |
| `python main.py --login` | 登录 / 重新登录 X |
| `python main.py --check` | 一次抓取+推送 |
| `python main.py --resend` | 仅补推数据库中未推送的推文 |
| `python main.py --import-cookies FILE` | 从 JSON 文件导入 Cookie |
| `python main.py --config PATH` | 指定配置文件路径 |

## 配置说明

详见 `config.yaml` 中的注释。

## 日志

日志文件 `logs/fire40x2discord.log`，按日轮转，保留 30 天历史。

## 错误处理

- **单个博主抓取失败** — 跳过该博主，继续其他，日志记录
- **Discord 推送失败** — 仅记日志，不影响下一轮；未推送标记保留，重启或 `--resend` 自动补推
- **程序意外退出** — 重启时自动补推未推送推文
- **MySQL 不可用** — 程序退出，由外部守护工具（systemd/任务计划）重启

## 工作原理

1. Playwright 打开 X 博主主页（使用 `playwright_profile/` 中的已登录会话）
2. 抓取首次加载可见的推文，提取 tweet_id / 内容 / 媒体 / 时间
3. 与 MySQL 历史记录比对去重
4. 新推文存入数据库
5. 按博主分组，每个博主一条独立消息推到 Discord
```

- [ ] **步骤 2：提交**

```bash
git add README.md
git commit -m "docs: 更新 README 反映当前架构（持久上下文模式、--resend 等）"
```

---

### 任务 5：数据库集成测试添加 MySQL 检查

**文件：**
- 修改：`tests/test_database.py`

- [ ] **步骤 1：添加 `pytest.mark.skipif` marks**

目的是当 MySQL 不可用时自动跳过测试，而不是崩溃。

```python
import pytest
from datetime import datetime
from database import Database
from models import Tweet


def _mysql_available():
    """Check if MySQL is running with the expected database."""
    try:
        d = Database(
            host="127.0.0.1",
            port=3306,
            user="root",
            password="test",
            database="fire40x2discord",
        )
        d._connect()
        d.close()
        return True
    except Exception:
        return False


MYSQL_SKIP = pytest.mark.skipif(
    not _mysql_available(),
    reason="MySQL is not available",
)


@pytest.fixture
def db():
    """Integration test: requires a running MySQL with fire40x2discord DB."""
    d = Database(
        host="127.0.0.1",
        port=3306,
        user="root",
        password="test",
        database="fire40x2discord",
    )
    d.create_table()
    yield d
    d.execute("DELETE FROM tweets")
    d.close()


@MYSQL_SKIP
def test_insert_and_check_exists(db):
    t = Tweet(
        tweet_id="test_001",
        username="testuser",
        content="test content",
        posted_at=datetime(2026, 5, 30, 12, 0, 0),
        tweet_url="https://x.com/testuser/status/test_001",
    )
    db.insert_tweet(t)
    assert db.tweet_exists("test_001") is True
    assert db.tweet_exists("nonexistent_id") is False


@MYSQL_SKIP
def test_duplicate_insertion_graceful(db):
    t1 = Tweet(tweet_id="dup_001", username="u1", content="first",
               posted_at=datetime(2026, 5, 30, 12, 0, 0))
    t2 = Tweet(tweet_id="dup_001", username="u1", content="second",
               posted_at=datetime(2026, 5, 30, 12, 0, 0))
    db.insert_tweet(t1)
    db.insert_tweet(t2)
    count = db.execute("SELECT COUNT(*) as cnt FROM tweets WHERE tweet_id='dup_001'")
    assert count[0]["cnt"] == 1


@MYSQL_SKIP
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
```

- [ ] **步骤 2：运行测试**

```bash
pytest tests/test_database.py -v
```

预期结果：
- MySQL 可用 → 3 passed
- MySQL 不可用 → 3 skipped（不再崩溃）

- [ ] **步骤 3：提交**

```bash
git add tests/test_database.py
git commit -m "test: 数据库测试添加 MySQL 可用性检查，不可用时自动跳过"
```

---

### 任务 6：最终验证

- [ ] **步骤 1：运行全部测试**

```bash
pytest -v
```

预期结果：全部通过或跳过（无崩溃）

- [ ] **步骤 2：确认 `python main.py --help` 正常**

```bash
python main.py --help
```

预期结果：显示 6 个选项

- [ ] **步骤 3：确认无任何文件引用 `login_manager`**

```bash
grep -rn "login_manager" *.py tests/*.py 2>&1
```

预期结果：无匹配

- [ ] **步骤 4：提交**

```bash
git add -A
git commit -m "chore: 最终清理验证"
```

---

## 任务依赖

```
任务 1 (清除 login_manager) ─┐
任务 2 (清除 cookies/)     ─┤
任务 3 (清理 config.yaml)  ─┼─→ 任务 6 (最终验证)
任务 4 (更新 README)       ─┤
任务 5 (DB 测试 skipif)    ─┘
```

5 个独立任务，互不阻塞，可任意顺序执行。

## 自检清单

### 1. Spec 覆盖检查
- ✅ 任务 1 对应 spec 15 节"已知问题"中的死代码
- ✅ 任务 2 对应 spec 15 节中的无用目录
- ✅ 任务 3 对应 spec 6 节中 `cookie_file` 已不再使用
- ✅ 任务 4 对应 spec 8 节持久上下文模式，需更新用户文档
- ✅ 任务 5 对应 spec 13 节中数据库测试依赖 MySQL

### 2. 无占位符
- ✅ 所有代码块完整
- ✅ 所有命令包含预期输出
- ✅ 所有文件路径精确

### 3. 类型一致性
- ✅ 无新类型定义，均为已有接口的清理

# fire40x2discord 🔥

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

编辑 `config.yaml`，填写以下内容：

- `discord.webhook_url` — Discord Webhook 地址
- `database` — MySQL 连接信息
- `followed_users` — 要监控的 X 用户名列表
- `interval_minutes` — 抓取间隔（分钟）

### 4. 首次登录

```bash
python main.py --login
```

此时会自动打开浏览器，请在浏览器中登录 X，登录后回到终端按 Enter 键，Cookie 将自动保存。

### 5. 启动

```bash
# 守护进程模式（后台持续运行）
python main.py

# 或单次检查模式（测试用）
python main.py --check
```

## 命令行参数

| 参数 | 说明 |
|------|------|
| `python main.py` | 启动守护进程 |
| `python main.py --login` | 登录 / 重新登录 X |
| `python main.py --check` | 立即执行一次抓取+推送 |
| `python main.py --config path` | 指定配置文件路径 |

## 配置说明

详见 `config.yaml` 中的注释。

## 日志

日志文件位于 `logs/fire40x2discord.log`，按日轮转，保留 30 天历史。

## 错误处理

- **Cookie 过期**：程序会在终端和 Discord 同时发出告警，每 5 分钟自动重试
- **单个博主抓取失败**：跳过该博主，继续处理其他博主
- **Discord 推送失败**：仅记录日志，不影响下一轮抓取

## 工作原理

1. 用 Playwright 打开 X 博主主页，抓取首次加载可见的推文
2. 与 MySQL 中的历史记录比对去重
3. 新推文存入数据库
4. 有新推文时，汇总发送到 Discord Webhook
5. 按配置间隔循环

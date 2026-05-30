#!/usr/bin/env python3
"""
fire40x2discord — X(Twitter) 推文监控与 Discord 推送工具

用法:
    python main.py          启动守护进程
    python main.py --login  登录 X（浏览器中手动登录）
    python main.py --check  立即执行一次抓取+推送（测试用）
"""

import asyncio
import time
import argparse
from typing import List

import yaml

from logger import setup_logger, get_logger
from database import Database
from crawler import Crawler
from dedup import DedupEngine
from discord_notifier import DiscordNotifier
from models import Tweet


def load_config(path: str = "config.yaml") -> dict:
    """加载 YAML 配置文件。"""
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


async def run_once(crawler: Crawler, dedup: DedupEngine,
                   db: Database, notifier: DiscordNotifier,
                   usernames: List[str]) -> dict:
    """执行一轮完整操作：逐个博主抓取 → 去重 → 入库 → 推送。"""
    results = {"total_new": 0, "user_results": {}, "failed": []}
    all_new_tweets: List[Tweet] = []

    for username in usernames:
        try:
            tweets = await crawler.fetch_user_tweets(username)
            logger = get_logger()
            logger.info(f"@{username}: 抓取到 {len(tweets)} 条推文")

            new_tweets = dedup.filter_new(tweets)
            logger.info(f"@{username}: 去重后 {len(new_tweets)} 条新推文")

            for t in new_tweets:
                db.insert_tweet(t)

            results["user_results"][username] = {
                "fetched": len(tweets),
                "new": len(new_tweets),
            }
            all_new_tweets.extend(new_tweets)
            results["total_new"] += len(new_tweets)

            # 博主之间间隔 3 秒，降低被检测风险
            if len(usernames) > 1:
                await asyncio.sleep(3)

        except Exception as e:
            logger = get_logger()
            logger.error(f"处理 @{username} 失败: {e}")
            results["failed"].append(username)
            results["user_results"][username] = {
                "fetched": 0,
                "new": 0,
                "error": str(e),
            }

    # 有新推文才推送，否则只记日志
    if all_new_tweets:
        success = notifier.send(all_new_tweets)
        results["push_success"] = success
    else:
        results["push_success"] = None  # 无需推送

    return results


async def push_unpushed_tweets(db: Database, notifier: DiscordNotifier):
    """启动时检查数据库中的未推送推文，补推后标记为已推送。"""
    logger = get_logger()
    unpushed = db.get_unpushed_tweets()
    if not unpushed:
        logger.info("数据库中无未推送的推文")
        return

    logger.info(f"发现 {len(unpushed)} 条未推送的推文，开始补推...")
    success = notifier.send(unpushed)
    if success:
        tweet_ids = [t.tweet_id for t in unpushed]
        db.mark_tweets_pushed(tweet_ids)
        logger.info(f"补推完成: {len(tweet_ids)} 条推文已推送并标记")
    else:
        logger.warning("补推过程中部分推送失败，将在下一轮重试")


def _create_crawler(config: dict, headless: bool = None) -> Crawler:
    """从配置创建 Crawler 实例。"""
    pw_config = config.get("playwright", {})
    return Crawler(
        persistent_dir=pw_config.get("persistent_dir", "playwright_profile"),
        headless=pw_config.get("headless", True) if headless is None else headless,
        timeout_ms=pw_config.get("timeout_ms", 30000),
    )


async def daemon_loop(config: dict):
    """守护进程主循环。"""
    logger = get_logger()
    db_config = config["database"]
    db = Database(**db_config)
    db.create_table()

    crawler = _create_crawler(config)
    notifier = DiscordNotifier(webhook_url=config["discord"]["webhook_url"])
    dedup = DedupEngine(db)
    usernames = config.get("followed_users", [])
    interval_minutes = config.get("interval_minutes", 60)

    logger.info(f"启动守护进程: {len(usernames)} 个博主，"
                f"间隔 {interval_minutes} 分钟")

    await crawler.start()

    # 启动时先检查并补推未推送的推文
    await push_unpushed_tweets(db, notifier)

    try:
        while True:
            start_time = time.time()
            logger.info("=== 开始新一轮抓取 ===")
            results = await run_once(crawler, dedup, db, notifier, usernames)
            elapsed = time.time() - start_time

            logger.info(f"本轮完成: {results['total_new']} 条新推文，"
                        f"耗时 {elapsed:.1f}s，推送={results['push_success']}")
            if results["failed"]:
                logger.warning(f"抓取失败的博主: {', '.join(results['failed'])}")

            # 计算剩余等待时间
            sleep_sec = max(0, interval_minutes * 60 - elapsed)
            logger.info(f"等待 {sleep_sec:.0f}s 后开始下一轮")
            await asyncio.sleep(sleep_sec)

    except KeyboardInterrupt:
        logger.info("收到中断信号，正在退出...")
    finally:
        await crawler.stop()
        db.close()
        logger.info("守护进程已停止")


async def run_check(config: dict):
    """执行单次检查（--check 模式）。"""
    logger = get_logger()
    db_config = config["database"]
    db = Database(**db_config)
    db.create_table()

    crawler = _create_crawler(config)
    notifier = DiscordNotifier(webhook_url=config["discord"]["webhook_url"])
    dedup = DedupEngine(db)
    usernames = config.get("followed_users", [])

    logger.info("执行单次检查模式")
    await crawler.start()
    try:
        results = await run_once(crawler, dedup, db, notifier, usernames)
        logger.info(f"检查完成: {results['total_new']} 条新推文")
        for user, r in results["user_results"].items():
            if "error" in r:
                logger.info(f"  @{user}: ❌ {r['error']}")
            else:
                logger.info(f"  @{user}: 抓取 {r['fetched']} 条，"
                            f"新增 {r['new']} 条")
    finally:
        await crawler.stop()
        db.close()


async def login_mode(config: dict):
    """登录模式：打开浏览器让用户手动登录 X，登录状态自动保存。"""
    crawler = _create_crawler(config, headless=False)
    await crawler.start()
    try:
        success = await crawler.run_login_flow()
        if success:
            get_logger().info("登录成功")
        else:
            get_logger().error("登录失败")
    finally:
        await crawler.stop()


async def import_cookies_mode(config: dict, cookie_file: str):
    """导入 Cookie 模式：从 JSON 文件导入 Cookie 到持久配置目录。"""
    crawler = _create_crawler(config, headless=False)
    await crawler.start()
    try:
        success = await crawler.import_cookies(cookie_file)
        if success:
            get_logger().info("Cookie 导入成功")
        else:
            get_logger().error("Cookie 导入失败")
    finally:
        await crawler.stop()


async def resend_mode(config: dict):
    """补推模式：检查数据库中未推送的推文，重新推送。不执行抓取。"""
    logger = get_logger()
    db_config = config["database"]
    db = Database(**db_config)
    db.create_table()

    notifier = DiscordNotifier(webhook_url=config["discord"]["webhook_url"])

    logger.info("执行补推模式")
    await push_unpushed_tweets(db, notifier)
    db.close()


def main():
    parser = argparse.ArgumentParser(description="fire40x2discord — X 推文监控工具")
    parser.add_argument("--login", action="store_true",
                        help="登录 X 并保存会话")
    parser.add_argument("--check", action="store_true",
                        help="执行单次抓取+推送测试")
    parser.add_argument("--config", default="config.yaml",
                        help="配置文件路径（默认: config.yaml）")
    parser.add_argument("--import-cookies", metavar="FILE",
                        help="从 JSON 文件导入 Cookie（从 Chrome 扩展导出）")
    parser.add_argument("--resend", action="store_true",
                        help="仅重新推送数据库中未推送的推文，不执行抓取")
    args = parser.parse_args()

    setup_logger()
    config = load_config(args.config)

    if args.login:
        asyncio.run(login_mode(config))
        return

    if args.check:
        asyncio.run(run_check(config))
        return

    if args.import_cookies:
        asyncio.run(import_cookies_mode(config, args.import_cookies))
        return

    if args.resend:
        asyncio.run(resend_mode(config))
        return

    # 默认：守护进程模式
    asyncio.run(daemon_loop(config))


if __name__ == "__main__":
    main()

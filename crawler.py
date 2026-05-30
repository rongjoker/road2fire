import re
import random
import asyncio
from typing import List, Optional
from datetime import datetime
from playwright.async_api import async_playwright, BrowserContext, Page
from models import Tweet
from logger import get_logger

logger = get_logger(__name__)

# User-Agent 轮换池，降低被检测风险
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
]


def sanitize_content(text: str) -> str:
    """将推文中的媒体标签和链接替换为占位符，避免 Discord 渲染。"""
    text = re.sub(r'<img[^>]*>', '[img]', text)
    text = re.sub(r'<video[^>]*>', '[video]', text)
    # 处理被换行打断的 URL："http://\ntrendspider.com" → "http://trendspider.com"
    text = re.sub(r'(https?://)\s*\n\s*', r'\1', text)
    text = re.sub(r'(https?://\S+)', r'[link]', text)
    return text.strip()


class Crawler:
    """Playwright 爬虫，负责抓取 X 博主推文。

    使用 launch_persistent_context 创建独立的浏览器配置目录，
    登录状态保存在该目录中，可跨会话复用。
    """

    def __init__(self, persistent_dir: str, headless: bool = True,
                 timeout_ms: int = 30000):
        self.persistent_dir = persistent_dir
        self.headless = headless
        self.timeout_ms = timeout_ms
        self.playwright = None
        self.context: Optional[BrowserContext] = None

    async def start(self):
        """启动浏览器（持久上下文模式）。"""
        p = await async_playwright().start()
        self.playwright = p
        self.context = await p.chromium.launch_persistent_context(
            user_data_dir=self.persistent_dir,
            headless=self.headless,
            channel="chrome",
            args=[
                '--disable-blink-features=AutomationControlled',
            ],
            viewport={"width": 1280, "height": 720},
            no_viewport=False,
        )
        # 隐藏自动化特征，防止被 X 检测
        await self.context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined
            });
        """)
        logger.info(f"浏览器已启动（持久配置目录: {self.persistent_dir}）")

    async def stop(self):
        """关闭浏览器。"""
        if self.context:
            await self.context.close()
        if self.playwright:
            await self.playwright.stop()
        logger.info("浏览器已关闭")

    async def _get_context(self) -> BrowserContext:
        """获取持久浏览器上下文。"""
        return self.context

    async def fetch_user_tweets(self, username: str) -> List[Tweet]:
        """抓取指定博主首页可见的推文列表。"""
        context = await self._get_context()
        page = await context.new_page()
        tweets = []
        try:
            url = f"https://x.com/{username}"
            logger.info(f"正在抓取 {url}")
            await page.goto(url, wait_until="domcontentloaded",
                            timeout=self.timeout_ms)
            # 随机等待 3-7 秒，模拟人类行为
            await asyncio.sleep(random.uniform(3, 7))

            # 等待推文文章元素出现
            try:
                await page.wait_for_selector('article[data-testid="tweet"]',
                                              timeout=15000)
            except Exception:
                logger.warning(f"未找到 @{username} 的推文元素，可能需要登录")
                return []

            tweet_elements = await page.query_selector_all(
                'article[data-testid="tweet"]'
            )
            logger.info(f"找到 @{username} 的 {len(tweet_elements)} 条推文元素")

            for element in tweet_elements:
                try:
                    tweet = await self._extract_tweet(element, username)
                    if tweet and tweet.tweet_id:
                        tweets.append(tweet)
                except Exception as e:
                    logger.debug(f"提取推文失败: {e}")
                    continue

        except Exception as e:
            logger.error(f"抓取 @{username} 失败: {e}")
        finally:
            if not page.is_closed():
                await page.close()

        return tweets

    async def _extract_tweet(self, element, username: str) -> Optional[Tweet]:
        """从推文 DOM 元素中提取结构化数据。"""
        # 从推文链接中提取 ID
        link = await element.query_selector('a[href*="/status/"]')
        if not link:
            return None
        href = await link.get_attribute("href")
        if not href or "/status/" not in href:
            return None
        tweet_id = href.split("/status/")[-1].split("?")[0]
        if not tweet_id:
            return None

        # 提取文本内容
        text_element = await element.query_selector(
            'div[data-testid="tweetText"]'
        )
        content = ""
        if text_element:
            content = await text_element.inner_text()

        # 提取媒体信息
        media_info = []
        img_elements = await element.query_selector_all('img[alt="Image"]')
        if img_elements:
            media_info.append("img")
        video_elements = await element.query_selector_all('video')
        if video_elements:
            media_info.append("video")

        # 获取推文链接
        tweet_url = f"https://x.com/{username}/status/{tweet_id}"

        # 获取发布时间
        time_element = await element.query_selector('time')
        posted_at = None
        if time_element:
            dt = await time_element.get_attribute("datetime")
            if dt:
                try:
                    posted_at = datetime.fromisoformat(dt.replace("Z", "+00:00"))
                except ValueError:
                    posted_at = None

        # 替换内容中的媒体为占位符
        content = sanitize_content(content)

        return Tweet(
            tweet_id=tweet_id,
            username=username,
            content=content,
            media_info=media_info,
            posted_at=posted_at,
            tweet_url=tweet_url,
        )

    async def run_login_flow(self) -> bool:
        """打开 X 登录页面让用户手动登录，登录状态自动保存到持久配置目录。"""
        context = await self._get_context()
        page = await context.new_page()
        try:
            await page.goto("https://x.com/login", wait_until="domcontentloaded",
                            timeout=self.timeout_ms)
            logger.info("登录页面已打开，请在浏览器中登录 X。")
            print("\n⚠️  请在浏览器中登录 X，登录后按 Enter 键继续。\n")
            input()
            # 验证是否登录成功
            await page.goto("https://x.com/home", wait_until="domcontentloaded",
                            timeout=self.timeout_ms)
            await asyncio.sleep(2)
            login_button = await page.query_selector('a[href="/login"]')
            if login_button:
                logger.warning("似乎未登录成功")
                print("⚠️  看起来还没有登录成功，请重试。")
                return False
            logger.info("X 登录成功，会话已保存到持久配置目录")
            return True
        finally:
            if not page.is_closed():
                await page.close()

    async def import_cookies(self, cookie_file: str) -> bool:
        """从 JSON 文件导入 Cookie 到持久配置目录。

        Cookie 文件格式为 Playwright 的 cookies 格式（列表 of dict）。
        可从 Chrome 浏览器扩展（如 Cookie-Editor）导出。
        导入后 Cookie 会保存到持久配置目录，后续运行自动复用。
        """
        import json
        import os

        if not os.path.exists(cookie_file):
            logger.error(f"Cookie 文件不存在: {cookie_file}")
            return False

        context = await self._get_context()
        with open(cookie_file, "r", encoding="utf-8") as f:
            cookies = json.load(f)

        if not isinstance(cookies, list):
            logger.error("Cookie 文件格式错误：应为 JSON 数组")
            return False

        await context.add_cookies(cookies)
        logger.info(f"已导入 {len(cookies)} 条 Cookie")

        # 验证是否生效
        page = await context.new_page()
        try:
            await page.goto("https://x.com/home", wait_until="domcontentloaded",
                            timeout=self.timeout_ms)
            await asyncio.sleep(3)
            # 检查是否有登录按钮
            login_button = await page.query_selector('a[href="/login"]')
            if login_button:
                logger.warning("Cookie 导入后仍显示未登录状态，可能 Cookie 已过期")
                return False
            logger.info("Cookie 导入成功，X 已处于登录状态")
            return True
        finally:
            if not page.is_closed():
                await page.close()

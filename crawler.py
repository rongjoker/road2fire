import re
import random
import asyncio
from typing import List, Optional
from datetime import datetime
from playwright.async_api import async_playwright, Browser, BrowserContext, Page
from models import Tweet
from login_manager import LoginManager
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
    text = re.sub(r'https?://\S+', '[link]', text)
    return text.strip()


class Crawler:
    """Playwright 爬虫，负责抓取 X 博主推文。

    支持两种模式：
    1. 普通模式 — 浏览器 + Cookie 管理（需要手动登录）
    2. 持久上下文模式 — 复用 Chrome 用户数据目录，直接使用已登录状态
    """

    def __init__(self, login_manager: LoginManager, headless: bool = True,
                 timeout_ms: int = 30000, user_data_dir: str = None):
        self.login_manager = login_manager
        self.headless = headless
        self.timeout_ms = timeout_ms
        self.user_data_dir = user_data_dir
        self.playwright = None
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None

    async def start(self):
        """启动浏览器实例。"""
        p = await async_playwright().start()
        self.playwright = p
        if self.user_data_dir:
            # 持久上下文模式：启动真实 Chrome 并复用用户数据目录
            # channel="chrome" 让 Playwright 使用你安装的 Chrome，而非内置 Chromium
            # 注意：运行前需要关闭已打开的 Chrome，否则会因用户数据目录被锁定而失败
            try:
                self.context = await p.chromium.launch_persistent_context(
                    user_data_dir=self.user_data_dir,
                    headless=self.headless,
                    channel="chrome",
                    viewport={"width": 1280, "height": 720},
                    no_viewport=False,
                )
                logger.info("浏览器已启动（持久上下文模式 — 真实 Chrome）")
            except Exception as e:
                if "lockfile" in str(e).lower() or "locked" in str(e).lower():
                    logger.error("Chrome 用户数据目录被锁定！请先关闭所有 Chrome 窗口再重试。")
                raise
        else:
            # 普通模式：启动独立浏览器实例
            self.browser = await p.chromium.launch(headless=self.headless)
            logger.info("浏览器已启动（普通模式）")

    async def stop(self):
        """关闭浏览器实例。"""
        if self.context:
            await self.context.close()
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()
        logger.info("浏览器已关闭")

    async def _create_context(self):
        """创建浏览器上下文。

        持久上下文模式：返回共享的 persistent context。
        普通模式：创建新上下文并加载 Cookie。
        """
        if self.context:
            return self.context
        context = await self.browser.new_context(
            user_agent=random.choice(USER_AGENTS),
            viewport={"width": 1280, "height": 720},
        )
        cookies = self.login_manager.load_cookies()
        if cookies:
            await context.add_cookies(cookies)
        return context

    async def _close_context(self, context: BrowserContext):
        """关闭浏览器上下文。

        持久上下文模式：不关闭共享上下文（只关闭其中的页面）。
        普通模式：关闭临时上下文。
        """
        if self.context:
            # 持久上下文模式：关闭该上下文中的所有页面
            pages = context.pages
            for page in pages:
                if not page.is_closed():
                    await page.close()
        else:
            await context.close()

    async def fetch_user_tweets(self, username: str) -> List[Tweet]:
        """抓取指定博主首页可见的推文列表。"""
        context = await self._create_context()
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
                return await self._check_login_status(page, username)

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
            return await self._check_login_status(page, username, error=e)
        finally:
            if not page.is_closed():
                await page.close()
            await self._close_context(context)

        return tweets

    async def _check_login_status(self, page: Page, username: str,
                                   error: Exception = None) -> List[Tweet]:
        """检查失败是否由登录要求导致。"""
        try:
            login_button = await page.query_selector('a[href="/login"]')
            if login_button:
                logger.warning(f"需要登录才能查看 @{username} 的推文")
        except Exception:
            pass
        return []

    async def _extract_tweet(self, element, username: str) -> Optional[Tweet]:
        """从推文 DOM 元素中提取结构化数据。"""
        # 从推文链接中提取 ID（data-tweet-id 在现代 X HTML 中可能不存在）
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
        """打开浏览器让用户手动登录 X，登录后保存 Cookie。

        持久上下文模式：无需登录，直接验证是否已登录。
        """
        if self.user_data_dir:
            logger.info("使用 Chrome 用户数据目录，无需手动登录")
            # 快速验证是否能访问 X
            context = await self._create_context()
            page = await context.new_page()
            try:
                await page.goto("https://x.com/home", wait_until="domcontentloaded",
                                timeout=self.timeout_ms)
                await asyncio.sleep(3)
                login_button = await page.query_selector('a[href="/login"]')
                if login_button:
                    logger.warning("Chrome 用户数据目录中的 X 未登录，请在 Chrome 中先登录 X")
                    print("\n⚠️  Chrome 用户数据目录中的 X 似乎未登录。\n"
                          "请在 Chrome 中登录 X 后重试。\n")
                    return False
                logger.info("X 已登录，直接使用现有会话")
                return True
            finally:
                await page.close()
        else:
            # 普通模式：打开浏览器手动登录
            context = await self._create_context()
            page = await context.new_page()
            try:
                await page.goto("https://x.com/login", wait_until="domcontentloaded")
                logger.info("登录页面已打开，请在浏览器中手动登录。")
                print("\n⚠️  登录浏览器已打开。请登录 X，然后按 Enter 键继续。\n")
                input()
                cookies = await context.cookies()
                self.login_manager.save_cookies(cookies)
                logger.info("登录 Cookie 已保存成功")
                return True
            finally:
                await page.close()
                if not self.context:
                    await context.close()

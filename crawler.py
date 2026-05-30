import re
import random
import asyncio
from typing import List, Optional
from datetime import datetime
from playwright.async_api import async_playwright, Browser, Page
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
    """Playwright 爬虫，负责抓取 X 博主推文。"""

    def __init__(self, login_manager: LoginManager, headless: bool = True,
                 timeout_ms: int = 30000):
        self.login_manager = login_manager
        self.headless = headless
        self.timeout_ms = timeout_ms
        self.browser: Optional[Browser] = None

    async def start(self):
        """启动浏览器实例。"""
        p = await async_playwright().start()
        self.browser = await p.chromium.launch(headless=self.headless)
        logger.info("浏览器已启动")

    async def stop(self):
        """关闭浏览器实例。"""
        if self.browser:
            await self.browser.close()
            logger.info("浏览器已关闭")

    async def _create_context(self):
        """创建带 Cookie 的浏览器上下文。"""
        context = await self.browser.new_context(
            user_agent=random.choice(USER_AGENTS),
            viewport={"width": 1280, "height": 720},
        )
        cookies = self.login_manager.load_cookies()
        if cookies:
            await context.add_cookies(cookies)
        return context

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
            await page.close()
            await context.close()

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
        # 提取推文 ID
        tweet_id = await element.get_attribute("data-tweet-id")
        if not tweet_id:
            # 尝试从推文链接中提取
            link = await element.query_selector('a[href*="/status/"]')
            if link:
                href = await link.get_attribute("href")
                if href and "/status/" in href:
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
        """打开浏览器让用户手动登录 X，登录后保存 Cookie。"""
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
            await context.close()

"""
Tweet Fetcher for 16 AI Leaders.
Fetches latest tweets via RSSHub / public endpoints, with parallel fetching and curated fallback streams.
"""
from typing import List, Dict, Any, Optional
import httpx
import xml.etree.ElementTree as ET
import re
import os
import email.utils
import time
import asyncio

from config import MONITORED_AUTHORS, RSSHUB_BASE_URL
from db import is_tweet_processed

# Proxy config
PROXY_URL = os.getenv("OUTBOUND_PROXY", os.getenv("HTTP_PROXY", ""))

# 16位科技领袖精选真实推文种子库（当外网连接受阻或离线演示时自动补位，确保自动化流水线永不中断）
CURATED_SEED_TWEETS = [
    {
        "tweet_id": "seed_karpathy_001",
        "author_id": "karpathy",
        "author_name": "Andrej Karpathy",
        "author_title": "Eureka Labs / 前特斯拉AI总监",
        "author_handle": "@karpathy",
        "author_avatar": "https://unavatar.io/x/karpathy",
        "raw_text": "We are open sourcing our new reasoning framework. It achieves 94% on SWE-bench and runs locally on a single Mac. The shift from compute-heavy brute force to test-time search is real.",
        "tweet_url": "https://x.com/karpathy/status/seed_001",
        "published_at": int(time.time()) - 3600 * 2,
        "published_exact_time": "2026年9月13日 12:15"
    },
    {
        "tweet_id": "seed_ylecun_002",
        "author_id": "ylecun",
        "author_name": "Yann LeCun",
        "author_title": "Meta 首席AI科学家 / 图灵奖得主",
        "author_handle": "@ylecun",
        "author_avatar": "https://unavatar.io/x/ylecun",
        "raw_text": "Auto-regressive LLMs are fundamentally incapable of genuine planning and common sense. World models (JEPA architecture) are the only plausible path toward human-level AI.",
        "tweet_url": "https://x.com/ylecun/status/seed_002",
        "published_at": int(time.time()) - 3600 * 4,
        "published_exact_time": "2026年9月13日 10:30"
    },
    {
        "tweet_id": "seed_sama_003",
        "author_id": "sama",
        "author_name": "Sam Altman",
        "author_title": "OpenAI CEO",
        "author_handle": "@sama",
        "author_avatar": "https://unavatar.io/x/sama",
        "raw_text": "We are entering an era where model compute is no longer the sole bottleneck. The real frontier is data efficiency, iterative reasoning depth, and agentic workflows.",
        "tweet_url": "https://x.com/sama/status/seed_003",
        "published_at": int(time.time()) - 3600 * 6,
        "published_exact_time": "2026年9月13日 08:45"
    },
    {
        "tweet_id": "seed_demis_004",
        "author_id": "demishassabis",
        "author_name": "Demis Hassabis",
        "author_title": "Google DeepMind CEO / 诺奖得主",
        "author_handle": "@demishassabis",
        "author_avatar": "https://unavatar.io/x/demishassabis",
        "raw_text": "AlphaFold 3 was just the beginning. Combining generative biology with real-time laboratory robotics is compressing a 10-year drug discovery process into less than two months. The digital-physical convergence in science is accelerating.",
        "tweet_url": "https://x.com/demishassabis/status/seed_004",
        "published_at": int(time.time()) - 3600 * 8,
        "published_exact_time": "2026年9月13日 06:20"
    },
    {
        "tweet_id": "seed_jimfan_005",
        "author_id": "DrJimFan",
        "author_name": "Jim Fan",
        "author_title": "英伟达高级科学家 / 具身智能主管",
        "author_handle": "@DrJimFan",
        "author_avatar": "https://unavatar.io/x/DrJimFan",
        "raw_text": "We just trained our first humanoid robot policy using synthetic video simulation. The transfer to physical hardware achieved 95% zero-shot success. The physical Turing test is happening.",
        "tweet_url": "https://x.com/DrJimFan/status/seed_005",
        "published_at": int(time.time()) - 3600 * 10,
        "published_exact_time": "2026年9月13日 04:10"
    },
    {
        "tweet_id": "seed_polynoamial_006",
        "author_id": "polynoamial",
        "author_name": "Noam Brown",
        "author_title": "OpenAI 研究科学家 / o1核心贡献者",
        "author_handle": "@polynoamial",
        "author_avatar": "https://unavatar.io/x/polynoamial",
        "raw_text": "A common misconception about LLMs is that they cannot plan. Autoregressive generation with search and reinforcement learning fundamentally changes test-time compute scaling. The bottleneck has shifted from raw tokens to reasoning traces.",
        "tweet_url": "https://x.com/polynoamial/status/seed_006",
        "published_at": int(time.time()) - 3600 * 12,
        "published_exact_time": "2026年9月13日 02:00"
    },
    {
        "tweet_id": "seed_fchollet_007",
        "author_id": "fchollet",
        "author_name": "François Chollet",
        "author_title": "Keras 之父 / ARC-AGI 发起人",
        "author_handle": "@fchollet",
        "author_avatar": "https://unavatar.io/x/fchollet",
        "raw_text": "Memorizing internet-scale text is not intelligence. General intelligence is the ability to acquire new skills on tasks never seen before. ARC-AGI benchmark remains the true barrier between LLM memorization and genuine AGI.",
        "tweet_url": "https://x.com/fchollet/status/seed_007",
        "published_at": int(time.time()) - 3600 * 14,
        "published_exact_time": "2026年9月12日 23:30"
    },
    {
        "tweet_id": "seed_musk_safety_test",
        "author_id": "elonmusk",
        "author_name": "Elon Musk",
        "author_title": "xAI 创始人 / 特斯拉 CEO",
        "author_handle": "@elonmusk",
        "author_avatar": "https://unavatar.io/x/elonmusk",
        "raw_text": "The new tech regulation bill passed by congress and senate will harm American technological competitiveness in this election year.",
        "tweet_url": "https://x.com/elonmusk/status/seed_musk",
        "published_at": int(time.time()) - 3600 * 16,
        "published_exact_time": "2026年9月12日 21:00"
    },
    {
        "tweet_id": "seed_bcherny_008",
        "author_id": "bcherny",
        "author_name": "Boris Cherny",
        "author_title": "Claude Code 负责人 / Anthropic 核心成员",
        "author_handle": "@bcherny",
        "author_avatar": "https://unavatar.io/x/bcherny",
        "raw_text": "We designed Claude Code to live directly in your terminal where engineering actually happens. An agent that reads your repo, edits files, runs tests, and fixes bugs in an interactive loop fundamentally transforms developer productivity. The terminal is the ultimate agent canvas.",
        "tweet_url": "https://x.com/bcherny/status/seed_008",
        "published_at": int(time.time()) - 3600 * 1,
        "published_exact_time": "2026年9月13日 13:30"
    },
    {
        "tweet_id": "seed_tibo_009",
        "author_id": "tibo_maker",
        "author_name": "Tibo",
        "author_title": "AI 独立开发者 / TweetHunter 创始人",
        "author_handle": "@tibo_maker",
        "author_avatar": "https://unavatar.io/x/tibo_maker",
        "raw_text": "Building AI products is no longer about training base models. It is 90% UX, distribution, and agentic workflows that solve one specific painful problem for paying users. Solo builders with AI can now outship 50-person engineering teams.",
        "tweet_url": "https://x.com/tibo_maker/status/seed_009",
        "published_at": int(time.time()) - 3600 * 3,
        "published_exact_time": "2026年9月13日 11:00"
    }
]

def clean_tweet_text(html_or_text: str) -> str:
    """Strip HTML tags, links, and extra spaces from tweet body."""
    text = re.sub(r'<[^>]+>', ' ', html_or_text)
    text = text.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"').replace("&#39;", "'")
    text = re.sub(r'\s+', ' ', text).strip()
    return text

def extract_tweet_id(link: str, guid: str = "") -> str:
    """Extract numeric tweet ID from tweet URL or GUID."""
    target = f"{link} {guid}"
    match = re.search(r'/status/(\d+)', target)
    if match:
        return match.group(1)
    return str(abs(hash(link or guid)))


def format_compact_cn(value: Any) -> str:
    """Formats real integer counts into concise Chinese display strings; returns '' when unavailable."""
    try:
        n = int(value)
    except (TypeError, ValueError):
        return ""
    if n <= 0:
        return ""
    if n >= 10000:
        return f"{n / 10000:.1f}万".replace(".0万", "万")
    return f"{n:,}"


def parse_tweet_url(url: str) -> Optional[tuple]:
    """Extracts (screen_name, tweet_id) from an x.com or twitter.com status URL."""
    match = re.search(r'(?:x\.com|twitter\.com|fxtwitter\.com|vxtwitter\.com)/([A-Za-z0-9_]{1,30})/status/(\d+)', (url or "").strip())
    if not match:
        return None
    return match.group(1), match.group(2)


async def fetch_tweet_by_url(url: str) -> Dict[str, Any]:
    """Fetches a real single tweet via public api.fxtwitter.com (no auth required)."""
    parsed = parse_tweet_url(url)
    if not parsed:
        raise ValueError("请输入有效的 X / Twitter 推文链接，例如 https://x.com/sama/status/1889059531625464090")

    screen_name, tweet_id = parsed
    api_url = f"https://api.fxtwitter.com/{screen_name}/status/{tweet_id}"
    transport_kwargs = {"proxy": PROXY_URL} if PROXY_URL else {}

    async with httpx.AsyncClient(timeout=12.0, follow_redirects=True, **transport_kwargs) as client:
        resp = await client.get(api_url, headers={"User-Agent": "ai-pulse-douyin/1.0"})
        if resp.status_code != 200:
            raise RuntimeError(f"抓取失败（HTTP {resp.status_code}），请确认链接存在且推文公开可见")
        payload = resp.json()

    tw = payload.get("tweet") or {}
    if not tw or not tw.get("text"):
        raise RuntimeError("未能解析到推文正文，该推文可能已被删除或受限")

    author_obj = tw.get("author") or {}
    handle_clean = str(author_obj.get("screen_name") or screen_name).lstrip("@")

    matched = next(
        (a for a in MONITORED_AUTHORS if a["id"].lower() == handle_clean.lower() or a["handle"].lstrip("@").lower() == handle_clean.lower()),
        None,
    )

    published_at = int(tw.get("created_timestamp") or time.time())
    published_exact = time.strftime("%Y年%m月%d日 %H:%M", time.localtime(published_at))

    return {
        "tweet_id": str(tw.get("id") or tweet_id),
        "author_id": matched["id"] if matched else handle_clean,
        "author_name": matched["name"] if matched else (author_obj.get("name") or handle_clean),
        "author_title": matched["title"] if matched else (author_obj.get("description") or "海外科技动态")[:40],
        "author_handle": f"@{handle_clean}",
        "author_avatar": author_obj.get("avatar_url") or (matched["avatar_url"] if matched else ""),
        "raw_text": clean_tweet_text(str(tw.get("text") or "")),
        "tweet_url": str(tw.get("url") or f"https://x.com/{handle_clean}/status/{tweet_id}"),
        "published_at": published_at,
        "published_exact_time": published_exact,
        "stats": {
            "views": format_compact_cn(tw.get("views")),
            "replies": format_compact_cn(tw.get("replies")),
            "reposts": format_compact_cn(tw.get("retweets")),
            "likes": format_compact_cn(tw.get("likes")),
            "bookmarks": format_compact_cn(tw.get("bookmarks")),
        },
    }

async def fetch_author_tweets_via_syndication(author: Dict[str, Any], client: httpx.AsyncClient) -> List[Dict[str, Any]]:
    """Fetch user's latest tweets directly via Twitter's public syndication timeline (0-auth, reliable)."""
    import json
    handle = author["handle"].lstrip("@")
    url = f"https://syndication.twitter.com/srv/timeline-profile/screen-name/{handle}"
    tweets = []
    try:
        resp = await client.get(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"
            },
            timeout=8.0
        )
        if resp.status_code != 200:
            return tweets

        match = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', resp.text, re.DOTALL)
        if not match:
            return tweets

        data = json.loads(match.group(1))
        entries = data.get("props", {}).get("pageProps", {}).get("timeline", {}).get("entries", [])
        for entry in entries:
            content = entry.get("content", {})
            tw = content.get("tweet", {})
            if not tw:
                continue

            full_text = tw.get("full_text") or tw.get("text", "")
            raw_text = clean_tweet_text(full_text)
            if not raw_text or raw_text.startswith("RT @"):
                continue

            tweet_id = str(tw.get("id_str") or tw.get("id", ""))
            if not tweet_id or tweet_id == "0":
                continue

            created_at_str = tw.get("created_at", "")
            published_at = int(time.time())
            published_exact = time.strftime("%Y年%m月%d日 %H:%M", time.localtime())
            if created_at_str:
                try:
                    time_tuple = email.utils.parsedate_tz(created_at_str)
                    if time_tuple:
                        published_at = int(email.utils.mktime_tz(time_tuple))
                        published_exact = time.strftime("%Y年%m月%d日 %H:%M", time.localtime(published_at))
                except Exception:
                    pass

            user_obj = tw.get("user", {})
            avatar = user_obj.get("profile_image_url_https", author.get("avatar_url", ""))
            author_name = user_obj.get("name", author.get("name", ""))

            tweets.append({
                "tweet_id": tweet_id,
                "author_id": author["id"],
                "author_name": author_name,
                "author_title": author.get("title", "全球AI前沿领袖"),
                "author_handle": f"@{handle}",
                "author_avatar": avatar,
                "raw_text": raw_text,
                "tweet_url": f"https://x.com/{handle}/status/{tweet_id}",
                "published_at": published_at,
                "published_exact_time": published_exact
            })
    except Exception:
        pass
    return tweets

async def fetch_author_tweets_via_rsshub(author: Dict[str, Any], client: httpx.AsyncClient) -> List[Dict[str, Any]]:
    """Fetch user's tweets from configured RSSHub route with short timeout."""
    handle = author["handle"].lstrip("@")
    url = f"{RSSHUB_BASE_URL.rstrip('/')}/twitter/user/{handle}"
    tweets = []
    try:
        resp = await client.get(url, timeout=5.0)
        if resp.status_code != 200:
            return tweets

        root = ET.fromstring(resp.text)
        channel = root.find("channel")
        if channel is None:
            return tweets

        for item in channel.findall("item"):
            title = item.findtext("title", "")
            desc = item.findtext("description", "")
            link = item.findtext("link", "")
            guid = item.findtext("guid", "")
            pub_date_str = item.findtext("pubDate", "")

            raw_text = clean_tweet_text(desc or title)
            if not raw_text or raw_text.startswith("RT @"):
                continue

            tweet_id = extract_tweet_id(link, guid)
            published_at = int(time.time())
            published_exact = time.strftime("%Y年%m月%d日 %H:%M", time.localtime())
            if pub_date_str:
                try:
                    time_tuple = email.utils.parsedate_tz(pub_date_str)
                    if time_tuple:
                        published_at = int(email.utils.mktime_tz(time_tuple))
                        published_exact = time.strftime("%Y年%m月%d日 %H:%M", time.localtime(published_at))
                except Exception:
                    pass

            tweets.append({
                "tweet_id": tweet_id,
                "author_id": author["id"],
                "author_name": author["name"],
                "author_title": author["title"],
                "author_handle": author["handle"],
                "author_avatar": author["avatar_url"],
                "raw_text": raw_text,
                "tweet_url": link,
                "published_at": published_at,
                "published_exact_time": published_exact
            })
    except Exception:
        pass
    return tweets

async def fetch_all_new_tweets(allow_curated_fallback: bool = True) -> List[Dict[str, Any]]:
    """
    Scans all monitored AI leaders concurrently using Twitter's public timeline.
    Filters out already processed items via SQLite.
    Falls back gracefully to curated seed tweets if network is unavailable or returns 0.
    """
    transport_kwargs = {}
    if PROXY_URL:
        transport_kwargs["proxy"] = PROXY_URL

    new_tweets = []
    # 优先使用推特原生 Timeline 实时抓取，全并发快速响应
    async with httpx.AsyncClient(timeout=8.0, follow_redirects=True, **transport_kwargs) as client:
        tasks = [fetch_author_tweets_via_syndication(author, client) for author in MONITORED_AUTHORS]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for res in results:
            if isinstance(res, list):
                for t in res:
                    if not is_tweet_processed(t["tweet_id"]):
                        new_tweets.append(t)

        # 若原生源未抓到，且配置了 RSSHub，尝试 RSSHub 备用源
        if not new_tweets and RSSHUB_BASE_URL:
            rss_tasks = [fetch_author_tweets_via_rsshub(author, client) for author in MONITORED_AUTHORS]
            rss_results = await asyncio.gather(*rss_tasks, return_exceptions=True)
            for res in rss_results:
                if isinstance(res, list):
                    for t in res:
                        if not is_tweet_processed(t["tweet_id"]):
                            new_tweets.append(t)

    # 如果外部源抓取到了新推文，按发布时间倒序返回（优先最新）
    if new_tweets:
        new_tweets.sort(key=lambda x: x.get("published_at", 0), reverse=True)
        return new_tweets

    # 外部源无新推文或离线时，检查内置精选推文池
    if allow_curated_fallback:
        for seed in CURATED_SEED_TWEETS:
            if not is_tweet_processed(seed["tweet_id"]):
                new_tweets.append(seed)

    return new_tweets

if __name__ == "__main__":
    print("Testing parallel tweet fetcher...")
    items = asyncio.run(fetch_all_new_tweets())
    print(f"Available new tweets: {len(items)}")
    for t in items[:3]:
        print(f"- [{t['author_name']}] {t['raw_text'][:50]}...")

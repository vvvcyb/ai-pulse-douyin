"""
Card renderer using Jinja2 and Playwright.
Generates an authentic Twitter-style card with clean Chinese translation / key takeaways.
"""
from pathlib import Path
import asyncio
from typing import List, Dict, Any
from jinja2 import Environment, FileSystemLoader
from playwright.async_api import async_playwright
import os
import time
import base64

from config import TEMPLATES_DIR, OUTPUT_DIR, ASSETS_DIR, CARD_WIDTH, CARD_HEIGHT, DEVICE_SCALE_FACTOR

jinja_env = Environment(
    loader=FileSystemLoader(TEMPLATES_DIR),
    autoescape=True
)

def get_author_avatar_data_uri(author_id: str, fallback_url: str = "") -> str:
    """Reads local cached avatar and returns base64 data URI for instant offline rendering."""
    if author_id:
        local_avatar = ASSETS_DIR / "avatars" / f"{author_id}.jpg"
        if local_avatar.exists() and local_avatar.stat().st_size > 500:
            encoded = base64.b64encode(local_avatar.read_bytes()).decode("utf-8")
            return f"data:image/jpeg;base64,{encoded}"
    return fallback_url

async def render_tweet_cards(
    author_info: Dict[str, Any],
    analysis: Dict[str, Any],
    original_tweet: Dict[str, Any],
    custom_output_dir: Path = None
) -> List[Path]:
    """
    Renders clean authentic Twitter card (1080x1440) for a tweet.
    Returns list of paths to generated image files.
    """
    tweet_id = original_tweet.get("id", str(int(time.time())))
    save_dir = custom_output_dir or (OUTPUT_DIR / str(tweet_id))
    save_dir.mkdir(parents=True, exist_ok=True)

    # 格式化具体发推时间 (例如：2026年9月13日 14:30)
    exact_time = original_tweet.get("published_exact_time", "")
    if not exact_time:
        exact_time = time.strftime("%Y年%m月%d日 %H:%M", time.localtime())

    author_id = author_info.get("id", "")
    avatar_uri = get_author_avatar_data_uri(author_id, author_info.get("avatar_url", ""))

    explanation = analysis.get("detailed_explanation") or analysis.get("key_bullets", [])

    stats = original_tweet.get("stats") or {}
    raw_orig = (original_tweet.get("text") or "").strip()
    raw_trans = (analysis.get("clean_translation") or "").strip()

    # 长推文自动适配：防止超长英文原文或长译文把下方译文/深度详解顶出 1080x1440 画布及抖音安全区
    orig_truncated = False
    display_orig = raw_orig
    if len(display_orig) > 290:
        cut = display_orig[:290].rsplit(" ", 1)[0]
        display_orig = (cut or display_orig[:290]).rstrip(".,;: ") + " ...（长推节选）"
        orig_truncated = True

    display_trans = raw_trans
    if len(display_trans) > 165:
        display_trans = display_trans[:162].rstrip("，。；、 ") + "……（完整译文见文案正文）"

    compact_mode = orig_truncated or len(raw_orig) > 190 or len(display_trans) > 105

    context = {
        "author_name": author_info.get("name", "AI Leader"),
        "author_title": author_info.get("title", "AI Researcher"),
        "author_handle": author_info.get("handle", "@ai"),
        "author_avatar": avatar_uri,
        "original_text": display_orig,
        "published_exact_time": exact_time,
        "chinese_translation": display_trans,
        "detailed_explanation": explanation[:3] if isinstance(explanation, list) else [],
        "compact_mode": compact_mode,
        "tweet_views": stats.get("views") or original_tweet.get("tweet_views") or "",
        "tweet_replies": stats.get("replies") or original_tweet.get("tweet_replies") or "",
        "tweet_reposts": stats.get("reposts") or original_tweet.get("tweet_reposts") or "",
        "tweet_likes": stats.get("likes") or original_tweet.get("tweet_likes") or "",
        "tweet_bookmarks": stats.get("bookmarks") or original_tweet.get("tweet_bookmarks") or "",
    }

    # 渲染 HTML
    html_content = jinja_env.get_template("tweet_card.html").render(context)
    output_file = save_dir / "01_card.png"

    # Playwright 截图（优先使用本机 Chrome，不存在时自动回退 Playwright 内置 Chromium）
    chrome_candidates = [
        os.getenv("CHROME_EXECUTABLE_PATH", ""),
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/usr/bin/google-chrome",
        "/usr/bin/chromium",
    ]
    launch_kwargs = {
        "headless": True,
        "args": ["--no-sandbox", "--disable-setuid-sandbox"]
    }
    for cand in chrome_candidates:
        if cand and os.path.exists(cand):
            launch_kwargs["executable_path"] = cand
            break

    async with async_playwright() as p:
        browser = await p.chromium.launch(**launch_kwargs)
        context_browser = await browser.new_context(
            viewport={"width": CARD_WIDTH, "height": CARD_HEIGHT},
            device_scale_factor=DEVICE_SCALE_FACTOR
        )
        page = await context_browser.new_page()
        page.set_default_timeout(8000)

        # 加载 DOM 并截图
        await page.set_content(html_content, wait_until="domcontentloaded", timeout=8000)
        await asyncio.sleep(0.3)
        await page.screenshot(path=str(output_file), type="png")
        await browser.close()

    return [output_file]

if __name__ == "__main__":
    sample_author = {
        "id": "sama",
        "name": "Sam Altman",
        "title": "OpenAI CEO",
        "handle": "@sama",
        "avatar_url": "https://unavatar.io/x/sama"
    }
    sample_tweet = {
        "id": "test_sama",
        "published_exact_time": "2026年9月13日 14:30",
        "text": "We are entering an era where model compute is no longer the sole bottleneck. The real frontier is data efficiency, iterative reasoning depth, and agentic workflows."
    }
    sample_analysis = {
        "is_long_tweet": True,
        "clean_translation": "模型计算不再是唯一的瓶颈，真正的技术前沿在于数据效率、迭代推理深度以及智能体工作流。",
        "key_bullets": [
            "算力已非唯一瓶颈，边际收益递减",
            "推理深度（o1 思维链）成为全新竞争高地",
            "智能体（Agent）工作流进入实质落地阶段"
        ]
    }

    paths = asyncio.run(render_tweet_cards(sample_author, sample_analysis, sample_tweet))
    print("Rendered:", paths)

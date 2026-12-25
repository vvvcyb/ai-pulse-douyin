"""
AI Pulse Douyin - 全自动端到端流水线（拉取 → 解析 → 出图 → 发送一条龙）
Targeting 16 Top AI Influencers for Douyin-ready 3:4 vertical cards and copy.
"""
import argparse
import asyncio
import time
import json
import os
from pathlib import Path
import httpx
from apscheduler.schedulers.blocking import BlockingScheduler

from config import (
    FETCH_INTERVAL_MINUTES,
    OUTPUT_DIR,
    FEISHU_WEBHOOK_URL,
    WECOM_WEBHOOK_URL,
    TELEGRAM_BOT_TOKEN,
    TELEGRAM_CHAT_ID
)
from db import init_db, is_tweet_processed, save_tweet_record, get_recent_posts
from fetcher import fetch_all_new_tweets, CURATED_SEED_TWEETS
from compliance import check_political_safety, sanitize_for_douyin
from analyzer import analyze_tweet
from renderer import render_tweet_cards

async def dispatch_post_package(
    save_dir: Path,
    author_name: str,
    hook_title: str,
    caption: str,
    image_path: Path
):
    """Dispatches the generated package to local desktop notification and configured webhooks."""
    # 1. macOS 系统原生通知
    try:
        clean_title = hook_title.replace('"', '\\"')
        clean_author = author_name.replace('"', '\\"')
        os.system(f'''osascript -e 'display notification "{clean_title}" with title "🎉 抖音素材包已就绪" subtitle "{clean_author}"' ''')
    except Exception:
        pass

    # 2. 飞书 Webhook 推送
    if FEISHU_WEBHOOK_URL:
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                await client.post(FEISHU_WEBHOOK_URL, json={
                    "msg_type": "text",
                    "content": {"text": f"🎉 抖音发布素材就绪！\n【{author_name}】{hook_title}\n\n{caption}\n📁 目录: {save_dir}"}
                })
        except Exception as e:
            print(f"⚠️ [飞书推送异常]: {e}")

    # 3. 企业微信 Webhook 推送
    if WECOM_WEBHOOK_URL:
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                await client.post(WECOM_WEBHOOK_URL, json={
                    "msg_type": "text",
                    "text": {"content": f"🎉 抖音发布素材就绪！\n【{author_name}】{hook_title}\n\n{caption}\n📁 目录: {save_dir}"}
                })
        except Exception as e:
            print(f"⚠️ [企微推送异常]: {e}")

from typing import Optional

async def process_single_tweet(tweet: dict, auto_douyin: Optional[str] = None) -> bool:
    """Processes a single incoming tweet through the complete end-to-end pipeline."""
    tweet_id = str(tweet["tweet_id"])
    author_name = tweet["author_name"]
    author_id = tweet["author_id"]
    raw_text = tweet["raw_text"]
    author_title = tweet.get("author_title", "全球AI前沿领袖")
    author_handle = tweet.get("author_handle", f"@{author_id}")
    author_avatar = tweet.get("author_avatar", "")
    tweet_url = tweet.get("tweet_url", "")
    published_at = tweet.get("published_at", int(time.time()))
    published_exact_time = tweet.get("published_exact_time", "")
    if not published_exact_time:
        published_exact_time = time.strftime("%Y年%m月%d日 %H:%M", time.localtime(published_at))

    print("\n" + "─"*65)
    print(f"⚡ [1/4 发现动态] 作者: {author_name} ({author_title})")
    print(f"📄 原文摘要: {raw_text[:85]}...")

    # Step 1: 政治与地缘安全严格前置审查 (一票否决)
    is_safe, safety_reason = check_political_safety(raw_text)
    if not is_safe:
        print(f"🛑 [安全拦截] {safety_reason}，立即登记并终止流水线。")
        save_tweet_record(
            tweet_id=tweet_id,
            author_id=author_id,
            author_name=author_name,
            raw_text=raw_text,
            tweet_url=tweet_url,
            published_at=published_at,
            status="BLOCKED_SAFETY",
            safety_reason=safety_reason
        )
        return False

    # Step 2: 智能解析与文案精炼 (本地 Antigravity CLI / agy)
    print("🤖 [2/4 智能研判] 正在调用本机 Antigravity CLI (agy) 进行原文精翻与深度详解提取...")
    analysis = await analyze_tweet(
        tweet_text=raw_text,
        author_name=author_name,
        author_title=author_title
    )

    if not analysis.get("safety_passed", True):
        reason = analysis.get("safety_reason", "未通过平台合规审查")
        print(f"🛑 [模型安全拦截] {reason}，已跳过。")
        save_tweet_record(
            tweet_id=tweet_id,
            author_id=author_id,
            author_name=author_name,
            raw_text=raw_text,
            tweet_url=tweet_url,
            published_at=published_at,
            status="BLOCKED_SAFETY",
            safety_reason=reason
        )
        return False

    hook_title = analysis.get("douyin_hook_title", f"{author_name} 谈大模型前沿")
    clean_trans = analysis.get("clean_translation", "")
    detailed_bullets = analysis.get("detailed_explanation") or analysis.get("key_bullets", [])

    print(f"✨ 提炼标题: 【{hook_title}】 (翻译与深度详解已就绪)")

    # Step 3: 高清渲染 3:4 竖屏推特风格图文卡片 (Playwright 无头 Chrome，带安全区留白)
    print("🎨 [3/4 卡片出图] 正在渲染 1080×1440 极客暗黑风卡片（底部预留抖音安全区，严防遮挡）...")
    save_dir = OUTPUT_DIR / f"{author_id}_{tweet_id}"
    save_dir.mkdir(parents=True, exist_ok=True)

    author_info = {
        "id": author_id,
        "name": author_name,
        "title": author_title,
        "handle": author_handle,
        "avatar_url": author_avatar
    }

    original_tweet_payload = {
        "id": tweet_id,
        "text": raw_text,
        "published_exact_time": published_exact_time
    }

    image_paths = await render_tweet_cards(
        author_info=author_info,
        analysis=analysis,
        original_tweet=original_tweet_payload,
        custom_output_dir=save_dir
    )

    card_image = image_paths[0] if image_paths else (save_dir / "01_card.png")

    # Step 4: 制作并保存抖音发布包与文案
    print("📦 [4/4 生成发送] 正在组装抖音全套发布文案包并触发本地分发通知...")
    
    # 格式化文案：译文 + 深度解读（不露 AI 痕迹，删除营销号互动套话）
    detailed_text = analysis.get("detailed_analysis", "").strip()
    if not detailed_text and detailed_bullets:
        detailed_text = "\n".join([f"0{i+1} {b}" for i, b in enumerate(detailed_bullets)])

    analysis_section = f"\n【解读】\n{detailed_text}\n" if detailed_text else ""
    hashtags = f"#{author_name.replace(' ', '')} #人工智能 #大模型 #科技前沿"
    hook_clean = hook_title.strip("【】[] ")
    post_caption = f"""📌【{hook_clean}】

【译文】
{clean_trans}
{analysis_section}
{hashtags}
""".strip() + "\n"

    (save_dir / "douyin_post.txt").write_text(post_caption, encoding="utf-8")
    (save_dir / "data.json").write_text(json.dumps({
        "author": author_info,
        "analysis": analysis,
        "tweet": tweet,
        "card_image": str(card_image),
        "post_caption": post_caption
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    # 持久化到 SQLite
    save_tweet_record(
        tweet_id=tweet_id,
        author_id=author_id,
        author_name=author_name,
        raw_text=raw_text,
        tweet_url=tweet_url,
        published_at=published_at,
        status="PROCESSED",
        importance_score=5,
        douyin_hook_title=hook_title,
        clean_translation=clean_trans,
        output_dir=str(save_dir)
    )

    # 触发分发推送与系统通知
    await dispatch_post_package(
        save_dir=save_dir,
        author_name=author_name,
        hook_title=hook_title,
        caption=post_caption,
        image_path=card_image
    )

    # 若开启了抖音全自动分发 (草稿箱 / 直发)
    if auto_douyin:
        try:
            from publisher import publish_tweet_package
            print(f"\n📲 [抖音自动化对接] 正在执行自动【{auto_douyin.upper()}】...")
            pub_res = await publish_tweet_package(
                tweet_id=tweet_id,
                title=hook_title,
                caption=post_caption,
                card_image_path=card_image,
                mode=auto_douyin
            )
            if pub_res.get("success"):
                print(f"🎉 抖音自动化【{auto_douyin.upper()}】成功！")
            else:
                print(f"⚠️ 抖音自动化执行提示: {pub_res.get('error')}")
        except Exception as e:
            print(f"⚠️ [抖音发布模块调用异常]: {e}")

    print("🎉" * 28)
    print(f"🚀 [一条龙完成] 抖音发布素材包已就绪！")
    print(f"📌 爆款标题: {hook_title}")
    print(f"🖼️ 图文卡片: {card_image}")
    print(f"📁 素材目录: {save_dir}")
    print("🎉" * 28)
    return True

async def run_pipeline_cycle(max_items: int = 5, allow_curated: bool = True, auto_douyin: Optional[str] = None):
    """Single full fetch and process cycle."""
    init_db()
    print("\n" + "="*65)
    print("📡 [全网巡检启动] 正在扫描 16 位核心 AI 领袖的最新推特动态...")
    print("="*65)

    new_tweets = await fetch_all_new_tweets(allow_curated_fallback=allow_curated)
    if not new_tweets:
        print("☕ 当前无新的未处理动态，系统保持待命。")
        return 0

    print(f"📬 发现 {len(new_tweets)} 条待处理推文，开始执行自动化一条龙...")
    processed_count = 0
    for tweet in new_tweets[:max_items]:
        success = await process_single_tweet(tweet, auto_douyin=auto_douyin)
        if success:
            processed_count += 1

    print(f"\n🏁 本轮一条龙处理完毕，共成功出图并打包: {processed_count} 篇。")
    return processed_count

def print_status():
    """Prints recent processed records."""
    init_db()
    recent = get_recent_posts(10)
    print("\n" + "="*65)
    print("📊 AI Pulse 抖音图文自动化流水线 - 历史生成看板 (最近 10 条)")
    print("="*65)
    if not recent:
        print("暂无记录。运行 `python main.py --once` 即可发起首次全自动流水线。")
    for r in recent:
        print(f"📌 [{r['author_name']}] {r['douyin_hook_title']}")
        print(f"   状态: {r['status']} | 目录: {r['output_dir']}")
        print("─" * 65)

def main():
    parser = argparse.ArgumentParser(description="AI Pulse 抖音全自动流水线（拉取解析发送一条龙）")
    parser.add_argument("--once", action="store_true", help="立即执行一次自动化拉取解析发送流水线")
    parser.add_argument("--demo", action="store_true", help="立即运行演示模式（精选 1 篇短推和 1 篇长推完整走通流水线并出图）")
    parser.add_argument("--watch", action="store_true", help="启动常驻定时巡检服务")
    parser.add_argument("--auto-draft", action="store_true", help="一条龙处理完毕后，自动存为抖音草稿（推荐测试）")
    parser.add_argument("--auto-publish", action="store_true", help="一条龙处理完毕后，自动发布到抖音（受频控限制）")
    parser.add_argument("--status", action="store_true", help="查看历史生成记录看板")

    args = parser.parse_args()

    auto_mode = None
    if args.auto_publish:
        auto_mode = "publish"
    elif args.auto_draft:
        auto_mode = "draft"

    if args.status:
        print_status()
        return

    if args.demo:
        print("🚀 [Demo 演示] 启动全自动流水线演示（覆盖短推直翻与长推提要两种形态）...")
        async def run_demo():
            init_db()
            demo_items = [CURATED_SEED_TWEETS[0], CURATED_SEED_TWEETS[1], CURATED_SEED_TWEETS[7]]
            for item in demo_items:
                await process_single_tweet(item, auto_douyin=auto_mode)
        asyncio.run(run_demo())
        return

    if args.watch:
        print(f"🚀 启动常驻定时巡检守护进程（每 {FETCH_INTERVAL_MINUTES} 分钟巡检一次）...")
        if auto_mode:
            print(f"⚙️ 已开启全自动抖音对接模式: 【{auto_mode.upper()}】")
        scheduler = BlockingScheduler()
        asyncio.run(run_pipeline_cycle(auto_douyin=auto_mode))
        scheduler.add_job(
            lambda: asyncio.run(run_pipeline_cycle(auto_douyin=auto_mode)),
            'interval',
            minutes=FETCH_INTERVAL_MINUTES
        )
        try:
            scheduler.start()
        except (KeyboardInterrupt, SystemExit):
            print("\n👋 巡检服务已安全退出。")
    else:
        # 默认立即执行单次全自动一条龙
        asyncio.run(run_pipeline_cycle(max_items=3, auto_douyin=auto_mode))

if __name__ == "__main__":
    main()

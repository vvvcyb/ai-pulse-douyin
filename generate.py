"""
One-click CLI generator for Douyin AI Tweet Posts.
Usage:
    python generate.py --interactive
    python generate.py --author sama --text "Your tweet text here..."
"""
import argparse
import asyncio
import time
from pathlib import Path
import json

from config import MONITORED_AUTHORS, OUTPUT_DIR
from analyzer import analyze_tweet
from renderer import render_tweet_cards
from fetcher import fetch_tweet_by_url

def get_author_info(author_input: str) -> dict:
    """Find author by ID, handle, or name; fallback to custom author."""
    author_input_lower = author_input.lower().strip().lstrip("@")
    for a in MONITORED_AUTHORS:
        if (a["id"].lower() == author_input_lower or 
            a["handle"].lower().lstrip("@") == author_input_lower or 
            a["name"].lower() == author_input_lower):
            return a
    
    # Custom author
    return {
        "id": author_input_lower,
        "name": author_input,
        "title": "全球科技领袖",
        "handle": f"@{author_input_lower}",
        "avatar_url": f"https://ui-avatars.com/api/?name={author_input}&background=6366f1&color=fff&size=200"
    }

async def process_tweet_to_douyin(
    author_id: str,
    tweet_text: str,
    custom_time: str = "",
    author_override: dict = None,
    stats: dict = None,
    tweet_url: str = "",
) -> Path:
    author = author_override or get_author_info(author_id)
    post_id = f"{author['id']}_{int(time.time())}"
    save_dir = OUTPUT_DIR / post_id
    save_dir.mkdir(parents=True, exist_ok=True)
    exact_time = custom_time or time.strftime("%Y年%m月%d日 %H:%M", time.localtime())

    print("\n" + "="*50)
    print(f"🚀 正在处理来自 [{author['name']}] 的推特内容...")
    print("="*50)

    # 1. AI 研判与文案提炼
    print("🤖 [1/3] 正在调用大模型生成中文译文与结构化分析...")
    analysis = await analyze_tweet(
        tweet_text=tweet_text,
        author_name=author["name"],
        author_title=author["title"]
    )
    print(f"ℹ️ 模型来源: {analysis.get('analysis_source')}")

    # 严密门禁拦截：政治敏感或违规内容一票否决
    if not analysis.get("safety_passed", True):
        reason = analysis.get("safety_reason", "未通过平台合规安全审核")
        print("\n" + "⚠️"*25)
        print(f"🛑【合规安全拦截】该内容无法生成抖音图文！")
        print(f"原因: {reason}")
        print("⚠️"*25 + "\n")
        return save_dir

    tweet_data = {
        "id": post_id,
        "published_exact_time": exact_time,
        "text": tweet_text,
        "tweet_url": tweet_url,
        "stats": stats or {},
    }

    # 2. 渲染 3:4 高清图文卡片
    print("🎨 [2/3] 正在使用 Playwright 渲染 1080×1440 极客暗黑风高清卡片...")
    image_paths = await render_tweet_cards(
        author_info=author,
        analysis=analysis,
        original_tweet=tweet_data,
        custom_output_dir=save_dir
    )

    # 3. 组织发布文案
    print("📝 [3/3] 正在组装抖音发布文案与话题标签...")
    detailed_text = (analysis.get("detailed_analysis") or "").strip()
    bullets = analysis.get("detailed_explanation") or analysis.get("key_bullets") or []
    if not detailed_text and bullets:
        detailed_text = "\n".join([f"0{i+1} {b}" for i, b in enumerate(bullets)])
    analysis_section = f"\n【解读】\n{detailed_text}\n" if detailed_text else ""
    hashtags = f"#{author['name'].replace(' ', '')} #人工智能 #AI最新进展 #大模型 #科技前沿"
    hook_clean = str(analysis.get("douyin_hook_title") or f"{author['name']} 最新动态").strip("【】[] ")
    post_caption = f"""📌【{hook_clean}】

【译文】
{analysis.get('clean_translation', '')}
{analysis_section}
{hashtags}
""".strip() + "\n"

    # 保存发布包到本地
    caption_file = save_dir / "douyin_post.txt"
    caption_file.write_text(post_caption, encoding="utf-8")

    meta_file = save_dir / "data.json"
    meta_file.write_text(json.dumps({
        "author": author,
        "analysis": analysis,
        "tweet": tweet_data,
        "images": [str(p) for p in image_paths]
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n" + "✨"*25)
    print(f"🎉 抖音发布素材包已成功生成！")
    print(f"📁 保存目录: {save_dir}")
    print("✨"*25)

    print("\n📋【可以直接复制到抖音的发布文案】:")
    print("-" * 50)
    print(post_caption)
    print("-" * 50)

    print(f"\n🖼️【生成的 3 张 3:4 竖屏高清图】:")
    for img in image_paths:
        print(f"  👉 {img}")

    return save_dir

def main():
    parser = argparse.ArgumentParser(description="AI 推特转抖音图文生成器")
    parser.add_argument("--url", type=str, default="", help="直接传入 X / Twitter 推文链接自动抓取")
    parser.add_argument("--author", type=str, default="", help="推特作者标识，如 sama, karpathy, ylecun")
    parser.add_argument("--text", type=str, default="", help="推特原文内容")
    parser.add_argument("--interactive", action="store_true", help="交互式输入模式")

    args = parser.parse_args()

    if args.url:
        async def _run_url():
            tw = await fetch_tweet_by_url(args.url)
            author_override = {
                "id": tw["author_id"],
                "name": tw["author_name"],
                "title": tw["author_title"],
                "handle": tw["author_handle"],
                "avatar_url": tw["author_avatar"],
            }
            await process_tweet_to_douyin(
                author_id=tw["author_id"],
                tweet_text=tw["raw_text"],
                custom_time=tw["published_exact_time"],
                author_override=author_override,
                stats=tw.get("stats"),
                tweet_url=tw.get("tweet_url", args.url),
            )
        asyncio.run(_run_url())
        return

    if args.interactive or (not args.author and not args.text):
        print("\n" + "="*50)
        print("💡 AI 推特动态转抖音图文生成工具（独立测试版）")
        print("="*50)
        print("可选作者快捷代号:")
        for idx, a in enumerate(MONITORED_AUTHORS, 1):
            print(f"  [{a['id']}] {a['name']} ({a['title']})")
        print("-" * 50)

        author_input = input("请输入作者代号或名字 (默认 sama): ").strip()
        if not author_input:
            author_input = "sama"

        print("\n请输入推特原文（支持换行，输入完成后在空行输入 EOF 结束，或者直接回车使用测试推文）:")
        lines = []
        while True:
            try:
                line = input()
                if line.strip() == "EOF":
                    break
                lines.append(line)
                if not lines[0]:  # 如果第一行直接回车，直接退出使用预设
                    break
            except EOFError:
                break

        tweet_text = "\n".join(lines).strip()
        if not tweet_text:
            tweet_text = "The future of intelligence is decentralized, open, and verified. Closed-source frontier labs will soon face the same Commoditize Your Complement realities that shaped the early internet."
            print(f"\n[使用默认测试推文]:\n{tweet_text}")

        asyncio.run(process_tweet_to_douyin(author_input, tweet_text))

    else:
        if not args.text:
            print("错误: 请通过 --url 或 --text 提供内容，或使用 --interactive 交互模式。")
            return
        asyncio.run(process_tweet_to_douyin(args.author or "sama", args.text))

if __name__ == "__main__":
    main()

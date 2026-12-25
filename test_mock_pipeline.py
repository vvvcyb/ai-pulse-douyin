"""
Simulates incoming tweets to verify end-to-end pipeline with SQLite & safety gates.
"""
import asyncio
from main import process_single_tweet
from db import init_db

MOCK_INCOMING_TWEETS = [
    {
        "tweet_id": "mock_ylecun_901",
        "author_id": "ylecun",
        "author_name": "Yann LeCun",
        "author_title": "Meta 首席AI科学家 / 图灵奖得主",
        "author_handle": "@ylecun",
        "author_avatar": "https://unavatar.io/x/ylecun",
        "raw_text": "Auto-regressive LLMs are fundamentally incapable of genuine planning and common sense. World models (JEPA architecture) are the only plausible path toward human-level AI.",
        "tweet_url": "https://x.com/ylecun/status/mock_901",
        "published_at": 1788528000
    },
    {
        "tweet_id": "mock_jimfan_902",
        "author_id": "DrJimFan",
        "author_name": "Jim Fan",
        "author_title": "英伟达高级科学家 / 具身智能主管",
        "author_handle": "@DrJimFan",
        "author_avatar": "https://unavatar.io/x/DrJimFan",
        "raw_text": "We just trained our first humanoid robot policy using synthetic video simulation. The transfer to physical hardware achieved 95% zero-shot success. The physical Turing test is happening.",
        "tweet_url": "https://x.com/DrJimFan/status/mock_902",
        "published_at": 1788528100
    },
    {
        "tweet_id": "mock_musk_903",
        "author_id": "elonmusk",
        "author_name": "Elon Musk",
        "author_title": "xAI 创始人 / 特斯拉 CEO",
        "author_handle": "@elonmusk",
        "author_avatar": "https://unavatar.io/x/elonmusk",
        "raw_text": "The new bill passed by congress and senate will harm American technological competitiveness in this election year.",
        "tweet_url": "https://x.com/elonmusk/status/mock_903",
        "published_at": 1788528200
    }
]

async def run_simulation():
    init_db()
    print("="*60)
    print("🧪 开始执行全链路端到端模拟测试（3篇不同类型推文）...")
    print("="*60)

    for tweet in MOCK_INCOMING_TWEETS:
        await process_single_tweet(tweet)

if __name__ == "__main__":
    asyncio.run(run_simulation())

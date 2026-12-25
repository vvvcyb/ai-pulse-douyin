"""
Configuration for AI Pulse Douyin.
"""
from pathlib import Path
import os
from dotenv import load_dotenv

# App paths
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

DATA_DIR = BASE_DIR / "data"
TEMPLATES_DIR = BASE_DIR / "templates"
ASSETS_DIR = BASE_DIR / "assets"
OUTPUT_DIR = BASE_DIR / "output"

DATA_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

# Database path
DB_PATH = Path(os.getenv("DB_PATH", str(DATA_DIR / "pipeline.db")))

# 16位核心AI领袖监控名单
MONITORED_AUTHORS = [
    # --- 第一梯队：顶级实验室掌舵人 ---
    {
        "id": "sama",
        "name": "Sam Altman",
        "title": "OpenAI CEO",
        "handle": "@sama",
        "avatar_url": "https://unavatar.io/x/sama",
        "priority": "P0"
    },
    {
        "id": "ilyasut",
        "name": "Ilya Sutskever",
        "title": "SSI 创始人 / 前OpenAI首席科学家",
        "handle": "@ilyasut",
        "avatar_url": "https://unavatar.io/x/ilyasut",
        "priority": "P0"
    },
    {
        "id": "demishassabis",
        "name": "Demis Hassabis",
        "title": "Google DeepMind CEO / 诺奖得主",
        "handle": "@demishassabis",
        "avatar_url": "https://unavatar.io/x/demishassabis",
        "priority": "P0"
    },
    {
        "id": "DarioAmodei",
        "name": "Dario Amodei",
        "title": "Anthropic (Claude) CEO",
        "handle": "@DarioAmodei",
        "avatar_url": "https://unavatar.io/x/DarioAmodei",
        "priority": "P0"
    },
    {
        "id": "gdb",
        "name": "Greg Brockman",
        "title": "OpenAI 总裁兼联合创始人",
        "handle": "@gdb",
        "avatar_url": "https://unavatar.io/x/gdb",
        "priority": "P1"
    },
    {
        "id": "arthurmensch",
        "name": "Arthur Mensch",
        "title": "Mistral AI 联合创始人兼CEO",
        "handle": "@arthurmensch",
        "avatar_url": "https://unavatar.io/x/arthurmensch",
        "priority": "P1"
    },

    # --- 第二梯队：硬核科学家与学术顶流 ---
    {
        "id": "karpathy",
        "name": "Andrej Karpathy",
        "title": "Eureka Labs / 前特斯拉AI总监",
        "handle": "@karpathy",
        "avatar_url": "https://unavatar.io/x/karpathy",
        "priority": "P0"
    },
    {
        "id": "DrJimFan",
        "name": "Jim Fan",
        "title": "英伟达高级科学家 / 具身智能主管",
        "handle": "@DrJimFan",
        "avatar_url": "https://unavatar.io/x/DrJimFan",
        "priority": "P0"
    },
    {
        "id": "fchollet",
        "name": "François Chollet",
        "title": "Keras 之父 / ARC-AGI 发起人",
        "handle": "@fchollet",
        "avatar_url": "https://unavatar.io/x/fchollet",
        "priority": "P1"
    },
    {
        "id": "polynoamial",
        "name": "Noam Brown",
        "title": "OpenAI 研究科学家 / o1核心贡献者",
        "handle": "@polynoamial",
        "avatar_url": "https://unavatar.io/x/polynoamial",
        "priority": "P1"
    },

    # --- 第三梯队：观点交锋与争议顶流 ---
    {
        "id": "ylecun",
        "name": "Yann LeCun",
        "title": "Meta 首席AI科学家 / 图灵奖得主",
        "handle": "@ylecun",
        "avatar_url": "https://unavatar.io/x/ylecun",
        "priority": "P0"
    },
    {
        "id": "elonmusk",
        "name": "Elon Musk",
        "title": "xAI 创始人 / 特斯拉 CEO",
        "handle": "@elonmusk",
        "avatar_url": "https://unavatar.io/x/elonmusk",
        "priority": "P0"
    },
    {
        "id": "GaryMarcus",
        "name": "Gary Marcus",
        "title": "知名 AI 学者 / 深度学习怀疑论者",
        "handle": "@GaryMarcus",
        "avatar_url": "https://unavatar.io/x/GaryMarcus",
        "priority": "P1"
    },
    {
        "id": "paulg",
        "name": "Paul Graham",
        "title": "YC 联合创始人 / 硅谷创业教父",
        "handle": "@paulg",
        "avatar_url": "https://unavatar.io/x/paulg",
        "priority": "P1"
    },

    # --- 第四梯队：开源生态与工具领军人 ---
    {
        "id": "ClementDelangue",
        "name": "Clément Delangue",
        "title": "Hugging Face 联合创始人兼CEO",
        "handle": "@ClementDelangue",
        "avatar_url": "https://unavatar.io/x/ClementDelangue",
        "priority": "P1"
    },
    {
        "id": "hwchase17",
        "name": "Harrison Chase",
        "title": "LangChain 联合创始人兼CEO",
        "handle": "@hwchase17",
        "avatar_url": "https://unavatar.io/x/hwchase17",
        "priority": "P2"
    },

    # --- 第五梯队：AI Coding / Agent 与 独立开发者领军人 ---
    {
        "id": "bcherny",
        "name": "Boris Cherny",
        "title": "Claude Code 负责人 / Anthropic 核心成员",
        "handle": "@bcherny",
        "avatar_url": "https://unavatar.io/x/bcherny",
        "priority": "P0"
    },
    {
        "id": "alexalbert__",
        "name": "Alex Albert",
        "title": "Anthropic 开发者关系负责人 / Claude推广者",
        "handle": "@alexalbert__",
        "avatar_url": "https://unavatar.io/x/alexalbert__",
        "priority": "P1"
    },
    {
        "id": "tibo_maker",
        "name": "Tibo",
        "title": "AI 独立开发者 / TweetHunter 创始人",
        "handle": "@tibo_maker",
        "avatar_url": "https://unavatar.io/x/tibo_maker",
        "priority": "P1"
    },

    # --- 第六梯队：AI搜索、应用落地与领衔学者 ---
    {
        "id": "AndrewYNg",
        "name": "Andrew Ng",
        "title": "斯坦福教授 / DeepLearning.AI 创始人",
        "handle": "@AndrewYNg",
        "avatar_url": "https://unavatar.io/x/AndrewYNg",
        "priority": "P0"
    },
    {
        "id": "geoffreyhinton",
        "name": "Geoffrey Hinton",
        "title": "诺奖得主 / 图灵奖得主 / 深度学习之父",
        "handle": "@geoffreyhinton",
        "avatar_url": "https://unavatar.io/x/geoffreyhinton",
        "priority": "P0"
    },
    {
        "id": "AravSrinivas",
        "name": "Aravind Srinivas",
        "title": "Perplexity CEO / AI搜索领军人",
        "handle": "@AravSrinivas",
        "avatar_url": "https://unavatar.io/x/AravSrinivas",
        "priority": "P0"
    },
    {
        "id": "amasad",
        "name": "Amjad Masad",
        "title": "Replit CEO / AI编程环境先驱",
        "handle": "@amasad",
        "avatar_url": "https://unavatar.io/x/amasad",
        "priority": "P1"
    },
    {
        "id": "levelsio",
        "name": "Pieter Levels",
        "title": "独立开发者顶流 / PhotoAI 创始人",
        "handle": "@levelsio",
        "avatar_url": "https://unavatar.io/x/levelsio",
        "priority": "P1"
    },
    {
        "id": "jxmnop",
        "name": "Jason Wei",
        "title": "OpenAI 核心研究员 / 思维链CoT提出者",
        "handle": "@jxmnop",
        "avatar_url": "https://unavatar.io/x/jxmnop",
        "priority": "P1"
    },
    {
        "id": "rowancheung",
        "name": "Rowan Cheung",
        "title": "The Rundown AI 创始人 / 顶流科技博主",
        "handle": "@rowancheung",
        "avatar_url": "https://unavatar.io/x/rowancheung",
        "priority": "P1"
    },
    {
        "id": "swyx",
        "name": "Swyx",
        "title": "AI Engineer 峰会发起人 / Latent Space 主播",
        "handle": "@swyx",
        "avatar_url": "https://unavatar.io/x/swyx",
        "priority": "P1"
    }
]

# AI / LLM configuration
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "gemini")  # gemini, openai_compatible, deepseek, ollama
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
OPENAI_COMPATIBLE_BASE_URL = os.getenv("OPENAI_COMPATIBLE_BASE_URL", "")
OPENAI_COMPATIBLE_API_KEY = os.getenv("OPENAI_COMPATIBLE_API_KEY", "")
OPENAI_COMPATIBLE_MODEL = os.getenv("OPENAI_COMPATIBLE_MODEL", "gpt-4o-mini")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "")
LLM_MODEL = os.getenv("LLM_MODEL", "gemini-3.5-flash-lite")

# Ingestion settings
RSSHUB_BASE_URL = os.getenv("RSSHUB_BASE_URL", "https://rsshub.app")
FETCH_INTERVAL_MINUTES = int(os.getenv("FETCH_INTERVAL_MINUTES", "15"))

# Push Notification Webhooks (后期接入分发时使用)
FEISHU_WEBHOOK_URL = os.getenv("FEISHU_WEBHOOK_URL", "")
WECOM_WEBHOOK_URL = os.getenv("WECOM_WEBHOOK_URL", "")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

# Rendering settings
CARD_WIDTH = 1080
CARD_HEIGHT = 1440
DEVICE_SCALE_FACTOR = 2  # 2x for retina crystal-clear output

# Douyin Publisher & Rate Limiting settings (方案A：全自动直发，仅保留基础防刷)
DOUYIN_PROFILE_DIR = Path(os.getenv("DOUYIN_PROFILE_DIR", str(DATA_DIR / "douyin_profile")))
DOUYIN_PROFILE_DIR.mkdir(parents=True, exist_ok=True)
MAX_DAILY_PUBLISH_COUNT = int(os.getenv("MAX_DAILY_PUBLISH_COUNT", "20"))
MIN_PUBLISH_INTERVAL_HOURS = float(os.getenv("MIN_PUBLISH_INTERVAL_HOURS", "0.25"))  # 15分钟防连续刷屏
DOUYIN_CREATOR_UPLOAD_URL = "https://creator.douyin.com/creator-micro/content/upload?default-tab=3"


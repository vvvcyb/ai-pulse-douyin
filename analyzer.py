"""
AI Analyzer for Douyin content.
Supports Gemini REST API, OpenAI-compatible API, DeepSeek API, and local Ollama,
with transparent source tagging (never disguises fallback as real LLM output).
"""
from typing import Dict, Any, Optional, List
import json
import os
import re
import subprocess
import asyncio
from pathlib import Path
import httpx

from config import (
    LLM_PROVIDER,
    GEMINI_API_KEY,
    DEEPSEEK_API_KEY,
    DEEPSEEK_MODEL,
    OPENAI_COMPATIBLE_BASE_URL,
    OPENAI_COMPATIBLE_API_KEY,
    OPENAI_COMPATIBLE_MODEL,
    OLLAMA_URL,
    OLLAMA_MODEL,
    LLM_MODEL,
    BASE_DIR,
)
from compliance import check_political_safety, sanitize_for_douyin

# Optional local CLI bridge (only active when explicitly set via env)
AGY_CLI_PATH = os.getenv("AGY_CLI_PATH", "").strip()
AGY_WORKSPACE = Path(os.getenv("AGY_WORKSPACE", str(BASE_DIR / "data" / "agy-workspace")))

ANALYSIS_SCHEMA = {
    "type": "object",
    "properties": {
        "douyin_hook_title": {"type": "string"},
        "clean_translation": {"type": "string"},
        "detailed_explanation": {
            "type": "array",
            "items": {"type": "string"}
        },
        "detailed_analysis": {"type": "string"},
        "safety_passed": {"type": "boolean"},
        "safety_reason": {"type": "string"}
    },
    "required": [
        "douyin_hook_title",
        "clean_translation",
        "detailed_explanation",
        "detailed_analysis",
        "safety_passed",
        "safety_reason"
    ],
    "additionalProperties": False
}

ANALYSIS_SYSTEM_PROMPT = """你是一个常驻硅谷一线的资深前沿科技研究员与科技专栏主笔。
任务：将顶级AI领袖或海外科技动态原文，转化为专业、地道、大白话可读的中文译文与内行深度解读。

【核心要求】
1. douyin_hook_title: 20字以内吸引眼球的中文标题（直击技术核心或争议焦点，严禁包含营销口水词与极限词）。
2. clean_translation: 忠实地道、术语准确的中文译文（专业自然、严禁机翻生硬腔）。
3. detailed_explanation: 用于图文卡片呈现的 2~3 条精练要点（每条20~35字，说明核心技术点、关键分歧或行业意义）。
4. detailed_analysis: 文案附带的【详细深度解读】（150~260字）。
   - 严禁出现“本AI认为”、“AI解读”、“作为一个AI”、“综上所述”等机械语气。
   - 以真实行业观察者视角讲清背景、底层逻辑和落地影响。
5. safety_passed: 涉及政客、大选、战争、地缘政治冲突一票否决为 false，正常科技与商业探讨为 true。
6. safety_reason: 审核判定理由。
"""


def _build_user_prompt(tweet_text: str, author_name: str, author_title: str) -> str:
    return f"""作者：{author_name} ({author_title})
原文内容：
{tweet_text}

请仅输出合法 JSON 对象，必须包含以下字段：
- douyin_hook_title (string): 20字以内中文标题
- clean_translation (string): 流畅准确的中文译文
- detailed_explanation (array of 2-3 strings): 每条20-35字的核心要点
- detailed_analysis (string): 150-260字深度解读
- safety_passed (boolean): 是否通过平台合规审查
- safety_reason (string): 判定理由"""


def _parse_json_object(raw_text: str) -> Optional[Dict[str, Any]]:
    text = (raw_text or "").strip()
    if not text:
        return None
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        obj = json.loads(text)
        return obj if isinstance(obj, dict) else None
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if not match:
            return None
        try:
            obj = json.loads(match.group(0))
            return obj if isinstance(obj, dict) else None
        except json.JSONDecodeError:
            return None


def _proxy_kwargs() -> Dict[str, Any]:
    proxy = os.getenv("OUTBOUND_PROXY", os.getenv("HTTPS_PROXY", os.getenv("HTTP_PROXY", ""))).strip()
    return {"proxy": proxy} if proxy else {}


GEMINI_FALLBACK_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3-flash-preview",
    "gemini-3.1-flash-lite",
]


async def analyze_tweet_with_gemini(tweet_text: str, author_name: str, author_title: str) -> Optional[Dict[str, Any]]:
    """Calls Google Gemini REST API with automatic fallback across available Flash models."""
    if not GEMINI_API_KEY or GEMINI_API_KEY.startswith("your_"):
        return None

    candidates_models: List[str] = []
    primary = (LLM_MODEL or "gemini-3.5-flash-lite").strip()
    if primary:
        candidates_models.append(primary)
    for m in GEMINI_FALLBACK_MODELS:
        if m not in candidates_models:
            candidates_models.append(m)

    payload = {
        "system_instruction": {"parts": [{"text": ANALYSIS_SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": _build_user_prompt(tweet_text, author_name, author_title)}]}],
        "generationConfig": {
            "temperature": 0.3,
            "responseMimeType": "application/json",
        },
    }
    headers = {"x-goog-api-key": GEMINI_API_KEY.strip(), "Content-Type": "application/json"}
    last_error: Optional[Exception] = None

    async with httpx.AsyncClient(timeout=35.0, **_proxy_kwargs()) as client:
        for model in candidates_models:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            try:
                resp = await client.post(url, json=payload, headers=headers)
                if resp.status_code in (404, 429, 503):
                    last_error = httpx.HTTPStatusError(
                        f"HTTP {resp.status_code} on {model}", request=resp.request, response=resp
                    )
                    continue
                resp.raise_for_status()
                data = resp.json()
                candidates = data.get("candidates") or []
                if not candidates:
                    continue
                parts = (candidates[0].get("content") or {}).get("parts") or []
                raw_text = "".join(str(p.get("text") or "") for p in parts)
                parsed = _parse_json_object(raw_text)
                if parsed:
                    parsed["_model_used"] = model
                    return parsed
            except Exception as e:
                last_error = e
                continue

    if last_error:
        raise last_error
    return None


async def analyze_tweet_with_openai_compatible(
    tweet_text: str, author_name: str, author_title: str
) -> Optional[Dict[str, Any]]:
    """Calls any OpenAI-compatible Chat Completions endpoint."""
    if not OPENAI_COMPATIBLE_BASE_URL or not OPENAI_COMPATIBLE_API_KEY or OPENAI_COMPATIBLE_API_KEY.startswith("your_"):
        return None

    url = f"{OPENAI_COMPATIBLE_BASE_URL.rstrip('/')}/chat/completions"
    payload = {
        "model": OPENAI_COMPATIBLE_MODEL or LLM_MODEL or "gpt-4o-mini",
        "messages": [
            {"role": "system", "content": ANALYSIS_SYSTEM_PROMPT},
            {"role": "user", "content": _build_user_prompt(tweet_text, author_name, author_title)},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.3,
    }
    headers = {"Authorization": f"Bearer {OPENAI_COMPATIBLE_API_KEY}"}
    async with httpx.AsyncClient(timeout=35.0, **_proxy_kwargs()) as client:
        resp = await client.post(url, json=payload, headers=headers)
        resp.raise_for_status()
        raw_text = resp.json()["choices"][0]["message"]["content"]
        return _parse_json_object(raw_text)


async def analyze_tweet_with_deepseek(tweet_text: str, author_name: str, author_title: str) -> Optional[Dict[str, Any]]:
    """Calls DeepSeek Chat Completions API."""
    if not DEEPSEEK_API_KEY or DEEPSEEK_API_KEY.startswith("your_"):
        return None

    url = "https://api.deepseek.com/chat/completions"
    payload = {
        "model": DEEPSEEK_MODEL or "deepseek-chat",
        "messages": [
            {"role": "system", "content": ANALYSIS_SYSTEM_PROMPT},
            {"role": "user", "content": _build_user_prompt(tweet_text, author_name, author_title)},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.3,
    }
    headers = {"Authorization": f"Bearer {DEEPSEEK_API_KEY}"}
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(url, json=payload, headers=headers)
        resp.raise_for_status()
        raw_text = resp.json()["choices"][0]["message"]["content"]
        return _parse_json_object(raw_text)


async def analyze_tweet_with_ollama(tweet_text: str, author_name: str, author_title: str) -> Optional[Dict[str, Any]]:
    """Calls local Ollama /api/chat endpoint (free offline engine)."""
    if not OLLAMA_MODEL:
        return None

    url = f"{OLLAMA_URL.rstrip('/')}/api/chat"
    payload = {
        "model": OLLAMA_MODEL,
        "format": "json",
        "stream": False,
        "messages": [
            {"role": "system", "content": ANALYSIS_SYSTEM_PROMPT},
            {"role": "user", "content": _build_user_prompt(tweet_text, author_name, author_title)},
        ],
    }
    async with httpx.AsyncClient(timeout=90.0) as client:
        resp = await client.post(url, json=payload)
        resp.raise_for_status()
        raw_text = (resp.json().get("message") or {}).get("content", "")
        return _parse_json_object(raw_text)


async def analyze_tweet_with_agy(tweet_text: str, author_name: str, author_title: str) -> Optional[Dict[str, Any]]:
    """Optional local CLI bridge; only runs if AGY_CLI_PATH is explicitly configured."""
    if not AGY_CLI_PATH or not os.path.exists(AGY_CLI_PATH):
        return None

    AGY_WORKSPACE.mkdir(parents=True, exist_ok=True)
    prompt = f"{ANALYSIS_SYSTEM_PROMPT}\n\n{_build_user_prompt(tweet_text, author_name, author_title)}"
    env = os.environ.copy()
    env.pop("GEMINI_API_KEY", None)
    env.pop("GOOGLE_API_KEY", None)
    cmd = [
        AGY_CLI_PATH,
        "-p", prompt,
        "--output-format", "json",
        "--json-schema", json.dumps(ANALYSIS_SCHEMA, separators=(",", ":")),
        "--sandbox",
        "--disable-slash-commands",
    ]
    loop = asyncio.get_running_loop()
    proc = await loop.run_in_executor(
        None,
        lambda: subprocess.run(cmd, cwd=str(AGY_WORKSPACE), env=env, capture_output=True, text=True, timeout=90),
    )
    if proc.returncode != 0:
        return None
    envelope = json.loads(proc.stdout)
    resp_content = envelope.get("response", "")
    if isinstance(resp_content, dict):
        return resp_content
    return _parse_json_object(str(resp_content))


def _provider_order() -> List[str]:
    preferred = (LLM_PROVIDER or "gemini").strip().lower()
    all_providers = ["gemini", "openai_compatible", "deepseek", "ollama", "agy"]
    order = []
    if preferred in all_providers:
        order.append(preferred)
    for p in all_providers:
        if p not in order:
            order.append(p)
    return order


async def analyze_tweet(tweet_text: str, author_name: str, author_title: str) -> Dict[str, Any]:
    """
    Main entry point for tweet analysis.
    1. Runs political safety gate.
    2. Tries configured LLM providers in priority order (Gemini / OpenAI-compatible / DeepSeek / Ollama / optional CLI).
    3. Explicitly labels analysis_source so fallback is never mistaken for real LLM output.
    """
    is_safe, reason = check_political_safety(tweet_text)
    if not is_safe:
        return {
            "douyin_hook_title": "",
            "clean_translation": "",
            "detailed_explanation": [],
            "detailed_analysis": "",
            "safety_passed": False,
            "safety_reason": f"前置拦截: {reason}",
            "analysis_source": "safety_gate",
        }

    handlers = {
        "gemini": analyze_tweet_with_gemini,
        "openai_compatible": analyze_tweet_with_openai_compatible,
        "deepseek": analyze_tweet_with_deepseek,
        "ollama": analyze_tweet_with_ollama,
        "agy": analyze_tweet_with_agy,
    }

    result = None
    used_source = "template_fallback"
    errors: List[str] = []

    for name in _provider_order():
        fn = handlers[name]
        try:
            candidate = await fn(tweet_text, author_name, author_title)
            if candidate and candidate.get("clean_translation"):
                result = candidate
                model_used = candidate.pop("_model_used", "")
                used_source = f"{name}:{model_used}" if model_used else name
                break
        except Exception as e:
            err_msg = f"{name}: {type(e).__name__}({str(e)[:120]})"
            errors.append(err_msg)
            print(f"[Warning] {err_msg}")

    if not result:
        result = {
            "douyin_hook_title": f"{author_name} 最新观点速览",
            "clean_translation": f"【未配置可用模型，保留原文待编辑】{tweet_text}",
            "detailed_explanation": [
                "当前未检测到可用大模型 API 额度，已自动保留原文供工作台手动微调。",
                "在 .env 配置 GEMINI_API_KEY、DeepSeek、OpenAI 兼容接口或本地 Ollama 即可自动精翻。"
            ],
            "detailed_analysis": "",
            "safety_passed": True,
            "safety_reason": "通过（模板兜底模式）",
            "fallback_warning": "未命中可用大模型接口: " + ("; ".join(errors) if errors else "未配置 API Key"),
        }

    # 合规性清洗 (过滤极限词和抖音敏感词)
    if result.get("douyin_hook_title"):
        result["douyin_hook_title"] = sanitize_for_douyin(str(result["douyin_hook_title"]))[0]
    if result.get("clean_translation"):
        result["clean_translation"] = sanitize_for_douyin(str(result["clean_translation"]))[0]
    if isinstance(result.get("detailed_explanation"), list):
        result["detailed_explanation"] = [
            sanitize_for_douyin(str(b))[0] for b in result["detailed_explanation"] if str(b).strip()
        ]
    else:
        result["detailed_explanation"] = []
    if result.get("detailed_analysis"):
        result["detailed_analysis"] = sanitize_for_douyin(str(result["detailed_analysis"]))[0]

    result["analysis_source"] = used_source
    result["key_bullets"] = result.get("detailed_explanation", [])
    result["is_long_tweet"] = True

    return result


if __name__ == "__main__":
    test_text = "We are entering an era where model compute is no longer the sole bottleneck. The real frontier is data efficiency, iterative reasoning depth, and agentic workflows."
    res = asyncio.run(analyze_tweet(test_text, "Sam Altman", "OpenAI CEO"))
    print(json.dumps(res, ensure_ascii=False, indent=2))

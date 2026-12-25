"""
FastAPI Web Server for AI Pulse Douyin - V0.1 Creator Workbench.
"""
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
from pathlib import Path
import json
import time
import os

from config import MONITORED_AUTHORS, OUTPUT_DIR, DATA_DIR
from db import init_db, get_connection, save_tweet_record
from compliance import check_political_safety, sanitize_for_douyin
from analyzer import analyze_tweet
from renderer import render_tweet_cards
from fetcher import fetch_tweet_by_url

app = FastAPI(title="AI Pulse Douyin Workbench")

# Ensure DB initialized
init_db()

# Models
class FetchUrlRequest(BaseModel):
    url: str

class IngestRequest(BaseModel):
    author_id: str
    text: str
    published_exact_time: Optional[str] = ""
    author_title: Optional[str] = ""
    author_name: Optional[str] = ""
    author_handle: Optional[str] = ""
    author_avatar: Optional[str] = ""
    tweet_url: Optional[str] = ""
    stats: Optional[Dict[str, str]] = None

class RerenderRequest(BaseModel):
    tweet_id: str
    author_id: str
    author_title: Optional[str] = ""
    original_text: Optional[str] = ""
    published_exact_time: Optional[str] = ""
    is_long_tweet: bool = False
    clean_translation: str = ""
    key_bullets: List[str] = []
    douyin_hook_title: Optional[str] = ""
    detailed_analysis: Optional[str] = ""
    # Legacy fields
    hook_title: Optional[str] = ""
    key_insights: Optional[List[str]] = []
    industry_impact: Optional[str] = ""
    golden_takeaway: Optional[str] = ""
    douyin_discussion_prompt: Optional[str] = ""

class CheckTextRequest(BaseModel):
    text: str

def get_author_by_id(author_id: str) -> Dict[str, Any]:
    author_id_lower = author_id.lower().strip()
    for a in MONITORED_AUTHORS:
        if a["id"].lower() == author_id_lower or a["handle"].lower().lstrip("@") == author_id_lower:
            return a
    return {
        "id": author_id_lower,
        "name": author_id,
        "title": "全球科技领袖",
        "handle": f"@{author_id_lower}",
        "avatar_url": f"https://ui-avatars.com/api/?name={author_id}&background=6366f1&color=fff&size=200"
    }

# API Endpoints
@app.get("/api/authors")
def list_authors():
    return MONITORED_AUTHORS

@app.get("/api/tweets")
def list_tweets():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM tweets
        ORDER BY created_at DESC
    """)
    rows = [dict(r) for r in cursor.fetchall()]
    conn.close()

    results = []
    for r in rows:
        out_dir = r.get("output_dir")
        data_json_path = Path(out_dir) / "data.json" if out_dir else None
        
        item = {
            "tweet_id": r["tweet_id"],
            "author_id": r["author_id"],
            "author_name": r["author_name"],
            "raw_text": r["raw_text"],
            "status": r["status"],
            "importance_score": r["importance_score"],
            "safety_reason": r.get("safety_reason", ""),
            "created_at": r["created_at"],
            "output_dir": r.get("output_dir", ""),
            "hook_title": r.get("douyin_hook_title", ""),
            "clean_translation": r.get("clean_translation", ""),
            "images": []
        }

        if out_dir and Path(out_dir).exists():
            card_file = Path(out_dir) / "01_card.png"
            if card_file.exists():
                item["images"] = [f"/output/{Path(out_dir).name}/01_card.png"]

        if data_json_path and data_json_path.exists():
            try:
                meta = json.loads(data_json_path.read_text(encoding="utf-8"))
                item["meta"] = meta
                card_img = meta.get("card_image")
                if card_img and Path(card_img).exists():
                    item["images"] = [f"/output/{Path(card_img).parent.name}/{Path(card_img).name}"]
                elif meta.get("images"):
                    rel_images = []
                    for p in meta.get("images", []):
                        rel_images.append(f"/output/{Path(p).parent.name}/{Path(p).name}")
                    item["images"] = rel_images
            except Exception:
                pass
        
        results.append(item)

    return results

@app.get("/api/tweet/{tweet_id}")
def get_tweet(tweet_id: str):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM tweets WHERE tweet_id = ?", (tweet_id,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        raise HTTPException(status_code=404, detail="Tweet not found")

    r = dict(row)
    out_dir = r.get("output_dir")
    data_json_path = Path(out_dir) / "data.json" if out_dir else None
    meta = None
    images = []

    if out_dir and Path(out_dir).exists():
        card_file = Path(out_dir) / "01_card.png"
        if card_file.exists():
            images = [f"/output/{Path(out_dir).name}/01_card.png"]

    if data_json_path and data_json_path.exists():
        try:
            meta = json.loads(data_json_path.read_text(encoding="utf-8"))
            card_img = meta.get("card_image")
            if card_img and Path(card_img).exists():
                images = [f"/output/{Path(card_img).parent.name}/{Path(card_img).name}"]
            elif meta.get("images"):
                images = [f"/output/{Path(p).parent.name}/{Path(p).name}" for p in meta.get("images", [])]
        except Exception:
            pass

    return {
        "tweet": r,
        "meta": meta,
        "images": images
    }

@app.post("/api/check_compliance")
def check_compliance(req: CheckTextRequest):
    safe, reason = check_political_safety(req.text)
    sanitized, replacements = sanitize_for_douyin(req.text)
    return {
        "safe": safe,
        "reason": reason,
        "sanitized": sanitized,
        "replacements": replacements
    }

@app.post("/api/fetch_url")
async def api_fetch_url(req: FetchUrlRequest):
    try:
        tw = await fetch_tweet_by_url(req.url)
        return {"success": True, "tweet": tw}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"抓取链接失败: {e}")

@app.post("/api/ingest")
async def ingest_tweet(req: IngestRequest):
    author = get_author_by_id(req.author_id)
    post_id = f"{author['id']}_{int(time.time())}"
    raw_text = req.text.strip()

    if not raw_text:
        raise HTTPException(status_code=400, detail="推文内容不能为空")

    # 1. 前置政治安全审查
    is_safe, safety_reason = check_political_safety(raw_text)
    if not is_safe:
        save_tweet_record(
            tweet_id=post_id,
            author_id=author["id"],
            author_name=author["name"],
            raw_text=raw_text,
            status="BLOCKED_SAFETY",
            safety_reason=safety_reason
        )
        raise HTTPException(status_code=400, detail=f"安全拦截: {safety_reason}")

    # 2. 大模型提炼
    analysis = await analyze_tweet(
        tweet_text=raw_text,
        author_name=author["name"],
        author_title=author["title"]
    )

    if not analysis.get("safety_passed", True):
        save_tweet_record(
            tweet_id=post_id,
            author_id=author["id"],
            author_name=author["name"],
            raw_text=raw_text,
            status="BLOCKED_SAFETY",
            safety_reason=analysis.get("safety_reason", "未通过平台安全审核")
        )
        raise HTTPException(status_code=400, detail=analysis.get("safety_reason", "未通过平台安全审核"))

    # 3. 渲染出图
    save_dir = OUTPUT_DIR / post_id
    save_dir.mkdir(parents=True, exist_ok=True)

    exact_time = req.published_exact_time or time.strftime("%Y年%m月%d日 %H:%M", time.localtime())

    author_info = {
        "id": author["id"],
        "name": (req.author_name or author["name"]).strip(),
        "title": (req.author_title or author["title"]).strip(),
        "handle": (req.author_handle or author["handle"]).strip(),
        "avatar_url": (req.author_avatar or author["avatar_url"]).strip()
    }

    image_paths = await render_tweet_cards(
        author_info=author_info,
        analysis=analysis,
        original_tweet={
            "id": post_id,
            "text": raw_text,
            "published_exact_time": exact_time,
            "tweet_url": req.tweet_url or "",
            "stats": req.stats or {},
        },
        custom_output_dir=save_dir
    )

    # 4. 生成文案包 (译文 + 深度解读，不露 AI 痕迹，删除营销号套话)
    detailed_text = analysis.get("detailed_analysis", "").strip()
    if not detailed_text:
        bullets = analysis.get("detailed_explanation") or analysis.get("key_bullets", [])
        if bullets:
            detailed_text = "\n".join([f"0{i+1} {b}" for i, b in enumerate(bullets)])

    analysis_section = f"\n【解读】\n{detailed_text}\n" if detailed_text else ""
    hashtags = f"#{author['name'].replace(' ', '')} #人工智能 #大模型 #科技前沿"
    clean_hook = str(analysis.get('douyin_hook_title', '')).strip("【】[] ")
    post_caption = f"""📌【{clean_hook}】

【译文】
{analysis.get('clean_translation', '')}
{analysis_section}
{hashtags}
""".strip() + "\n"
    (save_dir / "douyin_post.txt").write_text(post_caption, encoding="utf-8")
    (save_dir / "data.json").write_text(json.dumps({
        "author": author_info,
        "analysis": analysis,
        "tweet": {
            "tweet_id": post_id,
            "author_id": author["id"],
            "author_name": author_info["name"],
            "raw_text": raw_text,
            "published_exact_time": exact_time,
            "tweet_url": req.tweet_url or "",
            "stats": req.stats or {},
        },
        "images": [str(p) for p in image_paths]
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    # 5. 保存数据库
    save_tweet_record(
        tweet_id=post_id,
        author_id=author["id"],
        author_name=author["name"],
        raw_text=raw_text,
        status="PROCESSED",
        importance_score=analysis.get("importance_score", 5),
        douyin_hook_title=analysis.get("douyin_hook_title", ""),
        clean_translation=analysis.get("clean_translation", ""),
        output_dir=str(save_dir)
    )

    web_images = [f"/output/{post_id}/{Path(p).name}" for p in image_paths]

    return {
        "success": True,
        "tweet_id": post_id,
        "author_name": author["name"],
        "hook_title": analysis.get("douyin_hook_title", ""),
        "images": web_images,
        "meta": {
            "author": author_info,
            "analysis": analysis,
            "tweet": {
                "tweet_id": post_id,
                "author_id": author["id"],
                "author_name": author["name"],
                "raw_text": raw_text,
                "published_exact_time": exact_time
            },
            "images": [str(p) for p in image_paths]
        }
    }

@app.post("/api/rerender")
async def rerender_post(req: RerenderRequest):
    tweet_id = req.tweet_id
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM tweets WHERE tweet_id = ?", (tweet_id,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        raise HTTPException(status_code=404, detail="记录不存在")

    r = dict(row)
    author = get_author_by_id(req.author_id or r["author_id"])
    out_dir = Path(r.get("output_dir", str(OUTPUT_DIR / tweet_id)))
    out_dir.mkdir(parents=True, exist_ok=True)

    # 合规清洗文本与提取字段
    raw_title = req.douyin_hook_title or req.hook_title or ""
    cleaned_title, _ = sanitize_for_douyin(raw_title)
    cleaned_trans, _ = sanitize_for_douyin(req.clean_translation)
    cleaned_bullets = [sanitize_for_douyin(b)[0] for b in req.key_bullets if b and b.strip()]

    orig_text = (req.original_text or r["raw_text"]).strip()
    exact_time = req.published_exact_time or time.strftime("%Y年%m月%d日 %H:%M", time.localtime())

    author_info = {
        "id": author["id"],
        "name": author["name"],
        "title": (req.author_title or author["title"]).strip(),
        "handle": author["handle"],
        "avatar_url": author["avatar_url"]
    }

    cleaned_analysis_text = (req.detailed_analysis or "").strip()
    if cleaned_analysis_text:
        cleaned_analysis_text, _ = sanitize_for_douyin(cleaned_analysis_text)

    updated_analysis = {
        "is_long_tweet": req.is_long_tweet,
        "douyin_hook_title": cleaned_title,
        "clean_translation": cleaned_trans,
        "detailed_explanation": cleaned_bullets,
        "detailed_analysis": cleaned_analysis_text,
        "key_bullets": cleaned_bullets,
        "importance_score": r.get("importance_score", 5),
        "safety_passed": True
    }

    existing_stats = {}
    existing_url = ""
    existing_data_json = out_dir / "data.json"
    if existing_data_json.exists():
        try:
            old_meta = json.loads(existing_data_json.read_text(encoding="utf-8"))
            existing_stats = (old_meta.get("tweet") or {}).get("stats") or {}
            existing_url = (old_meta.get("tweet") or {}).get("tweet_url") or ""
        except Exception:
            pass

    # 执行重新渲染
    start_time = time.time()
    image_paths = await render_tweet_cards(
        author_info=author_info,
        analysis=updated_analysis,
        original_tweet={
            "id": tweet_id,
            "text": orig_text,
            "published_exact_time": exact_time,
            "tweet_url": existing_url,
            "stats": existing_stats,
        },
        custom_output_dir=out_dir
    )
    elapsed = round(time.time() - start_time, 2)

    # 更新文本包与元数据 (译文 + 深度解读，不露 AI 痕迹，删除营销号套话)
    detailed_text = cleaned_analysis_text
    if not detailed_text and cleaned_bullets:
        detailed_text = "\n".join([f"0{i+1} {b}" for i, b in enumerate(cleaned_bullets)])

    analysis_section = f"\n【解读】\n{detailed_text}\n" if detailed_text else ""
    hashtags = f"#{author['name'].replace(' ', '')} #人工智能 #大模型 #科技前沿"
    clean_title_clean = cleaned_title.strip("【】[] ")
    post_caption = f"""📌【{clean_title_clean}】

【译文】
{cleaned_trans}
{analysis_section}
{hashtags}
""".strip() + "\n"
    (out_dir / "douyin_post.txt").write_text(post_caption, encoding="utf-8")
    (out_dir / "data.json").write_text(json.dumps({
        "author": author_info,
        "analysis": updated_analysis,
        "tweet": {
            "tweet_id": tweet_id,
            "author_id": author["id"],
            "author_name": author_info["name"],
            "raw_text": orig_text,
            "published_exact_time": exact_time,
            "tweet_url": existing_url,
            "stats": existing_stats,
        },
        "images": [str(p) for p in image_paths]
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    # 更新数据库
    save_tweet_record(
        tweet_id=tweet_id,
        author_id=author["id"],
        author_name=author["name"],
        raw_text=orig_text,
        status="PROCESSED",
        importance_score=r.get("importance_score", 5),
        douyin_hook_title=cleaned_title,
        clean_translation=cleaned_trans,
        output_dir=str(out_dir)
    )

    # 加上时间戳避免浏览器图片缓存
    cache_buster = int(time.time())
    web_images = [f"/output/{out_dir.name}/{Path(p).name}?v={cache_buster}" for p in image_paths]

    return {
        "success": True,
        "elapsed": elapsed,
        "images": web_images,
        "caption": post_caption,
        "analysis": updated_analysis
    }

@app.post("/api/pipeline/run")
async def trigger_pipeline():
    from main import run_pipeline_cycle
    count = await run_pipeline_cycle(max_items=3, allow_curated=True)
    return {"status": "ok", "processed_count": count}

class DouyinPublishRequest(BaseModel):
    tweet_id: str
    mode: str = "draft"  # "draft" or "publish"
    ignore_rate_limit: bool = False

_douyin_login_cache = {
    "checked_at": 0.0,
    "logged_in": False,
    "user_name": "仅本地素材模式（手动复制发布）"
}

@app.get("/api/douyin/status")
async def get_douyin_status():
    from db import get_douyin_publish_stats_today
    stats = get_douyin_publish_stats_today()
    return {
        "stats": stats,
        "logged_in": _douyin_login_cache["logged_in"],
        "user_name": _douyin_login_cache["user_name"]
    }

@app.post("/api/douyin/check_login")
async def trigger_check_login(force: bool = False):
    global _douyin_login_cache
    if not force and (time.time() - _douyin_login_cache["checked_at"] < 300):
        return {
            "logged_in": _douyin_login_cache["logged_in"],
            "message": _douyin_login_cache["user_name"]
        }

    try:
        from publisher import check_login_status
        logged_in, msg = await check_login_status()
    except ImportError:
        logged_in, msg = False, "公开版未内置自动发布模块，请使用一键复制文案与成图手动发布"
    _douyin_login_cache["checked_at"] = time.time()
    _douyin_login_cache["logged_in"] = logged_in
    _douyin_login_cache["user_name"] = msg if logged_in else "未登录"
    return {"logged_in": logged_in, "message": msg}

@app.post("/api/douyin/publish")
async def api_publish_douyin(req: DouyinPublishRequest):
    try:
        from publisher import publish_tweet_package
    except ImportError:
        raise HTTPException(status_code=501, detail="公开版未内置平台自动发布脚本，请下载成图并复制文案手动发布")
    tweet_id = req.tweet_id
    
    target_dir = OUTPUT_DIR / tweet_id
    if not target_dir.exists():
        candidates = list(OUTPUT_DIR.glob(f"*{tweet_id}*"))
        if candidates:
            target_dir = candidates[0]
        else:
            raise HTTPException(status_code=404, detail=f"找不到素材包目录: {tweet_id}")

    card_img = target_dir / "01_card.png"
    post_txt = target_dir / "douyin_post.txt"
    data_json = target_dir / "data.json"

    if not card_img.exists() or not post_txt.exists():
        raise HTTPException(status_code=400, detail="素材包缺少 01_card.png 或 douyin_post.txt")

    caption_content = post_txt.read_text(encoding="utf-8")
    title_text = "海外科技前沿一手内参"
    if data_json.exists():
        try:
            meta = json.loads(data_json.read_text(encoding="utf-8"))
            title_text = meta.get("analysis", {}).get("douyin_hook_title") or meta.get("hook_title", title_text)
        except Exception:
            pass

    res = await publish_tweet_package(
        tweet_id=tweet_id,
        title=title_text,
        caption=caption_content,
        card_image_path=card_img,
        mode=req.mode,
        ignore_rate_limit=req.ignore_rate_limit
    )

    if not res.get("success"):
        raise HTTPException(status_code=400, detail=res.get("error", "发布失败"))

    return res

# Static file serving
app.mount("/output", StaticFiles(directory=str(OUTPUT_DIR)), name="output")
app.mount("/static", StaticFiles(directory=str(Path(__file__).parent / "static")), name="static")

@app.get("/")
def serve_index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")

if __name__ == "__main__":
    import uvicorn
    print("🚀 启动 AI Pulse Douyin 创作者工作台: http://127.0.0.1:8501")
    uvicorn.run("web_server:app", host="127.0.0.1", port=8501, reload=True)

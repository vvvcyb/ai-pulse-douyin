"""
SQLite Database Layer for tweet deduplication and post tracking.
"""
import sqlite3
from pathlib import Path
from typing import Optional, Dict, Any, List
import json
import time

from config import DB_PATH

def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initialize tables for tweets and generated Douyin posts."""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS tweets (
        tweet_id TEXT PRIMARY KEY,
        author_id TEXT NOT NULL,
        author_name TEXT NOT NULL,
        raw_text TEXT NOT NULL,
        tweet_url TEXT,
        published_at INTEGER,
        status TEXT NOT NULL, -- 'PENDING', 'PROCESSED', 'BLOCKED_SAFETY', 'IGNORED_LOW_SCORE'
        safety_reason TEXT,
        importance_score INTEGER DEFAULT 0,
        douyin_hook_title TEXT,
        clean_translation TEXT,
        output_dir TEXT,
        douyin_status TEXT DEFAULT 'UNPUBLISHED', -- 'UNPUBLISHED', 'DRAFTED', 'PUBLISHED', 'FAILED'
        douyin_published_at INTEGER DEFAULT 0,
        created_at INTEGER NOT NULL,
        updated_at INTEGER NOT NULL
    );
    """)

    # Alter table if existing database lacks douyin_status columns
    try:
        cursor.execute("ALTER TABLE tweets ADD COLUMN douyin_status TEXT DEFAULT 'UNPUBLISHED'")
    except Exception:
        pass
    try:
        cursor.execute("ALTER TABLE tweets ADD COLUMN douyin_published_at INTEGER DEFAULT 0")
    except Exception:
        pass

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS douyin_publishes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tweet_id TEXT NOT NULL,
        mode TEXT NOT NULL, -- 'DRAFT' or 'PUBLISH'
        status TEXT NOT NULL, -- 'SUCCESS' or 'FAILED'
        title TEXT NOT NULL,
        caption TEXT,
        card_path TEXT,
        error_message TEXT,
        published_at INTEGER NOT NULL
    );
    """)

    cursor.execute("""
    CREATE INDEX IF NOT EXISTS idx_tweets_author ON tweets(author_id);
    """)
    cursor.execute("""
    CREATE INDEX IF NOT EXISTS idx_tweets_status ON tweets(status);
    """)
    cursor.execute("""
    CREATE INDEX IF NOT EXISTS idx_douyin_pub_tweet ON douyin_publishes(tweet_id);
    """)
    cursor.execute("""
    CREATE INDEX IF NOT EXISTS idx_douyin_pub_time ON douyin_publishes(published_at);
    """)

    conn.commit()
    conn.close()

def is_tweet_processed(tweet_id: str) -> bool:
    """Check if tweet was already fetched and handled."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT 1 FROM tweets WHERE tweet_id = ?", (tweet_id,))
    row = cursor.fetchone()
    conn.close()
    return row is not None

def save_tweet_record(
    tweet_id: str,
    author_id: str,
    author_name: str,
    raw_text: str,
    status: str,
    tweet_url: str = "",
    published_at: int = 0,
    safety_reason: str = "",
    importance_score: int = 0,
    douyin_hook_title: str = "",
    clean_translation: str = "",
    output_dir: str = ""
):
    """Insert or update tweet processing record."""
    now = int(time.time())
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
    INSERT INTO tweets (
        tweet_id, author_id, author_name, raw_text, tweet_url, published_at,
        status, safety_reason, importance_score, douyin_hook_title,
        clean_translation, output_dir, created_at, updated_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT(tweet_id) DO UPDATE SET
        status = excluded.status,
        safety_reason = excluded.safety_reason,
        importance_score = excluded.importance_score,
        douyin_hook_title = excluded.douyin_hook_title,
        clean_translation = excluded.clean_translation,
        output_dir = excluded.output_dir,
        updated_at = excluded.updated_at
    """, (
        tweet_id, author_id, author_name, raw_text, tweet_url, published_at,
        status, safety_reason, importance_score, douyin_hook_title,
        clean_translation, output_dir, now, now
    ))

    conn.commit()
    conn.close()

def get_recent_posts(limit: int = 20) -> List[Dict[str, Any]]:
    """Get recent successfully processed Douyin posts."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT * FROM tweets
    WHERE status = 'PROCESSED'
    ORDER BY created_at DESC
    LIMIT ?
    """, (limit,))
    rows = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return rows

def record_douyin_publish(
    tweet_id: str,
    mode: str,
    status: str,
    title: str,
    caption: str = "",
    card_path: str = "",
    error_message: str = ""
):
    """Records a Douyin publish/draft attempt and updates tweets table."""
    now = int(time.time())
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
    INSERT INTO douyin_publishes (
        tweet_id, mode, status, title, caption, card_path, error_message, published_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (tweet_id, mode, status, title, caption, card_path, error_message, now))

    new_status = "PUBLISHED" if (status == "SUCCESS" and mode == "PUBLISH") else ("DRAFTED" if status == "SUCCESS" else "FAILED")
    cursor.execute("""
    UPDATE tweets SET
        douyin_status = ?,
        douyin_published_at = ?,
        updated_at = ?
    WHERE tweet_id = ?
    """, (new_status, now, now, tweet_id))

    conn.commit()
    conn.close()

def get_douyin_publish_stats_today() -> Dict[str, Any]:
    """
    Calculates Douyin publishing rate limits for today.
    Enforces MAX_DAILY_PUBLISH_COUNT and MIN_PUBLISH_INTERVAL_HOURS.
    """
    from config import MAX_DAILY_PUBLISH_COUNT, MIN_PUBLISH_INTERVAL_HOURS
    now = time.time()
    
    local_time = time.localtime(now)
    start_of_day = int(time.mktime((local_time.tm_year, local_time.tm_mon, local_time.tm_mday, 0, 0, 0, 0, 0, -1)))

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
    SELECT COUNT(*) as cnt FROM douyin_publishes
    WHERE status = 'SUCCESS' AND mode = 'PUBLISH' AND published_at >= ?
    """, (start_of_day,))
    published_today = cursor.fetchone()["cnt"]

    cursor.execute("""
    SELECT published_at FROM douyin_publishes
    WHERE status = 'SUCCESS' AND mode = 'PUBLISH'
    ORDER BY published_at DESC LIMIT 1
    """)
    last_row = cursor.fetchone()
    last_published_at = last_row["published_at"] if last_row else 0
    conn.close()

    remaining_quota = max(0, MAX_DAILY_PUBLISH_COUNT - published_today)
    min_interval_seconds = int(MIN_PUBLISH_INTERVAL_HOURS * 3600)
    time_since_last = int(now - last_published_at) if last_published_at > 0 else 999999
    
    can_publish = (remaining_quota > 0) and (time_since_last >= min_interval_seconds)
    next_wait_seconds = max(0, min_interval_seconds - time_since_last) if (remaining_quota > 0 and time_since_last < min_interval_seconds) else 0

    return {
        "published_today": published_today,
        "max_daily_quota": MAX_DAILY_PUBLISH_COUNT,
        "remaining_quota": remaining_quota,
        "last_published_at": last_published_at,
        "can_publish_now": can_publish,
        "next_available_in_seconds": next_wait_seconds,
        "min_interval_hours": MIN_PUBLISH_INTERVAL_HOURS
    }

if __name__ == "__main__":
    init_db()
    print("Database initialized successfully at:", DB_PATH)
    stats = get_douyin_publish_stats_today()
    print("Today's Douyin publish stats:", stats)


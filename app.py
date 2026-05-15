from __future__ import annotations

import base64
import json
import os
import secrets
import uuid
from contextlib import contextmanager
from datetime import datetime
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import psycopg
from psycopg.rows import dict_row


BASE_DIR = Path(__file__).resolve().parent
INDEX_PATH = BASE_DIR / "index.html"
MANIFEST_PATH = BASE_DIR / "manifest.webmanifest"
SW_PATH = BASE_DIR / "sw.js"
ICON_PATH = BASE_DIR / "icon.svg"
PHOTOS_DIR = BASE_DIR / "photos"
PHOTOS_DIR.mkdir(exist_ok=True)

DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
PG_DATABASE = os.environ.get("REL_APP_PG_DB", "relationship_app").strip()
APP_PASSWORD = ""
SESSION_TOKEN = secrets.token_urlsafe(24) if APP_PASSWORD else ""
APP_HOST = os.environ.get("REL_APP_HOST", "0.0.0.0")
APP_PORT = int(os.environ.get("PORT") or os.environ.get("REL_APP_PORT", "8050"))

SECTIONS = {
    "weekly": {
        "table": "weekly_checkins",
        "fields": [
            "week_of",
            "j_best_part",
            "a_best_part",
            "j_hard_part",
            "a_hard_part",
            "j_appreciation",
            "a_appreciation",
            "j_support_next_week",
            "a_support_next_week",
            "shared_notes",
        ],
        "required": {0: "Week Of is required"},
    },
    "intimacy": {
        "table": "intimacy_entries",
        "fields": [
            "category",
            "j_idea",
            "a_idea",
            "j_preference",
            "a_preference",
            "shared_notes",
            "last_updated",
            "heat_tier",
        ],
        "required": {},
    },
    "safe_drop": {
        "table": "safe_drops",
        "fields": [
            "created_by",
            "title",
            "message",
            "status",
            "reply_message",
            "replied_at",
        ],
        "required": {0: "Author is required", 1: "Title is required", 2: "Message is required"},
    },
    "gratitude": {
        "table": "gratitude_entries",
        "fields": [
            "from_person",
            "to_person",
            "message",
            "reaction",
            "reply",
        ],
        "required": {0: "From is required", 1: "To is required", 2: "Message is required"},
    },
    "monthly_radar": {
        "table": "monthly_radars",
        "fields": [
            "month_key",
            "person",
            "communication_score",
            "romance_score",
            "intimacy_score",
            "chores_score",
            "finances_score",
            "personal_happiness_score",
            "notes",
        ],
        "required": {0: "Month is required", 1: "Person is required"},
    },
    "desire_matcher": {
        "table": "desire_responses",
        "fields": [
            "category",
            "label",
            "description",
            "j_response",
            "a_response",
            "heat_tier",
        ],
        "required": {0: "Category is required", 1: "Label is required"},
    },
    "fantasy_vault": {
        "table": "fantasy_vault_entries",
        "fields": [
            "created_by",
            "title",
            "theme",
            "entry_text",
            "inspiration_link",
        ],
        "required": {0: "Author is required", 1: "Title is required", 3: "Entry text is required"},
    },
    "intimacy_log": {
        "table": "intimacy_log",
        "fields": [
            "log_date",
            "activity_type",
            "duration_minutes",
            "mood_before",
            "mood_after",
            "location",
            "notes",
            "logged_by",
            "shared",
        ],
        "required": {0: "Date is required", 1: "Activity type is required"},
    },
    "daily": {
        "table": "daily_feedback",
        "fields": [
            "entry_date",
            "j_mood",
            "a_mood",
            "shared_tone",
            "j_reflection",
            "a_reflection",
            "shared_pulse",
            "reaction",
            "acknowledged_at",
            "reply",
        ],
        "required": {0: "Date is required"},
    },
    "dates": {
        "table": "date_ideas",
        "fields": [
            "date_idea",
            "vibe",
            "planned_by",
            "status",
            "rating",
            "notes",
            "do_again",
        ],
        "required": {0: "Date idea is required"},
    },
    "future": {
        "table": "future_plans",
        "fields": [
            "plan_type",
            "topic_goal",
            "j_notes",
            "a_notes",
            "next_step",
            "status",
            "progress_notes",
        ],
        "required": {1: "Topic / Goal is required"},
    },
}


def db_dsn() -> str:
    return DATABASE_URL or f"dbname={PG_DATABASE}"


@contextmanager
def db_connection():
    with psycopg.connect(db_dsn(), row_factory=dict_row) as connection:
        yield connection


def init_db() -> None:
    with db_connection() as connection:
        with connection.cursor() as cursor:
            for statement in postgres_schema():
                cursor.execute(statement)
        connection.commit()


def postgres_schema() -> list[str]:
    return [
        """
        CREATE TABLE IF NOT EXISTS weekly_checkins (
            id SERIAL PRIMARY KEY,
            created_at TEXT NOT NULL,
            week_of TEXT NOT NULL,
            j_best_part TEXT NOT NULL,
            a_best_part TEXT NOT NULL,
            j_hard_part TEXT NOT NULL,
            a_hard_part TEXT NOT NULL,
            j_appreciation TEXT NOT NULL,
            a_appreciation TEXT NOT NULL,
            j_support_next_week TEXT NOT NULL,
            a_support_next_week TEXT NOT NULL,
            shared_notes TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS intimacy_entries (
            id SERIAL PRIMARY KEY,
            created_at TEXT NOT NULL,
            category TEXT NOT NULL,
            j_idea TEXT NOT NULL,
            a_idea TEXT NOT NULL,
            j_preference TEXT NOT NULL,
            a_preference TEXT NOT NULL,
            shared_notes TEXT NOT NULL,
            last_updated TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS safe_drops (
            id SERIAL PRIMARY KEY,
            created_at TEXT NOT NULL,
            created_by TEXT NOT NULL,
            title TEXT NOT NULL,
            message TEXT NOT NULL,
            status TEXT NOT NULL,
            reply_message TEXT NOT NULL,
            replied_at TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS gratitude_entries (
            id SERIAL PRIMARY KEY,
            created_at TEXT NOT NULL,
            from_person TEXT NOT NULL,
            to_person TEXT NOT NULL,
            message TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS monthly_radars (
            id SERIAL PRIMARY KEY,
            created_at TEXT NOT NULL,
            month_key TEXT NOT NULL,
            person TEXT NOT NULL,
            communication_score TEXT NOT NULL,
            romance_score TEXT NOT NULL,
            intimacy_score TEXT NOT NULL,
            chores_score TEXT NOT NULL,
            finances_score TEXT NOT NULL,
            personal_happiness_score TEXT NOT NULL,
            notes TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS desire_responses (
            id SERIAL PRIMARY KEY,
            created_at TEXT NOT NULL,
            category TEXT NOT NULL,
            label TEXT NOT NULL,
            description TEXT NOT NULL,
            j_response TEXT NOT NULL,
            a_response TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS fantasy_vault_entries (
            id SERIAL PRIMARY KEY,
            created_at TEXT NOT NULL,
            created_by TEXT NOT NULL,
            title TEXT NOT NULL,
            theme TEXT NOT NULL,
            entry_text TEXT NOT NULL,
            inspiration_link TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS daily_feedback (
            id SERIAL PRIMARY KEY,
            created_at TEXT NOT NULL,
            entry_date TEXT NOT NULL,
            j_mood TEXT NOT NULL DEFAULT '',
            a_mood TEXT NOT NULL DEFAULT '',
            shared_tone TEXT NOT NULL DEFAULT '',
            j_reflection TEXT NOT NULL,
            a_reflection TEXT NOT NULL,
            shared_pulse TEXT NOT NULL
        )
        """,
        "ALTER TABLE daily_feedback ADD COLUMN IF NOT EXISTS j_mood TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE daily_feedback ADD COLUMN IF NOT EXISTS a_mood TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE daily_feedback ADD COLUMN IF NOT EXISTS shared_tone TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE daily_feedback ADD COLUMN IF NOT EXISTS reaction TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE daily_feedback ADD COLUMN IF NOT EXISTS acknowledged_at TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE daily_feedback ADD COLUMN IF NOT EXISTS reply TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE gratitude_entries ADD COLUMN IF NOT EXISTS reaction TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE gratitude_entries ADD COLUMN IF NOT EXISTS reply TEXT NOT NULL DEFAULT ''",
        """
        CREATE TABLE IF NOT EXISTS date_ideas (
            id SERIAL PRIMARY KEY,
            created_at TEXT NOT NULL,
            date_idea TEXT NOT NULL,
            vibe TEXT NOT NULL,
            planned_by TEXT NOT NULL,
            status TEXT NOT NULL,
            rating TEXT NOT NULL,
            notes TEXT NOT NULL,
            do_again TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS future_plans (
            id SERIAL PRIMARY KEY,
            created_at TEXT NOT NULL,
            plan_type TEXT NOT NULL,
            topic_goal TEXT NOT NULL,
            j_notes TEXT NOT NULL,
            a_notes TEXT NOT NULL,
            next_step TEXT NOT NULL,
            status TEXT NOT NULL,
            progress_notes TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS game_rounds (
            id SERIAL PRIMARY KEY,
            created_at TEXT NOT NULL,
            game_type TEXT NOT NULL,
            mode TEXT NOT NULL,
            question TEXT NOT NULL,
            started_by TEXT NOT NULL,
            starter_answer TEXT NOT NULL DEFAULT '',
            partner_answer TEXT NOT NULL DEFAULT '',
            answered_at TEXT NOT NULL DEFAULT '',
            starter_reaction TEXT NOT NULL DEFAULT '',
            partner_reaction TEXT NOT NULL DEFAULT '',
            is_daily TEXT NOT NULL DEFAULT ''
        )
        """,
        "ALTER TABLE game_rounds ADD COLUMN IF NOT EXISTS starter_reaction TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE game_rounds ADD COLUMN IF NOT EXISTS partner_reaction TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE game_rounds ADD COLUMN IF NOT EXISTS is_daily TEXT NOT NULL DEFAULT ''",
        """
        CREATE TABLE IF NOT EXISTS love_letters (
            id SERIAL PRIMARY KEY,
            created_at TEXT NOT NULL,
            from_person TEXT NOT NULL,
            to_person TEXT NOT NULL,
            message TEXT NOT NULL,
            deliver_date TEXT NOT NULL,
            opened_at TEXT NOT NULL DEFAULT ''
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS mood_sync (
            id SERIAL PRIMARY KEY,
            created_at TEXT NOT NULL,
            sync_date TEXT NOT NULL,
            j_mood TEXT NOT NULL DEFAULT '',
            a_mood TEXT NOT NULL DEFAULT '',
            j_tapped_at TEXT NOT NULL DEFAULT '',
            a_tapped_at TEXT NOT NULL DEFAULT ''
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS compliment_jar (
            id SERIAL PRIMARY KEY,
            created_at TEXT NOT NULL,
            from_person TEXT NOT NULL,
            to_person TEXT NOT NULL,
            message TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS countdowns (
            id SERIAL PRIMARY KEY,
            created_at TEXT NOT NULL,
            title TEXT NOT NULL,
            emoji TEXT NOT NULL DEFAULT '🎉',
            target_date TEXT NOT NULL,
            created_by TEXT NOT NULL DEFAULT ''
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS chat_messages (
            id SERIAL PRIMARY KEY,
            created_at TEXT NOT NULL,
            from_person TEXT NOT NULL,
            message TEXT NOT NULL,
            read_at TEXT NOT NULL DEFAULT '',
            reply_to INTEGER DEFAULT NULL
        )
        """,
        "ALTER TABLE chat_messages ADD COLUMN IF NOT EXISTS reply_to INTEGER DEFAULT NULL",
        "ALTER TABLE chat_messages ADD COLUMN IF NOT EXISTS reaction TEXT NOT NULL DEFAULT ''",
        """
        CREATE TABLE IF NOT EXISTS relationship_counter (
            id SERIAL PRIMARY KEY,
            together_since TEXT NOT NULL,
            label TEXT NOT NULL DEFAULT 'Together Since',
            created_by TEXT NOT NULL DEFAULT ''
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS milestones (
            id SERIAL PRIMARY KEY,
            created_at TEXT NOT NULL,
            title TEXT NOT NULL,
            emoji TEXT NOT NULL DEFAULT '✨',
            milestone_date TEXT NOT NULL DEFAULT '',
            note TEXT NOT NULL DEFAULT '',
            completed BOOLEAN NOT NULL DEFAULT FALSE,
            sort_order INTEGER NOT NULL DEFAULT 0
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS partner_intel (
            id SERIAL PRIMARY KEY,
            created_at TEXT NOT NULL,
            category TEXT NOT NULL,
            label TEXT NOT NULL,
            j_value TEXT NOT NULL DEFAULT '',
            a_value TEXT NOT NULL DEFAULT ''
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS important_dates (
            id SERIAL PRIMARY KEY,
            created_at TEXT NOT NULL,
            title TEXT NOT NULL,
            emoji TEXT NOT NULL DEFAULT '🎂',
            event_date TEXT NOT NULL,
            recurring BOOLEAN NOT NULL DEFAULT TRUE,
            remind_days INTEGER NOT NULL DEFAULT 7
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS date_ideas_v2 (
            id SERIAL PRIMARY KEY,
            created_at TEXT NOT NULL,
            title TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            category TEXT NOT NULL DEFAULT 'romantic',
            cost TEXT NOT NULL DEFAULT 'free',
            duration TEXT NOT NULL DEFAULT '2-3 hours',
            done BOOLEAN NOT NULL DEFAULT FALSE,
            done_date TEXT NOT NULL DEFAULT '',
            rating INTEGER NOT NULL DEFAULT 0
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS chat_typing (
            person TEXT PRIMARY KEY,
            last_seen TEXT NOT NULL DEFAULT ''
        )
        """,
        # ── After Dark: Scene Play ──
        """
        CREATE TABLE IF NOT EXISTS ad_scenes (
            id SERIAL PRIMARY KEY,
            created_at TEXT NOT NULL,
            scenario_key TEXT NOT NULL,
            char_j TEXT NOT NULL DEFAULT '',
            char_a TEXT NOT NULL DEFAULT '',
            secret_j TEXT NOT NULL DEFAULT '',
            secret_a TEXT NOT NULL DEFAULT '',
            heat_level INTEGER NOT NULL DEFAULT 3,
            started_by TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active',
            twist_revealed BOOLEAN NOT NULL DEFAULT FALSE,
            ended_at TEXT NOT NULL DEFAULT ''
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS ad_scene_msgs (
            id SERIAL PRIMARY KEY,
            scene_id INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            from_person TEXT NOT NULL,
            message TEXT NOT NULL,
            msg_type TEXT NOT NULL DEFAULT 'dialogue',
            is_system BOOLEAN NOT NULL DEFAULT FALSE
        )
        """,
        # ── After Dark: Intercepted Diary ──
        """
        CREATE TABLE IF NOT EXISTS ad_diary (
            id SERIAL PRIMARY KEY,
            created_at TEXT NOT NULL,
            author TEXT NOT NULL,
            entry_text TEXT NOT NULL,
            teaser TEXT NOT NULL DEFAULT '',
            unlock_dare TEXT NOT NULL,
            dare_type TEXT NOT NULL DEFAULT 'action',
            heat_level INTEGER NOT NULL DEFAULT 3,
            status TEXT NOT NULL DEFAULT 'locked',
            unlocked_at TEXT NOT NULL DEFAULT '',
            dare_response TEXT NOT NULL DEFAULT '',
            reaction TEXT NOT NULL DEFAULT ''
        )
        """,
        # ── After Dark: Classifieds (The Application) ──
        """
        CREATE TABLE IF NOT EXISTS ad_classifieds (
            id SERIAL PRIMARY KEY,
            created_at TEXT NOT NULL,
            posted_by TEXT NOT NULL,
            char_name TEXT NOT NULL,
            ad_title TEXT NOT NULL,
            ad_body TEXT NOT NULL,
            requirements TEXT NOT NULL DEFAULT '',
            heat_level INTEGER NOT NULL DEFAULT 3,
            status TEXT NOT NULL DEFAULT 'open',
            applicant_name TEXT NOT NULL DEFAULT '',
            application_text TEXT NOT NULL DEFAULT '',
            revealed_at TEXT NOT NULL DEFAULT '',
            hired BOOLEAN NOT NULL DEFAULT FALSE
        )
        """,
        # ── After Dark: Scene Negotiator ──
        """
        CREATE TABLE IF NOT EXISTS ad_contracts (
            id SERIAL PRIMARY KEY,
            created_at TEXT NOT NULL,
            title TEXT NOT NULL DEFAULT 'Tonight',
            created_by TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'draft',
            safeword TEXT NOT NULL DEFAULT '',
            setting TEXT NOT NULL DEFAULT '',
            duration TEXT NOT NULL DEFAULT '',
            signed_j BOOLEAN NOT NULL DEFAULT FALSE,
            signed_a BOOLEAN NOT NULL DEFAULT FALSE,
            signed_at TEXT NOT NULL DEFAULT '',
            completed_at TEXT NOT NULL DEFAULT '',
            rating_j INTEGER NOT NULL DEFAULT 0,
            rating_a INTEGER NOT NULL DEFAULT 0
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS ad_contract_items (
            id SERIAL PRIMARY KEY,
            contract_id INTEGER NOT NULL,
            act_label TEXT NOT NULL,
            act_emoji TEXT NOT NULL DEFAULT '',
            zone_j TEXT NOT NULL DEFAULT 'unset',
            zone_a TEXT NOT NULL DEFAULT 'unset',
            sort_order INTEGER NOT NULL DEFAULT 0
        )
        """,
        # ── After Dark: Alter-Ego Match ──
        """
        CREATE TABLE IF NOT EXISTS ad_profiles (
            id SERIAL PRIMARY KEY,
            created_at TEXT NOT NULL,
            created_by TEXT NOT NULL,
            persona_name TEXT NOT NULL,
            persona_tagline TEXT NOT NULL DEFAULT '',
            persona_bio TEXT NOT NULL DEFAULT '',
            persona_emoji TEXT NOT NULL DEFAULT '',
            vibe TEXT NOT NULL DEFAULT '',
            heat_level INTEGER NOT NULL DEFAULT 3,
            is_active BOOLEAN NOT NULL DEFAULT TRUE
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS ad_swipes (
            id SERIAL PRIMARY KEY,
            created_at TEXT NOT NULL,
            profile_id INTEGER NOT NULL,
            swiped_by TEXT NOT NULL,
            direction TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS ad_matches (
            id SERIAL PRIMARY KEY,
            created_at TEXT NOT NULL,
            profile_j INTEGER NOT NULL,
            profile_a INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'matched'
        )
        """,
        # ── After Dark: Secret Admirer ──
        """
        CREATE TABLE IF NOT EXISTS ad_admirer (
            id SERIAL PRIMARY KEY,
            created_at TEXT NOT NULL,
            day_key TEXT NOT NULL,
            from_person TEXT NOT NULL,
            message TEXT NOT NULL,
            msg_type TEXT NOT NULL DEFAULT 'whisper',
            heat_level INTEGER NOT NULL DEFAULT 1,
            delivered_at TEXT NOT NULL DEFAULT '',
            read_at TEXT NOT NULL DEFAULT '',
            reaction TEXT NOT NULL DEFAULT ''
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS ad_admirer_days (
            id SERIAL PRIMARY KEY,
            day_key TEXT NOT NULL UNIQUE,
            sender TEXT NOT NULL,
            total_drops INTEGER NOT NULL DEFAULT 0,
            finale_text TEXT NOT NULL DEFAULT '',
            finale_delivered BOOLEAN NOT NULL DEFAULT FALSE,
            status TEXT NOT NULL DEFAULT 'active'
        )
        """,
        # ── Scene Play overhaul: reactions, sin meter, typing ──
        "ALTER TABLE ad_scene_msgs ADD COLUMN IF NOT EXISTS reactions TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE ad_scenes ADD COLUMN IF NOT EXISTS sin_meter INTEGER NOT NULL DEFAULT 0",
        "ALTER TABLE ad_scenes ADD COLUMN IF NOT EXISTS typing_j TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE ad_scenes ADD COLUMN IF NOT EXISTS typing_a TEXT NOT NULL DEFAULT ''",
        # ── Tonight's Vibe ──
        """
        CREATE TABLE IF NOT EXISTS tonight_vibe (
            id SERIAL PRIMARY KEY,
            created_at TEXT NOT NULL,
            vibe_date TEXT NOT NULL,
            j_vibe TEXT NOT NULL DEFAULT '',
            a_vibe TEXT NOT NULL DEFAULT '',
            j_set_at TEXT NOT NULL DEFAULT '',
            a_set_at TEXT NOT NULL DEFAULT ''
        )
        """,
        # ── Heat tier on intimacy & desire matcher ──
        "ALTER TABLE intimacy_entries ADD COLUMN IF NOT EXISTS heat_tier TEXT NOT NULL DEFAULT '2'",
        "ALTER TABLE desire_responses ADD COLUMN IF NOT EXISTS heat_tier TEXT NOT NULL DEFAULT '2'",
        # ── Intimacy Log (tracker + calendar) ──
        """
        CREATE TABLE IF NOT EXISTS intimacy_log (
            id SERIAL PRIMARY KEY,
            created_at TEXT NOT NULL,
            log_date TEXT NOT NULL,
            activity_type TEXT NOT NULL,
            duration_minutes TEXT NOT NULL DEFAULT '',
            mood_before TEXT NOT NULL DEFAULT '',
            mood_after TEXT NOT NULL DEFAULT '',
            location TEXT NOT NULL DEFAULT '',
            notes TEXT NOT NULL DEFAULT '',
            logged_by TEXT NOT NULL DEFAULT '',
            shared TEXT NOT NULL DEFAULT 'true'
        )
        """,
        # ── Dares + Points ──
        """
        CREATE TABLE IF NOT EXISTS dare_entries (
            id SERIAL PRIMARY KEY,
            created_at TEXT NOT NULL,
            from_person TEXT NOT NULL,
            to_person TEXT NOT NULL,
            dare_text TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'flirt',
            difficulty TEXT NOT NULL DEFAULT 'easy',
            points TEXT NOT NULL DEFAULT '10',
            status TEXT NOT NULL DEFAULT 'pending',
            accepted_at TEXT NOT NULL DEFAULT '',
            completed_at TEXT NOT NULL DEFAULT '',
            declined_at TEXT NOT NULL DEFAULT '',
            proof_note TEXT NOT NULL DEFAULT ''
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS dare_rewards (
            id SERIAL PRIMARY KEY,
            created_at TEXT NOT NULL,
            title TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            points_cost TEXT NOT NULL DEFAULT '50',
            created_by TEXT NOT NULL,
            redeemed_by TEXT NOT NULL DEFAULT '',
            redeemed_at TEXT NOT NULL DEFAULT ''
        )
        """,
    ]


def fetch_rows(section: str, limit: int = 0) -> list[dict[str, str]]:
    config = SECTIONS[section]
    fields = ", ".join(["id", "created_at", *config["fields"]])
    query = f"SELECT {fields} FROM {config['table']} ORDER BY id DESC"
    params: list = []
    if limit > 0:
        query += " LIMIT %s"
        params.append(limit)
    with db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, params)
            return list(cursor.fetchall())


def insert_row(section: str, values: list[str]) -> int:
    config = SECTIONS[section]
    fields = ["created_at", *config["fields"]]
    placeholders = ", ".join(["%s"] * len(fields))
    query = (
        f"INSERT INTO {config['table']} ({', '.join(fields)}) "
        f"VALUES ({placeholders}) RETURNING id"
    )
    with db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, [now_iso(), *values])
            new_id = int(cursor.fetchone()["id"])
        connection.commit()
        return new_id


def update_row(section: str, row_id: int, values: list[str]) -> None:
    config = SECTIONS[section]
    assignments = ", ".join(f"{field} = %s" for field in config["fields"])
    query = f"UPDATE {config['table']} SET {assignments} WHERE id = %s"
    with db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, [*values, row_id])
        connection.commit()


def delete_row(section: str, row_id: int) -> None:
    config = SECTIONS[section]
    query = f"DELETE FROM {config['table']} WHERE id = %s"
    with db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, [row_id])
        connection.commit()


def dashboard_payload() -> dict[str, object]:
    counts: dict[str, int] = {}
    recent: list[dict[str, str]] = []
    with db_connection() as connection:
        with connection.cursor() as cursor:
            for section, config in SECTIONS.items():
                cursor.execute(f"SELECT COUNT(*) AS count FROM {config['table']}")
                counts[section] = int(cursor.fetchone()["count"])
                first_field = config["fields"][0]
                cursor.execute(
                    f"SELECT created_at, {first_field} AS label FROM {config['table']} ORDER BY id DESC LIMIT 1"
                )
                row = cursor.fetchone()
                if row:
                    recent.append({"section": section, **row})
    recent.sort(key=lambda item: item["created_at"], reverse=True)
    return {"counts": counts, "recent": recent[:6]}


def export_payload() -> dict[str, object]:
    return {"exported_at": now_iso(), "data": {section: fetch_rows(section) for section in SECTIONS}}


def game_rounds_list(game_type: str) -> list[dict]:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM game_rounds WHERE game_type = %s ORDER BY id DESC LIMIT 50",
                [game_type],
            )
            return list(cur.fetchall())


def game_rounds_pending(person: str) -> list[dict]:
    """Rounds where this person needs to answer (they are the partner)."""
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM game_rounds WHERE partner_answer = '' AND started_by != %s ORDER BY id DESC",
                [person],
            )
            return list(cur.fetchall())


def game_round_create(game_type: str, mode: str, question: str, started_by: str, answer: str, is_daily: str = "") -> int:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO game_rounds (created_at, game_type, mode, question, started_by, starter_answer, is_daily) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id",
                [now_iso(), game_type, mode, question, started_by, answer, is_daily],
            )
            new_id = int(cur.fetchone()["id"])
        conn.commit()
        return new_id


def game_round_answer(round_id: int, answer: str) -> bool:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE game_rounds SET partner_answer = %s, answered_at = %s WHERE id = %s AND partner_answer = ''",
                [answer, now_iso(), round_id],
            )
            changed = cur.rowcount > 0
        conn.commit()
        return changed


def game_round_react(round_id: int, person: str, emoji: str) -> bool:
    col = "starter_reaction" if person == "starter" else "partner_reaction"
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"UPDATE game_rounds SET {col} = %s WHERE id = %s",
                [emoji, round_id],
            )
            changed = cur.rowcount > 0
        conn.commit()
        return changed


def game_round_delete(round_id: int) -> None:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM game_rounds WHERE id = %s", [round_id])
        conn.commit()


def chat_messages_list(limit: int = 80, before_id: int = 0) -> list[dict]:
    """Return messages in chronological order (ASC) for chat display."""
    with db_connection() as conn:
        with conn.cursor() as cur:
            if before_id > 0:
                cur.execute(
                    "SELECT * FROM chat_messages WHERE id < %s ORDER BY id DESC LIMIT %s",
                    [before_id, limit],
                )
            else:
                cur.execute(
                    "SELECT * FROM chat_messages ORDER BY id DESC LIMIT %s",
                    [limit],
                )
            rows = list(cur.fetchall())
    rows.reverse()  # chronological
    return rows


def chat_send(from_person: str, message: str, reply_to: int | None = None) -> int:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO chat_messages (created_at, from_person, message, reply_to) "
                "VALUES (%s, %s, %s, %s) RETURNING id",
                [now_iso(), from_person, message, reply_to],
            )
            new_id = int(cur.fetchone()["id"])
        conn.commit()
        return new_id


def chat_mark_read(reader: str) -> int:
    """Mark all messages FROM the other person as read."""
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE chat_messages SET read_at = %s WHERE from_person != %s AND read_at = ''",
                [now_iso(), reader],
            )
            count = cur.rowcount
        conn.commit()
        return count


def chat_unread_count(person: str) -> int:
    """Count unread messages for this person (messages from the other person)."""
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) AS count FROM chat_messages WHERE from_person != %s AND read_at = ''",
                [person],
            )
            return int(cur.fetchone()["count"])


def chat_delete(msg_id: int) -> None:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM chat_messages WHERE id = %s", [msg_id])
        conn.commit()


def chat_react(msg_id: int, emoji: str) -> bool:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE chat_messages SET reaction = %s WHERE id = %s",
                [emoji, msg_id],
            )
            changed = cur.rowcount > 0
        conn.commit()
        return changed


def chat_typing_update(person: str) -> None:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO chat_typing (person, last_seen) VALUES (%s, %s) "
                "ON CONFLICT (person) DO UPDATE SET last_seen = EXCLUDED.last_seen",
                [person, now_iso()],
            )
        conn.commit()


def chat_typing_status(person: str) -> dict:
    """Check if the OTHER person is typing (seen in last 6 seconds)."""
    partner = "A" if person == "J" else "J"
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT last_seen FROM chat_typing WHERE person = %s", [partner])
            row = cur.fetchone()
    if not row or not row["last_seen"]:
        return {"typing": False, "who": partner}
    from datetime import timezone

    last = datetime.fromisoformat(row["last_seen"].replace("Z", "+00:00"))
    now = datetime.now(timezone.utc)
    diff = (now - last).total_seconds()
    return {"typing": diff < 6, "who": partner}


def love_letters_list(person: str) -> list[dict]:
    """Return letters: all sent by this person, plus delivered letters to this person."""
    today = datetime.utcnow().strftime("%Y-%m-%d")
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM love_letters WHERE from_person = %s "
                "OR (to_person = %s AND deliver_date <= %s) "
                "ORDER BY deliver_date DESC, id DESC",
                [person, person, today],
            )
            return list(cur.fetchall())


def love_letter_create(from_person: str, to_person: str, message: str, deliver_date: str) -> int:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO love_letters (created_at, from_person, to_person, message, deliver_date) "
                "VALUES (%s, %s, %s, %s, %s) RETURNING id",
                [now_iso(), from_person, to_person, message, deliver_date],
            )
            new_id = int(cur.fetchone()["id"])
        conn.commit()
        return new_id


def love_letter_open(letter_id: int, person: str) -> bool:
    """Mark a letter as opened, only if it's addressed to this person and deliverable."""
    today = datetime.utcnow().strftime("%Y-%m-%d")
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE love_letters SET opened_at = %s "
                "WHERE id = %s AND to_person = %s AND deliver_date <= %s AND opened_at = ''",
                [now_iso(), letter_id, person, today],
            )
            changed = cur.rowcount > 0
        conn.commit()
        return changed


def love_letter_delete(letter_id: int) -> None:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM love_letters WHERE id = %s", [letter_id])
        conn.commit()


def love_letters_pending_count(person: str) -> int:
    """Count delivered but unopened letters for this person."""
    today = datetime.utcnow().strftime("%Y-%m-%d")
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) AS count FROM love_letters "
                "WHERE to_person = %s AND deliver_date <= %s AND opened_at = ''",
                [person, today],
            )
            return int(cur.fetchone()["count"])


def mood_sync_today() -> dict | None:
    today = datetime.utcnow().strftime("%Y-%m-%d")
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM mood_sync WHERE sync_date = %s", [today])
            return cur.fetchone()


def mood_sync_tap(person: str, mood: str) -> dict:
    """Record a mood tap for today. Creates row if needed, updates if exists."""
    today = datetime.utcnow().strftime("%Y-%m-%d")
    col_mood = "j_mood" if person == "J" else "a_mood"
    col_time = "j_tapped_at" if person == "J" else "a_tapped_at"
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM mood_sync WHERE sync_date = %s", [today])
            row = cur.fetchone()
            if row:
                cur.execute(
                    f"UPDATE mood_sync SET {col_mood} = %s, {col_time} = %s WHERE id = %s",
                    [mood, now_iso(), row["id"]],
                )
            else:
                cur.execute(
                    f"INSERT INTO mood_sync (created_at, sync_date, {col_mood}, {col_time}) "
                    "VALUES (%s, %s, %s, %s)",
                    [now_iso(), today, mood, now_iso()],
                )
        conn.commit()
    return mood_sync_today() or {}


def mood_sync_history(limit: int = 14) -> list[dict]:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM mood_sync ORDER BY sync_date DESC LIMIT %s",
                [limit],
            )
            return list(cur.fetchall())


# ── Tonight's Vibe ──

def vibe_today() -> dict | None:
    today = datetime.utcnow().strftime("%Y-%m-%d")
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM tonight_vibe WHERE vibe_date = %s", [today])
            return cur.fetchone()


def vibe_set(person: str, level: str) -> dict:
    today = datetime.utcnow().strftime("%Y-%m-%d")
    col_vibe = "j_vibe" if person == "J" else "a_vibe"
    col_time = "j_set_at" if person == "J" else "a_set_at"
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM tonight_vibe WHERE vibe_date = %s", [today])
            row = cur.fetchone()
            if row:
                cur.execute(
                    f"UPDATE tonight_vibe SET {col_vibe} = %s, {col_time} = %s WHERE id = %s",
                    [level, now_iso(), row["id"]],
                )
            else:
                cur.execute(
                    f"INSERT INTO tonight_vibe (created_at, vibe_date, {col_vibe}, {col_time}) "
                    "VALUES (%s, %s, %s, %s)",
                    [now_iso(), today, level, now_iso()],
                )
        conn.commit()
    return vibe_today() or {}


def vibe_history(limit: int = 7) -> list[dict]:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM tonight_vibe ORDER BY vibe_date DESC LIMIT %s", [limit]
            )
            return list(cur.fetchall())


# ── Intimacy Log (tracker + calendar) ──

def intimacy_log_stats() -> dict:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) as total FROM intimacy_log")
            total = cur.fetchone()["total"]
            cur.execute(
                "SELECT activity_type, COUNT(*) as cnt FROM intimacy_log "
                "GROUP BY activity_type ORDER BY cnt DESC"
            )
            by_type = {r["activity_type"]: r["cnt"] for r in cur.fetchall()}
            cur.execute(
                "SELECT EXTRACT(DOW FROM TO_DATE(log_date, 'YYYY-MM-DD'))::int as dow, COUNT(*) as cnt "
                "FROM intimacy_log WHERE log_date ~ '^[0-9]{4}-' "
                "GROUP BY dow ORDER BY dow"
            )
            by_dow = {r["dow"]: r["cnt"] for r in cur.fetchall()}
            cur.execute(
                "SELECT AVG(NULLIF(duration_minutes, '')::int) as avg_dur "
                "FROM intimacy_log WHERE duration_minutes != ''"
            )
            avg_row = cur.fetchone()
            avg_dur = int(avg_row["avg_dur"]) if avg_row and avg_row["avg_dur"] else 0
            cur.execute(
                "SELECT DISTINCT activity_type FROM intimacy_log"
            )
            unique_types = len(list(cur.fetchall()))
            return {
                "total": total,
                "by_type": by_type,
                "by_dow": by_dow,
                "avg_duration": avg_dur,
                "unique_types": unique_types,
                "adventurous_score": min(100, int(unique_types / 8 * 100)),
            }


def intimacy_log_calendar(month_key: str) -> list[dict]:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT log_date, activity_type FROM intimacy_log "
                "WHERE log_date LIKE %s ORDER BY log_date",
                [month_key + "%"],
            )
            return list(cur.fetchall())


# ── Dares + Points ──

DARE_POINTS = {"easy": "10", "medium": "25", "hard": "50", "extreme": "100"}


def dare_list() -> list[dict]:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM dare_entries ORDER BY id DESC")
            return list(cur.fetchall())


def dare_pending(person: str) -> list[dict]:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM dare_entries WHERE to_person = %s AND status = 'pending' ORDER BY id DESC",
                [person],
            )
            return list(cur.fetchall())


def dare_create(data: dict) -> int:
    difficulty = data.get("difficulty", "easy")
    points = DARE_POINTS.get(difficulty, "10")
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO dare_entries (created_at, from_person, to_person, dare_text, category, difficulty, points) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id",
                [now_iso(), data["from_person"], data["to_person"], data["dare_text"],
                 data.get("category", "flirt"), difficulty, points],
            )
            new_id = cur.fetchone()["id"]
        conn.commit()
        return new_id


def dare_update_status(dare_id: int, new_status: str, proof: str = "") -> bool:
    ts_col = {"accepted": "accepted_at", "completed": "completed_at", "declined": "declined_at"}.get(new_status)
    if not ts_col:
        return False
    with db_connection() as conn:
        with conn.cursor() as cur:
            sets = [f"status = %s", f"{ts_col} = %s"]
            vals = [new_status, now_iso()]
            if proof:
                sets.append("proof_note = %s")
                vals.append(proof)
            vals.append(dare_id)
            cur.execute(f"UPDATE dare_entries SET {', '.join(sets)} WHERE id = %s", vals)
            changed = cur.rowcount > 0
        conn.commit()
        return changed


def dare_points_calc() -> dict:
    with db_connection() as conn:
        with conn.cursor() as cur:
            j_earned = 0
            a_earned = 0
            cur.execute(
                "SELECT to_person, SUM(points::int) as total FROM dare_entries "
                "WHERE status = 'completed' GROUP BY to_person"
            )
            for r in cur.fetchall():
                if r["to_person"] == "J":
                    j_earned = r["total"]
                else:
                    a_earned = r["total"]
            j_spent = 0
            a_spent = 0
            cur.execute(
                "SELECT redeemed_by, SUM(points_cost::int) as total FROM dare_rewards "
                "WHERE redeemed_by != '' GROUP BY redeemed_by"
            )
            for r in cur.fetchall():
                if r["redeemed_by"] == "J":
                    j_spent = r["total"]
                else:
                    a_spent = r["total"]
            return {"j_points": j_earned - j_spent, "a_points": a_earned - a_spent}


def dare_rewards_list() -> list[dict]:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM dare_rewards ORDER BY id DESC")
            return list(cur.fetchall())


def dare_reward_create(data: dict) -> int:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO dare_rewards (created_at, title, description, points_cost, created_by) "
                "VALUES (%s, %s, %s, %s, %s) RETURNING id",
                [now_iso(), data["title"], data.get("description", ""),
                 data.get("points_cost", "50"), data["created_by"]],
            )
            new_id = cur.fetchone()["id"]
        conn.commit()
        return new_id


def dare_reward_redeem(reward_id: int, person: str) -> bool:
    points = dare_points_calc()
    my_points = points["j_points"] if person == "J" else points["a_points"]
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM dare_rewards WHERE id = %s", [reward_id])
            reward = cur.fetchone()
            if not reward or reward["redeemed_by"]:
                return False
            if my_points < int(reward["points_cost"]):
                return False
            cur.execute(
                "UPDATE dare_rewards SET redeemed_by = %s, redeemed_at = %s WHERE id = %s",
                [person, now_iso(), reward_id],
            )
        conn.commit()
        return True


def compliment_jar_add(from_person: str, to_person: str, message: str) -> int:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO compliment_jar (created_at, from_person, to_person, message) "
                "VALUES (%s, %s, %s, %s) RETURNING id",
                [now_iso(), from_person, to_person, message],
            )
            new_id = int(cur.fetchone()["id"])
        conn.commit()
        return new_id


def compliment_jar_list(person: str) -> list[dict]:
    """All compliments for this person (received)."""
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM compliment_jar WHERE to_person = %s ORDER BY id DESC",
                [person],
            )
            return list(cur.fetchall())


def compliment_jar_random(person: str) -> dict | None:
    """Get a random compliment for this person."""
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM compliment_jar WHERE to_person = %s ORDER BY RANDOM() LIMIT 1",
                [person],
            )
            return cur.fetchone()


def compliment_jar_count(person: str) -> int:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) AS count FROM compliment_jar WHERE to_person = %s",
                [person],
            )
            return int(cur.fetchone()["count"])


def compliment_jar_delete(cid: int) -> None:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM compliment_jar WHERE id = %s", [cid])
        conn.commit()


def countdowns_list() -> list[dict]:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM countdowns ORDER BY target_date ASC")
            return list(cur.fetchall())


def countdown_create(title: str, emoji: str, target_date: str, created_by: str) -> int:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO countdowns (created_at, title, emoji, target_date, created_by) "
                "VALUES (%s, %s, %s, %s, %s) RETURNING id",
                [now_iso(), title, emoji or "🎉", target_date, created_by],
            )
            new_id = int(cur.fetchone()["id"])
        conn.commit()
        return new_id


def countdown_delete(cid: int) -> None:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM countdowns WHERE id = %s", [cid])
        conn.commit()


# ── Relationship Counter ──────────────────────────────────────────────


def relationship_counter_get() -> dict:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM relationship_counter ORDER BY id LIMIT 1")
            row = cur.fetchone()
            return dict(row) if row else {}


def relationship_counter_upsert(together_since: str, label: str, created_by: str) -> int:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM relationship_counter")
            cur.execute(
                "INSERT INTO relationship_counter (together_since, label, created_by) "
                "VALUES (%s, %s, %s) RETURNING id",
                [together_since, label or "Together Since", created_by],
            )
            new_id = int(cur.fetchone()["id"])
        conn.commit()
        return new_id


# ── Milestones ────────────────────────────────────────────────────────


def milestones_list() -> list[dict]:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM milestones ORDER BY sort_order ASC, milestone_date ASC")
            return list(cur.fetchall())


def milestone_create(title: str, emoji: str, milestone_date: str, note: str, completed: bool, sort_order: int) -> int:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO milestones (created_at, title, emoji, milestone_date, note, completed, sort_order) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id",
                [now_iso(), title, emoji or "✨", milestone_date, note, completed, sort_order],
            )
            new_id = int(cur.fetchone()["id"])
        conn.commit()
        return new_id


def milestone_toggle(mid: int) -> dict:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT completed FROM milestones WHERE id = %s", [mid])
            row = cur.fetchone()
            if not row:
                return {"error": "not found"}
            new_val = not row["completed"]
            today = datetime.utcnow().strftime("%Y-%m-%d")
            if new_val:
                cur.execute(
                    "UPDATE milestones SET completed = %s, milestone_date = %s WHERE id = %s",
                    [True, today, mid],
                )
            else:
                cur.execute(
                    "UPDATE milestones SET completed = %s WHERE id = %s",
                    [False, mid],
                )
        conn.commit()
        return {"id": mid, "completed": new_val}


def milestone_update(mid: int, milestone_date: str, note: str) -> dict:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM milestones WHERE id = %s", [mid])
            if not cur.fetchone():
                return {"error": "not found"}
            cur.execute(
                "UPDATE milestones SET milestone_date = %s, note = %s WHERE id = %s",
                [milestone_date, note, mid],
            )
        conn.commit()
        return {"id": mid, "updated": True}


def milestone_delete(mid: int) -> None:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM milestones WHERE id = %s", [mid])
        conn.commit()


# ── Partner Intel ─────────────────────────────────────────────────────


def partner_intel_list() -> list[dict]:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM partner_intel ORDER BY category ASC, label ASC")
            return list(cur.fetchall())


def partner_intel_create(category: str, label: str, j_value: str, a_value: str) -> int:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO partner_intel (created_at, category, label, j_value, a_value) "
                "VALUES (%s, %s, %s, %s, %s) RETURNING id",
                [now_iso(), category, label, j_value, a_value],
            )
            new_id = int(cur.fetchone()["id"])
        conn.commit()
        return new_id


def partner_intel_update(pid: int, j_value: str | None, a_value: str | None) -> bool:
    with db_connection() as conn:
        with conn.cursor() as cur:
            sets = []
            params: list = []
            if j_value is not None:
                sets.append("j_value = %s")
                params.append(j_value)
            if a_value is not None:
                sets.append("a_value = %s")
                params.append(a_value)
            if not sets:
                return False
            params.append(pid)
            cur.execute(f"UPDATE partner_intel SET {', '.join(sets)} WHERE id = %s", params)
            changed = cur.rowcount > 0
        conn.commit()
        return changed


def partner_intel_delete(pid: int) -> None:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM partner_intel WHERE id = %s", [pid])
        conn.commit()


# ── Important Dates ───────────────────────────────────────────────────


def important_dates_list() -> list[dict]:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM important_dates ORDER BY event_date ASC")
            return list(cur.fetchall())


def important_date_create(title: str, emoji: str, event_date: str, recurring: bool, remind_days: int) -> int:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO important_dates (created_at, title, emoji, event_date, recurring, remind_days) "
                "VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
                [now_iso(), title, emoji or "🎂", event_date, recurring, remind_days],
            )
            new_id = int(cur.fetchone()["id"])
        conn.commit()
        return new_id


def important_date_delete(did: int) -> None:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM important_dates WHERE id = %s", [did])
        conn.commit()


# ── Date Ideas (v2) ──────────────────────────────────────────────────


def date_ideas_v2_list() -> list[dict]:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM date_ideas_v2 ORDER BY done ASC, created_at DESC")
            return list(cur.fetchall())


def date_idea_v2_create(title: str, description: str, category: str, cost: str, duration: str) -> int:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO date_ideas_v2 (created_at, title, description, category, cost, duration) "
                "VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
                [now_iso(), title, description, category or "romantic", cost or "free", duration or "2-3 hours"],
            )
            new_id = int(cur.fetchone()["id"])
        conn.commit()
        return new_id


def date_idea_v2_done(did: int, rating: int = 0) -> bool:
    with db_connection() as conn:
        with conn.cursor() as cur:
            today = datetime.utcnow().strftime("%Y-%m-%d")
            cur.execute(
                "UPDATE date_ideas_v2 SET done = TRUE, done_date = %s, rating = %s WHERE id = %s",
                [today, rating, did],
            )
            changed = cur.rowcount > 0
        conn.commit()
        return changed


def date_idea_v2_delete(did: int) -> None:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM date_ideas_v2 WHERE id = %s", [did])
        conn.commit()


def now_iso() -> str:
    return datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


# ═══════════════════════════════════════════════════════════
#  AFTER DARK — CRUD
# ═══════════════════════════════════════════════════════════

def ad_scenes_list() -> list:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM ad_scenes ORDER BY created_at DESC LIMIT 50")
            return [dict(r) for r in cur.fetchall()]

def ad_scene_create(data: dict) -> int:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO ad_scenes (created_at, scenario_key, char_j, char_a, secret_j, secret_a, heat_level, started_by) VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id",
                [now_iso(), data["scenario_key"], data.get("char_j",""), data.get("char_a",""), data.get("secret_j",""), data.get("secret_a",""), data.get("heat_level",3), data["started_by"]]
            )
            new_id = cur.fetchone()["id"]
        conn.commit()
        return new_id

def ad_scene_msgs(scene_id: int) -> list:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM ad_scene_msgs WHERE scene_id = %s ORDER BY created_at ASC", [scene_id])
            return [dict(r) for r in cur.fetchall()]

def ad_scene_msg_create(scene_id: int, data: dict) -> int:
    msg_type = data.get("msg_type", "dialogue")
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO ad_scene_msgs (scene_id, created_at, from_person, message, msg_type, is_system) VALUES (%s,%s,%s,%s,%s,%s) RETURNING id",
                [scene_id, now_iso(), data["from_person"], data["message"], msg_type, data.get("is_system", False)]
            )
            new_id = cur.fetchone()["id"]
            cur.execute("UPDATE ad_scenes SET status = 'active' WHERE id = %s", [scene_id])
            if msg_type == "confess":
                cur.execute("UPDATE ad_scenes SET sin_meter = LEAST(sin_meter + 5, 100) WHERE id = %s", [scene_id])
            elif msg_type == "dialogue" and not data.get("is_system", False):
                cur.execute("UPDATE ad_scenes SET sin_meter = LEAST(sin_meter + 1, 100) WHERE id = %s", [scene_id])
        conn.commit()
        return new_id

def ad_scene_end(scene_id: int) -> dict:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE ad_scenes SET status = 'ended', ended_at = %s WHERE id = %s", [now_iso(), scene_id])
        conn.commit()
        return {"id": scene_id, "ended": True}

def ad_scene_twist(scene_id: int) -> dict:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE ad_scenes SET twist_revealed = TRUE WHERE id = %s", [scene_id])
        conn.commit()
        return {"id": scene_id, "twist": True}

def ad_scene_react(msg_id: int, emoji: str) -> dict:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE ad_scene_msgs SET reactions = reactions || %s WHERE id = %s RETURNING scene_id, reactions", [emoji, msg_id])
            row = cur.fetchone()
            if row:
                cur.execute("UPDATE ad_scenes SET sin_meter = LEAST(sin_meter + 3, 100) WHERE id = %s", [row["scene_id"]])
            conn.commit()
            return {"id": msg_id, "reactions": row["reactions"] if row else ""}

def ad_scene_typing_update(scene_id: int, person: str) -> None:
    col = "typing_j" if person == "J" else "typing_a"
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"UPDATE ad_scenes SET {col} = %s WHERE id = %s", [now_iso(), scene_id])
        conn.commit()

def ad_scene_typing_status(scene_id: int, person: str) -> dict:
    partner = "A" if person == "J" else "J"
    col = "typing_a" if person == "J" else "typing_j"
    char_col = "char_a" if person == "J" else "char_j"
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT {col}, {char_col} FROM ad_scenes WHERE id = %s", [scene_id])
            row = cur.fetchone()
    if not row or not row[col]:
        return {"typing": False, "name": ""}
    from datetime import timezone as _tz
    last = datetime.fromisoformat(row[col].replace("Z", "+00:00"))
    now = datetime.now(_tz.utc)
    diff = (now - last).total_seconds()
    return {"typing": diff < 4, "name": row[char_col] if diff < 4 else ""}

def ad_scene_burn(scene_id: int) -> dict:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM ad_scene_msgs WHERE scene_id = %s", [scene_id])
            cur.execute("DELETE FROM ad_scenes WHERE id = %s", [scene_id])
        conn.commit()
        return {"burned": True}

def ad_scene_archive(scene_id: int, title: str) -> dict:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM ad_scene_msgs WHERE scene_id = %s ORDER BY created_at ASC", [scene_id])
            msgs = [dict(r) for r in cur.fetchall()]
            cur.execute("SELECT * FROM ad_scenes WHERE id = %s", [scene_id])
            scene = cur.fetchone()
            if not scene:
                return {"error": "Scene not found"}
            import json as _json
            archive_text = _json.dumps({"scene": dict(scene), "messages": msgs}, default=str)
            cur.execute(
                "INSERT INTO fantasy_vault_entries (created_at, created_by, title, theme, entry_text, inspiration_link) VALUES (%s,%s,%s,%s,%s,%s) RETURNING id",
                [now_iso(), scene["started_by"], title or "Scene Archive", "scene_archive", archive_text, ""]
            )
            vault_id = cur.fetchone()["id"]
            cur.execute("DELETE FROM ad_scene_msgs WHERE scene_id = %s", [scene_id])
            cur.execute("DELETE FROM ad_scenes WHERE id = %s", [scene_id])
        conn.commit()
        return {"archived": True, "vault_id": vault_id}

def ad_diary_list() -> list:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM ad_diary ORDER BY created_at DESC LIMIT 50")
            return [dict(r) for r in cur.fetchall()]

def ad_diary_create(data: dict) -> int:
    teaser = data.get("teaser") or (data["entry_text"][:40] + "..." if len(data["entry_text"]) > 40 else data["entry_text"])
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO ad_diary (created_at, author, entry_text, teaser, unlock_dare, dare_type, heat_level) VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING id",
                [now_iso(), data["author"], data["entry_text"], teaser, data["unlock_dare"], data.get("dare_type","action"), data.get("heat_level",3)]
            )
            new_id = cur.fetchone()["id"]
        conn.commit()
        return new_id

def ad_diary_unlock(diary_id: int, response: str) -> dict:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE ad_diary SET status = 'unlocked', unlocked_at = %s, dare_response = %s WHERE id = %s", [now_iso(), response, diary_id])
        conn.commit()
        return {"id": diary_id, "unlocked": True}

def ad_classifieds_list() -> list:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM ad_classifieds ORDER BY created_at DESC LIMIT 50")
            return [dict(r) for r in cur.fetchall()]

def ad_classified_create(data: dict) -> int:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO ad_classifieds (created_at, posted_by, char_name, ad_title, ad_body, requirements, heat_level) VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING id",
                [now_iso(), data["posted_by"], data["char_name"], data["ad_title"], data["ad_body"], data.get("requirements",""), data.get("heat_level",3)]
            )
            new_id = cur.fetchone()["id"]
        conn.commit()
        return new_id

def ad_classified_apply(cid: int, data: dict) -> dict:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE ad_classifieds SET applicant_name = %s, application_text = %s, status = 'applied' WHERE id = %s",
                        [data["applicant_name"], data["application_text"], cid])
        conn.commit()
        return {"id": cid, "applied": True}

def ad_classified_reveal(cid: int) -> dict:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE ad_classifieds SET status = 'revealed', revealed_at = %s WHERE id = %s", [now_iso(), cid])
        conn.commit()
        return {"id": cid, "revealed": True}

def ad_classified_hire(cid: int) -> dict:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE ad_classifieds SET hired = TRUE WHERE id = %s", [cid])
        conn.commit()
        return {"id": cid, "hired": True}

def ad_contracts_list() -> list:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM ad_contracts ORDER BY created_at DESC LIMIT 50")
            return [dict(r) for r in cur.fetchall()]

def ad_contract_create(data: dict) -> int:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO ad_contracts (created_at, title, created_by, safeword, setting, duration) VALUES (%s,%s,%s,%s,%s,%s) RETURNING id",
                [now_iso(), data.get("title","Tonight"), data["created_by"], data.get("safeword",""), data.get("setting",""), data.get("duration","")]
            )
            new_id = cur.fetchone()["id"]
        conn.commit()
        return new_id

def ad_contract_items_list(cid: int) -> list:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM ad_contract_items WHERE contract_id = %s ORDER BY sort_order", [cid])
            return [dict(r) for r in cur.fetchall()]

def ad_contract_item_add(cid: int, data: dict) -> int:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO ad_contract_items (contract_id, act_label, act_emoji, sort_order) VALUES (%s,%s,%s,%s) RETURNING id",
                [cid, data["act_label"], data.get("act_emoji",""), data.get("sort_order",0)]
            )
            new_id = cur.fetchone()["id"]
        conn.commit()
        return new_id

def ad_contract_item_zone(item_id: int, person: str, zone: str) -> dict:
    field = "zone_j" if person == "J" else "zone_a"
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"UPDATE ad_contract_items SET {field} = %s WHERE id = %s", [zone, item_id])
        conn.commit()
        return {"id": item_id, "updated": True}

def ad_contract_sign(cid: int, person: str) -> dict:
    field = "signed_j" if person == "J" else "signed_a"
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"UPDATE ad_contracts SET {field} = TRUE WHERE id = %s", [cid])
            cur.execute("SELECT signed_j, signed_a FROM ad_contracts WHERE id = %s", [cid])
            row = cur.fetchone()
            if row and row["signed_j"] and row["signed_a"]:
                cur.execute("UPDATE ad_contracts SET status = 'signed', signed_at = %s WHERE id = %s", [now_iso(), cid])
        conn.commit()
        return {"id": cid, "signed": True}

def ad_profiles_list() -> list:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM ad_profiles WHERE is_active = TRUE ORDER BY created_at DESC")
            return [dict(r) for r in cur.fetchall()]

def ad_profile_create(data: dict) -> int:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO ad_profiles (created_at, created_by, persona_name, persona_tagline, persona_bio, persona_emoji, vibe, heat_level) VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id",
                [now_iso(), data["created_by"], data["persona_name"], data.get("persona_tagline",""), data.get("persona_bio",""), data.get("persona_emoji",""), data.get("vibe",""), data.get("heat_level",3)]
            )
            new_id = cur.fetchone()["id"]
        conn.commit()
        return new_id

def ad_swipe(data: dict) -> int:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO ad_swipes (created_at, profile_id, swiped_by, direction) VALUES (%s,%s,%s,%s) RETURNING id",
                [now_iso(), data["profile_id"], data["swiped_by"], data["direction"]]
            )
            new_id = cur.fetchone()["id"]
        conn.commit()
        return new_id

def ad_swipes_list() -> list:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM ad_swipes ORDER BY created_at DESC")
            return [dict(r) for r in cur.fetchall()]

def ad_admirer_days_list() -> list:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM ad_admirer_days ORDER BY day_key DESC LIMIT 30")
            return [dict(r) for r in cur.fetchall()]

def ad_admirer_day_create(data: dict) -> dict:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO ad_admirer_days (day_key, sender, total_drops, finale_text) VALUES (%s,%s,%s,%s) RETURNING *",
                [data["day_key"], data["sender"], 0, data.get("finale_text","")]
            )
            row = dict(cur.fetchone())
        conn.commit()
        return row

def ad_admirer_drop(data: dict) -> dict:
    ts = now_iso()
    is_reveal = data.get("msg_type") == "reveal"
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO ad_admirer (created_at, day_key, from_person, message, msg_type, heat_level, delivered_at) VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING id",
                [ts, data["day_key"], data["from_person"], data["message"], data.get("msg_type","whisper"), data.get("heat_level",1), ts]
            )
            new_id = cur.fetchone()["id"]
            cur.execute("UPDATE ad_admirer_days SET total_drops = total_drops + 1 WHERE day_key = %s", [data["day_key"]])
            if is_reveal:
                cur.execute("UPDATE ad_admirer_days SET status = 'revealed', finale_text = %s, finale_delivered = TRUE WHERE day_key = %s",
                            [data["message"], data["day_key"]])
        conn.commit()
        return {"id": new_id, "revealed": is_reveal}

def ad_admirer_drops(day_key: str) -> list:
    with db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM ad_admirer WHERE day_key = %s ORDER BY created_at ASC", [day_key])
            return [dict(r) for r in cur.fetchall()]


class RelationshipHandler(BaseHTTPRequestHandler):
    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(HTTPStatus.NO_CONTENT)
        self._cors_headers()
        self.end_headers()

    def _cors_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)

        if parsed.path == "/health":
            self._send_json(HTTPStatus.OK, {"ok": True, "db": "postgres"})
            return
        if parsed.path == "/auth/status":
            self._send_json(HTTPStatus.OK, {"authenticated": self._is_authenticated()})
            return
        if parsed.path == "/":
            self._serve_index()
            return
        if parsed.path == "/manifest.webmanifest":
            self._serve_static(MANIFEST_PATH, "application/manifest+json; charset=utf-8")
            return
        if parsed.path == "/sw.js":
            self._serve_static(SW_PATH, "application/javascript; charset=utf-8")
            return
        if parsed.path == "/icon.svg":
            self._serve_static(ICON_PATH, "image/svg+xml")
            return
        if parsed.path.startswith("/photos/"):
            fname = parsed.path.removeprefix("/photos/")
            photo_path = PHOTOS_DIR / fname
            if photo_path.exists() and photo_path.parent == PHOTOS_DIR:
                ext = photo_path.suffix.lower()
                ct = {"webp": "image/webp", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png"}.get(ext, "application/octet-stream")
                self._serve_static(photo_path, ct)
            else:
                self.send_error(HTTPStatus.NOT_FOUND, "Not Found")
            return
        if parsed.path == "/api/photos":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            photos = sorted(
                [{"name": f.name, "url": "/photos/" + f.name, "size": f.stat().st_size}
                 for f in PHOTOS_DIR.iterdir() if f.is_file()],
                key=lambda x: x["name"], reverse=True
            )
            self._send_json(HTTPStatus.OK, photos)
            return
        if parsed.path == "/api/chat":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            qs = parse_qs(parsed.query)
            limit = int(qs.get("limit", [80])[0])
            before = int(qs.get("before", [0])[0])
            self._send_json(HTTPStatus.OK, chat_messages_list(limit, before))
            return
        if parsed.path == "/api/chat/unread":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            qs = parse_qs(parsed.query)
            person = qs.get("person", [""])[0]
            self._send_json(HTTPStatus.OK, {"count": chat_unread_count(person)})
            return
        if parsed.path == "/api/chat/typing":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            qs = parse_qs(parsed.query)
            person = qs.get("person", [""])[0]
            self._send_json(HTTPStatus.OK, chat_typing_status(person))
            return
        if parsed.path == "/api/dashboard":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            self._send_json(HTTPStatus.OK, dashboard_payload())
            return
        if parsed.path in ("/api/game_rounds/spicy", "/api/game_rounds/playdate"):
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            game_type = parsed.path.split("/")[-1]
            self._send_json(HTTPStatus.OK, game_rounds_list(game_type))
            return
        if parsed.path == "/api/game_rounds/pending":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            qs = parse_qs(parsed.query)
            person = qs.get("person", [""])[0]
            self._send_json(HTTPStatus.OK, game_rounds_pending(person))
            return
        if parsed.path == "/api/love_letters":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            qs = parse_qs(parsed.query)
            person = qs.get("person", [""])[0]
            self._send_json(HTTPStatus.OK, love_letters_list(person))
            return
        if parsed.path == "/api/love_letters/pending":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            qs = parse_qs(parsed.query)
            person = qs.get("person", [""])[0]
            self._send_json(HTTPStatus.OK, {"count": love_letters_pending_count(person)})
            return
        if parsed.path == "/api/mood_sync":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            self._send_json(HTTPStatus.OK, {"today": mood_sync_today(), "history": mood_sync_history()})
            return
        if parsed.path == "/api/tonight_vibe":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            self._send_json(HTTPStatus.OK, {"today": vibe_today(), "history": vibe_history()})
            return
        if parsed.path == "/api/intimacy_log/stats":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            self._send_json(HTTPStatus.OK, intimacy_log_stats())
            return
        if parsed.path == "/api/intimacy_log/calendar":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            qs = parse_qs(parsed.query)
            month_key = qs.get("month", [datetime.utcnow().strftime("%Y-%m")])[0]
            self._send_json(HTTPStatus.OK, intimacy_log_calendar(month_key))
            return
        if parsed.path == "/api/dares":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            self._send_json(HTTPStatus.OK, dare_list())
            return
        if parsed.path == "/api/dares/pending":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            qs = parse_qs(parsed.query)
            person = qs.get("person", [""])[0]
            self._send_json(HTTPStatus.OK, dare_pending(person))
            return
        if parsed.path == "/api/dares/points":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            self._send_json(HTTPStatus.OK, dare_points_calc())
            return
        if parsed.path == "/api/dare_rewards":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            self._send_json(HTTPStatus.OK, dare_rewards_list())
            return
        if parsed.path == "/api/compliment_jar":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            qs = parse_qs(parsed.query)
            person = qs.get("person", [""])[0]
            self._send_json(HTTPStatus.OK, {
                "compliments": compliment_jar_list(person),
                "count": compliment_jar_count(person),
            })
            return
        if parsed.path == "/api/compliment_jar/random":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            qs = parse_qs(parsed.query)
            person = qs.get("person", [""])[0]
            c = compliment_jar_random(person)
            self._send_json(HTTPStatus.OK, {"compliment": c, "count": compliment_jar_count(person)})
            return
        if parsed.path == "/api/relationship_counter":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            self._send_json(HTTPStatus.OK, relationship_counter_get())
            return
        if parsed.path == "/api/milestones":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            self._send_json(HTTPStatus.OK, milestones_list())
            return
        if parsed.path == "/api/partner_intel":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            self._send_json(HTTPStatus.OK, partner_intel_list())
            return
        if parsed.path == "/api/important_dates":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            self._send_json(HTTPStatus.OK, important_dates_list())
            return
        if parsed.path == "/api/date_ideas_v2":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            self._send_json(HTTPStatus.OK, date_ideas_v2_list())
            return
        if parsed.path == "/api/countdowns":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            self._send_json(HTTPStatus.OK, countdowns_list())
            return
        # ── After Dark GET routes ──
        if parsed.path == "/api/ad/scenes":
            if not self._is_authenticated(): return self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
            self._send_json(HTTPStatus.OK, ad_scenes_list())
            return
        if parsed.path.startswith("/api/ad/scenes/") and parsed.path.endswith("/messages"):
            if not self._is_authenticated(): return self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
            sid = int(parsed.path.split("/")[4])
            self._send_json(HTTPStatus.OK, ad_scene_msgs(sid))
            return
        if parsed.path.startswith("/api/ad/scenes/") and parsed.path.endswith("/typing"):
            if not self._is_authenticated(): return self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
            sid = int(parsed.path.split("/")[4])
            qs = parse_qs(parsed.query)
            person = qs.get("person", [""])[0]
            self._send_json(HTTPStatus.OK, ad_scene_typing_status(sid, person))
            return
        if parsed.path.startswith("/api/ad/scenes/") and parsed.path.endswith("/sinmeter"):
            if not self._is_authenticated(): return self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
            sid = int(parsed.path.split("/")[4])
            with db_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT sin_meter FROM ad_scenes WHERE id = %s", [sid])
                    row = cur.fetchone()
            self._send_json(HTTPStatus.OK, {"sin_meter": row["sin_meter"] if row else 0})
            return
        if parsed.path == "/api/ad/diary":
            if not self._is_authenticated(): return self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
            self._send_json(HTTPStatus.OK, ad_diary_list())
            return
        if parsed.path == "/api/ad/classifieds":
            if not self._is_authenticated(): return self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
            self._send_json(HTTPStatus.OK, ad_classifieds_list())
            return
        if parsed.path == "/api/ad/contracts":
            if not self._is_authenticated(): return self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
            self._send_json(HTTPStatus.OK, ad_contracts_list())
            return
        if parsed.path.startswith("/api/ad/contracts/") and parsed.path.endswith("/items"):
            if not self._is_authenticated(): return self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
            cid = int(parsed.path.split("/")[4])
            self._send_json(HTTPStatus.OK, ad_contract_items_list(cid))
            return
        if parsed.path == "/api/ad/profiles":
            if not self._is_authenticated(): return self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
            self._send_json(HTTPStatus.OK, ad_profiles_list())
            return
        if parsed.path == "/api/ad/swipes":
            if not self._is_authenticated(): return self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
            self._send_json(HTTPStatus.OK, ad_swipes_list())
            return
        if parsed.path == "/api/ad/admirer/days":
            if not self._is_authenticated(): return self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
            self._send_json(HTTPStatus.OK, ad_admirer_days_list())
            return
        if parsed.path.startswith("/api/ad/admirer/drops/"):
            if not self._is_authenticated(): return self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
            day_key = parsed.path.split("/")[-1]
            self._send_json(HTTPStatus.OK, ad_admirer_drops(day_key))
            return

        if parsed.path.startswith("/api/"):
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            self._handle_list(parsed.path)
            return

        self.send_error(HTTPStatus.NOT_FOUND, "Not Found")

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)

        if parsed.path == "/auth/login":
            self._handle_login()
            return
        if parsed.path == "/auth/logout":
            self._handle_logout()
            return
        if parsed.path == "/api/chat/send":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            payload = self._read_json()
            from_person = str(payload.get("from_person", "")).strip()
            message = str(payload.get("message", "")).strip()
            reply_to = payload.get("reply_to")
            if not from_person or not message:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "from_person and message required"})
                return
            new_id = chat_send(from_person, message, int(reply_to) if reply_to else None)
            self._send_json(HTTPStatus.CREATED, {"id": new_id})
            return
        if parsed.path == "/api/chat/read":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            payload = self._read_json()
            reader = str(payload.get("person", "")).strip()
            count = chat_mark_read(reader)
            self._send_json(HTTPStatus.OK, {"marked": count})
            return
        if parsed.path == "/api/chat/typing":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            payload = self._read_json()
            person = str(payload.get("person", "")).strip()
            if person:
                chat_typing_update(person)
            self._send_json(HTTPStatus.OK, {"ok": True})
            return
        if parsed.path == "/api/chat/react":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            payload = self._read_json()
            msg_id = int(payload.get("id", 0))
            emoji = str(payload.get("emoji", "")).strip()
            if msg_id and emoji:
                chat_react(msg_id, emoji)
            self._send_json(HTTPStatus.OK, {"ok": True})
            return
        if parsed.path.startswith("/api/chat/") and parsed.path.endswith("/delete"):
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            self._read_json()
            parts = parsed.path.split("/")
            try:
                msg_id = int(parts[3])
            except (IndexError, ValueError):
                self.send_error(HTTPStatus.NOT_FOUND, "Not Found")
                return
            chat_delete(msg_id)
            self._send_json(HTTPStatus.OK, {"deleted": msg_id})
            return
        if parsed.path == "/api/photos/upload":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            payload = self._read_json()
            data_url = str(payload.get("data", ""))
            if "," not in data_url:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid image data"})
                return
            header, b64data = data_url.split(",", 1)
            ext = "webp" if "webp" in header else "jpg"
            fname = f"{uuid.uuid4().hex[:12]}.{ext}"
            img_bytes = base64.b64decode(b64data)
            (PHOTOS_DIR / fname).write_bytes(img_bytes)
            self._send_json(HTTPStatus.CREATED, {"url": "/photos/" + fname, "name": fname})
            return
        if parsed.path == "/api/export":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            self._send_json(HTTPStatus.OK, export_payload())
            return
        if parsed.path == "/api/game_rounds":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            payload = self._read_json()
            game_type = str(payload.get("game_type", "")).strip()
            mode = str(payload.get("mode", "")).strip()
            question = str(payload.get("question", "")).strip()
            started_by = str(payload.get("started_by", "")).strip()
            answer = str(payload.get("starter_answer", "")).strip()
            is_daily = str(payload.get("is_daily", "")).strip()
            if not all([game_type, mode, question, started_by, answer]):
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "All fields required"})
                return
            new_id = game_round_create(game_type, mode, question, started_by, answer, is_daily)
            self._send_json(HTTPStatus.CREATED, {"id": new_id})
            return
        if parsed.path.startswith("/api/game_rounds/") and parsed.path.endswith("/answer"):
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            parts = parsed.path.split("/")
            try:
                round_id = int(parts[3])
            except (IndexError, ValueError):
                self.send_error(HTTPStatus.NOT_FOUND, "Not Found")
                return
            payload = self._read_json()
            answer = str(payload.get("partner_answer", "")).strip()
            if not answer:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Answer is required"})
                return
            ok = game_round_answer(round_id, answer)
            self._send_json(HTTPStatus.OK, {"answered": ok})
            return
        if parsed.path.startswith("/api/game_rounds/") and parsed.path.endswith("/react"):
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            parts = parsed.path.split("/")
            try:
                round_id = int(parts[3])
            except (IndexError, ValueError):
                self.send_error(HTTPStatus.NOT_FOUND, "Not Found")
                return
            payload = self._read_json()
            person = str(payload.get("person", "")).strip()
            emoji = str(payload.get("emoji", "")).strip()
            if not person or not emoji:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "person and emoji required"})
                return
            ok = game_round_react(round_id, person, emoji)
            self._send_json(HTTPStatus.OK, {"reacted": ok})
            return
        if parsed.path.startswith("/api/game_rounds/") and parsed.path.endswith("/delete"):
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            self._read_json()
            parts = parsed.path.split("/")
            try:
                round_id = int(parts[3])
            except (IndexError, ValueError):
                self.send_error(HTTPStatus.NOT_FOUND, "Not Found")
                return
            game_round_delete(round_id)
            self._send_json(HTTPStatus.OK, {"deleted": round_id})
            return
        if parsed.path == "/api/love_letters":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            payload = self._read_json()
            from_person = str(payload.get("from_person", "")).strip()
            to_person = str(payload.get("to_person", "")).strip()
            message = str(payload.get("message", "")).strip()
            deliver_date = str(payload.get("deliver_date", "")).strip()
            if not all([from_person, to_person, message, deliver_date]):
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "All fields required"})
                return
            new_id = love_letter_create(from_person, to_person, message, deliver_date)
            self._send_json(HTTPStatus.CREATED, {"id": new_id})
            return
        if parsed.path.startswith("/api/love_letters/") and parsed.path.endswith("/open"):
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            parts = parsed.path.split("/")
            try:
                letter_id = int(parts[3])
            except (IndexError, ValueError):
                self.send_error(HTTPStatus.NOT_FOUND, "Not Found")
                return
            payload = self._read_json()
            person = str(payload.get("person", "")).strip()
            ok = love_letter_open(letter_id, person)
            self._send_json(HTTPStatus.OK, {"opened": ok})
            return
        if parsed.path.startswith("/api/love_letters/") and parsed.path.endswith("/delete"):
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            self._read_json()
            parts = parsed.path.split("/")
            try:
                letter_id = int(parts[3])
            except (IndexError, ValueError):
                self.send_error(HTTPStatus.NOT_FOUND, "Not Found")
                return
            love_letter_delete(letter_id)
            self._send_json(HTTPStatus.OK, {"deleted": letter_id})
            return
        if parsed.path == "/api/mood_sync/tap":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            payload = self._read_json()
            person = str(payload.get("person", "")).strip()
            mood = str(payload.get("mood", "")).strip()
            if not person or not mood:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "person and mood required"})
                return
            result = mood_sync_tap(person, mood)
            self._send_json(HTTPStatus.OK, result)
            return
        if parsed.path == "/api/tonight_vibe/set":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            payload = self._read_json()
            person = str(payload.get("person", "")).strip()
            level = str(payload.get("level", "")).strip()
            if not person or not level:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "person and level required"})
                return
            result = vibe_set(person, level)
            self._send_json(HTTPStatus.OK, result)
            return
        # ── Dares POST routes ──
        if parsed.path == "/api/dares":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            payload = self._read_json()
            if not payload.get("from_person") or not payload.get("dare_text"):
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "from_person and dare_text required"})
                return
            new_id = dare_create(payload)
            self._send_json(HTTPStatus.OK, {"id": new_id})
            return
        if parsed.path.startswith("/api/dares/") and parsed.path.endswith("/accept"):
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            dare_id = int(parsed.path.split("/")[3])
            dare_update_status(dare_id, "accepted")
            self._send_json(HTTPStatus.OK, {"ok": True})
            return
        if parsed.path.startswith("/api/dares/") and parsed.path.endswith("/complete"):
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            dare_id = int(parsed.path.split("/")[3])
            payload = self._read_json()
            dare_update_status(dare_id, "completed", payload.get("proof_note", ""))
            self._send_json(HTTPStatus.OK, {"ok": True})
            return
        if parsed.path.startswith("/api/dares/") and parsed.path.endswith("/decline"):
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            dare_id = int(parsed.path.split("/")[3])
            dare_update_status(dare_id, "declined")
            self._send_json(HTTPStatus.OK, {"ok": True})
            return
        if parsed.path.startswith("/api/dares/") and parsed.path.endswith("/delete"):
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            dare_id = int(parsed.path.split("/")[3])
            with db_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("DELETE FROM dare_entries WHERE id = %s AND status = 'pending'", [dare_id])
                conn.commit()
            self._send_json(HTTPStatus.OK, {"ok": True})
            return
        if parsed.path == "/api/dare_rewards":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            payload = self._read_json()
            if not payload.get("title") or not payload.get("created_by"):
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "title and created_by required"})
                return
            new_id = dare_reward_create(payload)
            self._send_json(HTTPStatus.OK, {"id": new_id})
            return
        if parsed.path.startswith("/api/dare_rewards/") and parsed.path.endswith("/redeem"):
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            reward_id = int(parsed.path.split("/")[3])
            payload = self._read_json()
            ok = dare_reward_redeem(reward_id, payload.get("person", ""))
            self._send_json(HTTPStatus.OK, {"ok": ok})
            return
        if parsed.path.startswith("/api/dare_rewards/") and parsed.path.endswith("/delete"):
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            reward_id = int(parsed.path.split("/")[3])
            with db_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("DELETE FROM dare_rewards WHERE id = %s AND redeemed_by = ''", [reward_id])
                conn.commit()
            self._send_json(HTTPStatus.OK, {"ok": True})
            return
        if parsed.path == "/api/compliment_jar":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            payload = self._read_json()
            from_person = str(payload.get("from_person", "")).strip()
            to_person = str(payload.get("to_person", "")).strip()
            message = str(payload.get("message", "")).strip()
            if not all([from_person, to_person, message]):
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "All fields required"})
                return
            new_id = compliment_jar_add(from_person, to_person, message)
            self._send_json(HTTPStatus.CREATED, {"id": new_id})
            return
        if parsed.path.startswith("/api/compliment_jar/") and parsed.path.endswith("/delete"):
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            self._read_json()
            parts = parsed.path.split("/")
            try:
                cid = int(parts[3])
            except (IndexError, ValueError):
                self.send_error(HTTPStatus.NOT_FOUND, "Not Found")
                return
            compliment_jar_delete(cid)
            self._send_json(HTTPStatus.OK, {"deleted": cid})
            return
        # ── Relationship Counter POST ────────────────────────────────────
        if parsed.path == "/api/relationship_counter":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            payload = self._read_json()
            together_since = str(payload.get("together_since", "")).strip()
            label = str(payload.get("label", "")).strip()
            created_by = str(payload.get("created_by", "")).strip()
            if not together_since:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "together_since is required"})
                return
            new_id = relationship_counter_upsert(together_since, label, created_by)
            self._send_json(HTTPStatus.CREATED, {"id": new_id})
            return
        # ── Milestones POST ───────────────────────────────────────────────
        if parsed.path == "/api/milestones":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            payload = self._read_json()
            title = str(payload.get("title", "")).strip()
            emoji = str(payload.get("emoji", "")).strip()
            milestone_date = str(payload.get("milestone_date", "")).strip()
            note = str(payload.get("note", "")).strip()
            completed = bool(payload.get("completed", False))
            sort_order = int(payload.get("sort_order", 0))
            if not title:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Title is required"})
                return
            new_id = milestone_create(title, emoji, milestone_date, note, completed, sort_order)
            self._send_json(HTTPStatus.CREATED, {"id": new_id})
            return
        if parsed.path.startswith("/api/milestones/") and parsed.path.endswith("/toggle"):
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            self._read_json()
            parts = parsed.path.split("/")
            try:
                mid = int(parts[3])
            except (IndexError, ValueError):
                self.send_error(HTTPStatus.NOT_FOUND, "Not Found")
                return
            result = milestone_toggle(mid)
            if "error" in result:
                self._send_json(HTTPStatus.NOT_FOUND, result)
            else:
                self._send_json(HTTPStatus.OK, result)
            return
        if parsed.path.startswith("/api/milestones/") and parsed.path.endswith("/update"):
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            payload = self._read_json()
            parts = parsed.path.split("/")
            try:
                mid = int(parts[3])
            except (IndexError, ValueError):
                self.send_error(HTTPStatus.NOT_FOUND, "Not Found")
                return
            result = milestone_update(mid, str(payload.get("milestone_date", "")), str(payload.get("note", "")))
            if "error" in result:
                self._send_json(HTTPStatus.NOT_FOUND, result)
            else:
                self._send_json(HTTPStatus.OK, result)
            return
        if parsed.path.startswith("/api/milestones/") and parsed.path.endswith("/delete"):
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            self._read_json()
            parts = parsed.path.split("/")
            try:
                mid = int(parts[3])
            except (IndexError, ValueError):
                self.send_error(HTTPStatus.NOT_FOUND, "Not Found")
                return
            milestone_delete(mid)
            self._send_json(HTTPStatus.OK, {"deleted": mid})
            return
        # ── Partner Intel POST ────────────────────────────────────────────
        if parsed.path == "/api/partner_intel":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            payload = self._read_json()
            category = str(payload.get("category", "")).strip()
            label = str(payload.get("label", "")).strip()
            j_value = str(payload.get("j_value", "")).strip()
            a_value = str(payload.get("a_value", "")).strip()
            if not category or not label:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "category and label are required"})
                return
            new_id = partner_intel_create(category, label, j_value, a_value)
            self._send_json(HTTPStatus.CREATED, {"id": new_id})
            return
        if parsed.path.startswith("/api/partner_intel/") and parsed.path.endswith("/update"):
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            parts = parsed.path.split("/")
            try:
                pid = int(parts[3])
            except (IndexError, ValueError):
                self.send_error(HTTPStatus.NOT_FOUND, "Not Found")
                return
            payload = self._read_json()
            j_value = payload.get("j_value")
            a_value = payload.get("a_value")
            if j_value is not None:
                j_value = str(j_value).strip()
            if a_value is not None:
                a_value = str(a_value).strip()
            ok = partner_intel_update(pid, j_value, a_value)
            self._send_json(HTTPStatus.OK, {"updated": ok})
            return
        if parsed.path.startswith("/api/partner_intel/") and parsed.path.endswith("/delete"):
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            self._read_json()
            parts = parsed.path.split("/")
            try:
                pid = int(parts[3])
            except (IndexError, ValueError):
                self.send_error(HTTPStatus.NOT_FOUND, "Not Found")
                return
            partner_intel_delete(pid)
            self._send_json(HTTPStatus.OK, {"deleted": pid})
            return
        # ── Important Dates POST ──────────────────────────────────────────
        if parsed.path == "/api/important_dates":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            payload = self._read_json()
            title = str(payload.get("title", "")).strip()
            emoji = str(payload.get("emoji", "")).strip()
            event_date = str(payload.get("event_date", "")).strip()
            recurring = bool(payload.get("recurring", True))
            remind_days = int(payload.get("remind_days", 7))
            if not title or not event_date:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "title and event_date are required"})
                return
            new_id = important_date_create(title, emoji, event_date, recurring, remind_days)
            self._send_json(HTTPStatus.CREATED, {"id": new_id})
            return
        if parsed.path.startswith("/api/important_dates/") and parsed.path.endswith("/delete"):
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            self._read_json()
            parts = parsed.path.split("/")
            try:
                did = int(parts[3])
            except (IndexError, ValueError):
                self.send_error(HTTPStatus.NOT_FOUND, "Not Found")
                return
            important_date_delete(did)
            self._send_json(HTTPStatus.OK, {"deleted": did})
            return
        # ── Date Ideas v2 POST ────────────────────────────────────────────
        if parsed.path == "/api/date_ideas_v2":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            payload = self._read_json()
            title = str(payload.get("title", "")).strip()
            description = str(payload.get("description", "")).strip()
            category = str(payload.get("category", "")).strip()
            cost = str(payload.get("cost", "")).strip()
            duration = str(payload.get("duration", "")).strip()
            if not title:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "title is required"})
                return
            new_id = date_idea_v2_create(title, description, category, cost, duration)
            self._send_json(HTTPStatus.CREATED, {"id": new_id})
            return
        if parsed.path.startswith("/api/date_ideas_v2/") and parsed.path.endswith("/done"):
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            parts = parsed.path.split("/")
            try:
                did = int(parts[3])
            except (IndexError, ValueError):
                self.send_error(HTTPStatus.NOT_FOUND, "Not Found")
                return
            payload = self._read_json()
            rating = int(payload.get("rating", 0))
            ok = date_idea_v2_done(did, rating)
            self._send_json(HTTPStatus.OK, {"done": ok})
            return
        if parsed.path.startswith("/api/date_ideas_v2/") and parsed.path.endswith("/delete"):
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            self._read_json()
            parts = parsed.path.split("/")
            try:
                did = int(parts[3])
            except (IndexError, ValueError):
                self.send_error(HTTPStatus.NOT_FOUND, "Not Found")
                return
            date_idea_v2_delete(did)
            self._send_json(HTTPStatus.OK, {"deleted": did})
            return
        # ── Countdowns POST ───────────────────────────────────────────────
        if parsed.path == "/api/countdowns":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            payload = self._read_json()
            title = str(payload.get("title", "")).strip()
            emoji = str(payload.get("emoji", "")).strip()
            target_date = str(payload.get("target_date", "")).strip()
            created_by = str(payload.get("created_by", "")).strip()
            if not title or not target_date:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Title and target date required"})
                return
            new_id = countdown_create(title, emoji, target_date, created_by)
            self._send_json(HTTPStatus.CREATED, {"id": new_id})
            return
        if parsed.path.startswith("/api/countdowns/") and parsed.path.endswith("/delete"):
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            self._read_json()
            parts = parsed.path.split("/")
            try:
                cid = int(parts[3])
            except (IndexError, ValueError):
                self.send_error(HTTPStatus.NOT_FOUND, "Not Found")
                return
            countdown_delete(cid)
            self._send_json(HTTPStatus.OK, {"deleted": cid})
            return
        # ── After Dark POST routes (must be before generic /api/ catch-all) ──
        if parsed.path.startswith("/api/ad/"):
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            payload = self._read_json()
            if parsed.path == "/api/ad/scenes":
                self._send_json(HTTPStatus.CREATED, {"id": ad_scene_create(payload)})
                return
            if parsed.path.startswith("/api/ad/scenes/") and parsed.path.endswith("/message"):
                sid = int(parsed.path.split("/")[4])
                self._send_json(HTTPStatus.CREATED, {"id": ad_scene_msg_create(sid, payload)})
                return
            if parsed.path.startswith("/api/ad/scenes/") and parsed.path.endswith("/end"):
                sid = int(parsed.path.split("/")[4])
                self._send_json(HTTPStatus.OK, ad_scene_end(sid))
                return
            if parsed.path.startswith("/api/ad/scenes/") and parsed.path.endswith("/twist"):
                sid = int(parsed.path.split("/")[4])
                self._send_json(HTTPStatus.OK, ad_scene_twist(sid))
                return
            if parsed.path.startswith("/api/ad/scenes/") and parsed.path.endswith("/typing"):
                sid = int(parsed.path.split("/")[4])
                ad_scene_typing_update(sid, payload.get("person", ""))
                self._send_json(HTTPStatus.OK, {"ok": True})
                return
            if parsed.path.startswith("/api/ad/scenes/") and parsed.path.endswith("/react"):
                # /api/ad/scenes/{scene_id}/react  with msg_id in payload
                mid = int(payload["msg_id"])
                self._send_json(HTTPStatus.OK, ad_scene_react(mid, payload.get("emoji", "")))
                return
            if parsed.path.startswith("/api/ad/scenes/") and parsed.path.endswith("/burn"):
                sid = int(parsed.path.split("/")[4])
                self._send_json(HTTPStatus.OK, ad_scene_burn(sid))
                return
            if parsed.path.startswith("/api/ad/scenes/") and parsed.path.endswith("/archive"):
                sid = int(parsed.path.split("/")[4])
                self._send_json(HTTPStatus.OK, ad_scene_archive(sid, payload.get("title", "")))
                return
            if parsed.path == "/api/ad/diary":
                self._send_json(HTTPStatus.CREATED, {"id": ad_diary_create(payload)})
                return
            if parsed.path.startswith("/api/ad/diary/") and parsed.path.endswith("/unlock"):
                did = int(parsed.path.split("/")[4])
                self._send_json(HTTPStatus.OK, ad_diary_unlock(did, payload.get("dare_response","")))
                return
            if parsed.path == "/api/ad/classifieds":
                self._send_json(HTTPStatus.CREATED, {"id": ad_classified_create(payload)})
                return
            if parsed.path.startswith("/api/ad/classifieds/") and parsed.path.endswith("/apply"):
                cid = int(parsed.path.split("/")[4])
                self._send_json(HTTPStatus.OK, ad_classified_apply(cid, payload))
                return
            if parsed.path.startswith("/api/ad/classifieds/") and parsed.path.endswith("/reveal"):
                cid = int(parsed.path.split("/")[4])
                self._send_json(HTTPStatus.OK, ad_classified_reveal(cid))
                return
            if parsed.path.startswith("/api/ad/classifieds/") and parsed.path.endswith("/hire"):
                cid = int(parsed.path.split("/")[4])
                self._send_json(HTTPStatus.OK, ad_classified_hire(cid))
                return
            if parsed.path == "/api/ad/contracts":
                self._send_json(HTTPStatus.CREATED, {"id": ad_contract_create(payload)})
                return
            if parsed.path.startswith("/api/ad/contracts/") and parsed.path.endswith("/items"):
                cid = int(parsed.path.split("/")[4])
                self._send_json(HTTPStatus.CREATED, {"id": ad_contract_item_add(cid, payload)})
                return
            if parsed.path.startswith("/api/ad/contracts/") and parsed.path.endswith("/zone"):
                iid = int(payload["item_id"])
                self._send_json(HTTPStatus.OK, ad_contract_item_zone(iid, payload["person"], payload["zone"]))
                return
            if parsed.path.startswith("/api/ad/contracts/") and parsed.path.endswith("/sign"):
                cid = int(parsed.path.split("/")[4])
                self._send_json(HTTPStatus.OK, ad_contract_sign(cid, payload["person"]))
                return
            if parsed.path == "/api/ad/profiles":
                self._send_json(HTTPStatus.CREATED, {"id": ad_profile_create(payload)})
                return
            if parsed.path == "/api/ad/swipes":
                self._send_json(HTTPStatus.CREATED, {"id": ad_swipe(payload)})
                return
            if parsed.path == "/api/ad/admirer/days":
                self._send_json(HTTPStatus.CREATED, ad_admirer_day_create(payload))
                return
            if parsed.path == "/api/ad/admirer/drops":
                self._send_json(HTTPStatus.CREATED, ad_admirer_drop(payload))
                return

        if parsed.path.startswith("/api/") and parsed.path.endswith("/delete"):
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            self._handle_delete_via_post(parsed.path)
            return
        if parsed.path.startswith("/api/"):
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            self._handle_create(parsed.path)
            return

        self.send_error(HTTPStatus.NOT_FOUND, "Not Found")

    def do_PUT(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if not self._is_authenticated():
            self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
            return
        if parsed.path.startswith("/api/"):
            self._handle_update(parsed.path)
            return
        self.send_error(HTTPStatus.NOT_FOUND, "Not Found")

    def do_DELETE(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if not self._is_authenticated():
            self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
            return
        if parsed.path.startswith("/api/"):
            self._handle_delete(parsed.path)
            return
        self.send_error(HTTPStatus.NOT_FOUND, "Not Found")

    def log_message(self, fmt: str, *args) -> None:
        print(fmt % args, flush=True)

    def _serve_index(self) -> None:
        """Serve index.html with inline cache-bust timestamp."""
        if not INDEX_PATH.exists():
            self.send_error(HTTPStatus.NOT_FOUND, "Not Found")
            return
        content = INDEX_PATH.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate, max-age=0")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        self.send_header("ETag", f'"{int(INDEX_PATH.stat().st_mtime)}-{len(content)}"')
        self.end_headers()
        self.wfile.write(content)

    def _serve_static(self, path: Path, content_type: str) -> None:
        if not path.exists():
            self.send_error(HTTPStatus.NOT_FOUND, "Not Found")
            return
        content = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        if path.name in ("sw.js", "index.html"):
            self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
            self.send_header("Pragma", "no-cache")
            self.send_header("Expires", "0")
        self.end_headers()
        self.wfile.write(content)

    def _read_json(self) -> dict[str, str]:
        length = int(self.headers.get("Content-Length", "0"))
        payload = self.rfile.read(length) if length else b"{}"
        return json.loads(payload.decode("utf-8"))

    def _cookies(self) -> SimpleCookie[str]:
        cookie = SimpleCookie()
        cookie.load(self.headers.get("Cookie", ""))
        return cookie

    def _is_authenticated(self) -> bool:
        if not APP_PASSWORD:
            return True
        cookie = self._cookies()
        token = cookie.get("rel_app_auth")
        return bool(token and token.value == SESSION_TOKEN)

    def _send_json(self, status: HTTPStatus, payload: object) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self._cors_headers()
        self.end_headers()
        self.wfile.write(body)

    def _section_from_path(self, path: str) -> str | None:
        section = path.removeprefix("/api/").strip("/")
        return section if section in SECTIONS else None

    def _section_and_id_from_path(self, path: str) -> tuple[str | None, int | None]:
        parts = path.removeprefix("/api/").strip("/").split("/")
        if len(parts) != 2 or parts[0] not in SECTIONS:
            return None, None
        try:
            return parts[0], int(parts[1])
        except ValueError:
            return None, None

    def _section_and_id_from_delete_post_path(self, path: str) -> tuple[str | None, int | None]:
        parts = path.removeprefix("/api/").strip("/").split("/")
        if len(parts) != 3 or parts[0] not in SECTIONS or parts[2] != "delete":
            return None, None
        try:
            return parts[0], int(parts[1])
        except ValueError:
            return None, None

    def _validate_payload(self, section: str, values: list[str]) -> str | None:
        for index, message in SECTIONS[section]["required"].items():
            if not values[index]:
                return message
        return None

    def _handle_login(self) -> None:
        if not APP_PASSWORD:
            self._send_json(HTTPStatus.OK, {"authenticated": True})
            return
        payload = self._read_json()
        if str(payload.get("password", "")) != APP_PASSWORD:
            self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Wrong password"})
            return
        body = json.dumps({"authenticated": True}).encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Set-Cookie", f"rel_app_auth={SESSION_TOKEN}; HttpOnly; Path=/; SameSite=Lax")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _handle_logout(self) -> None:
        body = json.dumps({"authenticated": False}).encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Set-Cookie", "rel_app_auth=; HttpOnly; Path=/; SameSite=Lax; Max-Age=0")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _handle_list(self, path: str) -> None:
        section = self._section_from_path(path)
        if not section:
            self.send_error(HTTPStatus.NOT_FOUND, "Unknown section")
            return
        parsed = urlparse(self.path)
        qs = parse_qs(parsed.query)
        limit = int(qs.get("limit", [0])[0])
        self._send_json(HTTPStatus.OK, fetch_rows(section, limit=limit))

    def _handle_create(self, path: str) -> None:
        section = self._section_from_path(path)
        if not section:
            self.send_error(HTTPStatus.NOT_FOUND, "Unknown section")
            return

        config = SECTIONS[section]
        payload = self._read_json()
        values = [str(payload.get(field, "")).strip() for field in config["fields"]]
        error = self._validate_payload(section, values)
        if error:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": error})
            return

        self._send_json(HTTPStatus.CREATED, {"id": insert_row(section, values)})

    def _handle_update(self, path: str) -> None:
        section, row_id = self._section_and_id_from_path(path)
        if not section or not row_id:
            self.send_error(HTTPStatus.NOT_FOUND, "Unknown section")
            return
        config = SECTIONS[section]
        payload = self._read_json()
        values = [str(payload.get(field, "")).strip() for field in config["fields"]]
        error = self._validate_payload(section, values)
        if error:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": error})
            return
        update_row(section, row_id, values)
        self._send_json(HTTPStatus.OK, {"id": row_id})

    def _handle_delete(self, path: str) -> None:
        if path.startswith("/api/photos/"):
            fname = path.removeprefix("/api/photos/")
            photo_path = PHOTOS_DIR / fname
            if photo_path.exists() and photo_path.parent == PHOTOS_DIR:
                photo_path.unlink()
                self._send_json(HTTPStatus.OK, {"deleted": fname})
            else:
                self.send_error(HTTPStatus.NOT_FOUND, "Photo not found")
            return
        section, row_id = self._section_and_id_from_path(path)
        if not section or not row_id:
            self.send_error(HTTPStatus.NOT_FOUND, "Unknown section")
            return
        delete_row(section, row_id)
        self._send_json(HTTPStatus.OK, {"deleted": row_id})

    def _handle_delete_via_post(self, path: str) -> None:
        self._read_json()  # consume POST body
        section, row_id = self._section_and_id_from_delete_post_path(path)
        if not section or not row_id:
            self.send_error(HTTPStatus.NOT_FOUND, "Unknown section")
            return
        delete_row(section, row_id)
        self._send_json(HTTPStatus.OK, {"deleted": row_id})


class ReusableHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True


def main() -> None:
    init_db()
    server = ReusableHTTPServer((APP_HOST, APP_PORT), RelationshipHandler)
    print(f"Relationship app running at http://{APP_HOST}:{APP_PORT} using postgres")
    server.serve_forever()


if __name__ == "__main__":
    main()

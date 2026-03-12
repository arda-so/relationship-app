from __future__ import annotations

import json
import os
import secrets
from contextlib import contextmanager
from datetime import datetime
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import psycopg
from psycopg.rows import dict_row


BASE_DIR = Path(__file__).resolve().parent
INDEX_PATH = BASE_DIR / "index.html"
MANIFEST_PATH = BASE_DIR / "manifest.webmanifest"
SW_PATH = BASE_DIR / "sw.js"
ICON_PATH = BASE_DIR / "icon.svg"

DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
PG_DATABASE = os.environ.get("REL_APP_PG_DB", "relationship_app").strip()
APP_PASSWORD = os.environ.get("REL_APP_PASSWORD", "Arda2035").strip()
SESSION_TOKEN = secrets.token_urlsafe(24) if APP_PASSWORD else ""
APP_HOST = os.environ.get("REL_APP_HOST", "127.0.0.1")
APP_PORT = int(os.environ.get("PORT") or os.environ.get("REL_APP_PORT", "8042"))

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
        ],
        "required": {},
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
    ]


def fetch_rows(section: str) -> list[dict[str, str]]:
    config = SECTIONS[section]
    fields = ", ".join(["id", "created_at", *config["fields"]])
    query = f"SELECT {fields} FROM {config['table']} ORDER BY id DESC"
    with db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(query)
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


def now_iso() -> str:
    return datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


class RelationshipHandler(BaseHTTPRequestHandler):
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
        if parsed.path == "/api/dashboard":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            self._send_json(HTTPStatus.OK, dashboard_payload())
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
        if parsed.path == "/api/export":
            if not self._is_authenticated():
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
                return
            self._send_json(HTTPStatus.OK, export_payload())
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
        return

    def _serve_index(self) -> None:
        self._serve_static(INDEX_PATH, "text/html; charset=utf-8")

    def _serve_static(self, path: Path, content_type: str) -> None:
        if not path.exists():
            self.send_error(HTTPStatus.NOT_FOUND, "Not Found")
            return
        content = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        if path.name == "sw.js":
            self.send_header("Cache-Control", "no-cache")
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
        self._send_json(HTTPStatus.OK, fetch_rows(section))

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
        section, row_id = self._section_and_id_from_path(path)
        if not section or not row_id:
            self.send_error(HTTPStatus.NOT_FOUND, "Unknown section")
            return
        delete_row(section, row_id)
        self._send_json(HTTPStatus.OK, {"deleted": row_id})


def main() -> None:
    init_db()
    server = ThreadingHTTPServer((APP_HOST, APP_PORT), RelationshipHandler)
    print(f"Relationship app running at http://{APP_HOST}:{APP_PORT} using postgres")
    server.serve_forever()


if __name__ == "__main__":
    main()

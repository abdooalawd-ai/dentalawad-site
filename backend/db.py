"""SQLite database helpers for the clinic admin panel."""
from __future__ import annotations

import os
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable

from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get("DATA_DIR") or os.path.join(BASE_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "clinic.db")

# Syria uses UTC+3 year-round (permanent DST since 2022).
CLINIC_TZ = timezone(timedelta(hours=3))


def now_utc() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def now_clinic() -> datetime:
    return datetime.now(CLINIC_TZ)


def today_clinic() -> str:
    return now_clinic().strftime("%Y-%m-%d")


def add_days_iso(days: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=days)).replace(microsecond=0).isoformat()


_SEARCH_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_SEARCH_DIACRITICS = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")
_SEARCH_LETTERS = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ؤ": "و", "ئ": "ي", "ى": "ي", "ة": "ه", "ۀ": "ه", "ک": "ك", "ی": "ي"})


def normalize_search_text(value: Any) -> str:
    """Normalize Arabic/Latin text for forgiving name and code search."""
    text = str(value or "").translate(_SEARCH_DIGITS)
    text = _SEARCH_DIACRITICS.sub("", text)
    text = text.translate(_SEARCH_LETTERS)
    return re.sub(r"\s+", " ", text).strip().lower()


def search_tokens(value: str) -> list[str]:
    return [token for token in normalize_search_text(value).split(" ") if token][:8]


def search_digits(value: str) -> str:
    """Turn a phone-like query into international digits; return '' for text queries."""
    text = str(value or "").translate(_SEARCH_DIGITS).strip()
    if not text or not re.fullmatch(r"[\d\s+().\-]+", text):
        return ""
    digits = re.sub(r"\D", "", text)
    if not digits:
        return ""
    if digits.startswith("00"):
        digits = digits[2:]
    if digits.startswith("0") and len(digits) >= 3:
        digits = "963" + digits[1:]
    return digits


def connect() -> sqlite3.Connection:
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 8000")
    conn.create_function("ar_norm", 1, normalize_search_text, deterministic=True)
    return conn


SCHEMA = """
CREATE TABLE IF NOT EXISTS admin_users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    password_version INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS patients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL DEFAULT '',
    full_name TEXT NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    phone_norm TEXT NOT NULL DEFAULT '',
    gender TEXT NOT NULL DEFAULT '',
    birth_date TEXT NOT NULL DEFAULT '',
    address TEXT NOT NULL DEFAULT '',
    allergies TEXT NOT NULL DEFAULT '',
    medical_notes TEXT NOT NULL DEFAULT '',
    dental_notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_patients_phone_norm ON patients(phone_norm);
CREATE INDEX IF NOT EXISTS idx_patients_name ON patients(full_name);

CREATE TABLE IF NOT EXISTS appointments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER REFERENCES patients(id) ON DELETE SET NULL,
    patient_name TEXT NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    service TEXT NOT NULL DEFAULT '',
    date TEXT NOT NULL,
    time TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending',
    source TEXT NOT NULL DEFAULT 'admin',
    source_ref TEXT UNIQUE,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_appointments_date ON appointments(date);
CREATE INDEX IF NOT EXISTS idx_appointments_status ON appointments(status);
CREATE INDEX IF NOT EXISTS idx_appointments_patient ON appointments(patient_id);

CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    appointment_id INTEGER REFERENCES appointments(id) ON DELETE SET NULL,
    title TEXT NOT NULL DEFAULT 'تقرير طبي',
    visit_date TEXT NOT NULL,
    complaint TEXT NOT NULL DEFAULT '',
    diagnosis TEXT NOT NULL DEFAULT '',
    treatment TEXT NOT NULL DEFAULT '',
    medications TEXT NOT NULL DEFAULT '',
    follow_up TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    doctor_name TEXT NOT NULL DEFAULT 'د. عبدالله عبد الحكيم العوض',
    share_token TEXT UNIQUE,
    share_expires_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_reports_patient ON reports(patient_id);

CREATE TABLE IF NOT EXISTS patient_images (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    filename TEXT NOT NULL,
    original_name TEXT NOT NULL DEFAULT '',
    mime TEXT NOT NULL DEFAULT 'image/jpeg',
    size INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_patient_images_patient ON patient_images(patient_id);

CREATE TABLE IF NOT EXISTS whatsapp_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    wa_message_id TEXT UNIQUE,
    phone TEXT NOT NULL DEFAULT '',
    profile_name TEXT NOT NULL DEFAULT '',
    direction TEXT NOT NULL DEFAULT 'in',
    body TEXT NOT NULL DEFAULT '',
    msg_type TEXT NOT NULL DEFAULT 'text',
    status TEXT NOT NULL DEFAULT 'received',
    is_auto INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_whatsapp_created ON whatsapp_messages(created_at);
CREATE INDEX IF NOT EXISTS idx_whatsapp_phone ON whatsapp_messages(phone, created_at);

CREATE TABLE IF NOT EXISTS login_attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ip TEXT NOT NULL,
    attempted_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_login_attempts_ip ON login_attempts(ip, attempted_at);

CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS push_subscriptions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    endpoint TEXT NOT NULL UNIQUE,
    p256dh TEXT NOT NULL DEFAULT '',
    auth TEXT NOT NULL DEFAULT '',
    user_agent TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""

APPOINTMENT_STATUSES = ("pending", "confirmed", "completed", "cancelled")


def init_db() -> None:
    conn = connect()
    try:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(SCHEMA)
        conn.commit()
    finally:
        conn.close()


def seed_admin() -> None:
    """Create the first admin user from env vars when the users table is empty."""
    conn = connect()
    try:
        count = conn.execute("SELECT COUNT(*) AS c FROM admin_users").fetchone()["c"]
        if count:
            return
        username = (os.environ.get("ADMIN_USERNAME") or "doctor").strip()
        password = os.environ.get("ADMIN_PASSWORD") or ""
        if not password:
            print("WARNING: ADMIN_PASSWORD is not set; admin login is disabled until it is configured.", flush=True)
            return
        now = now_utc()
        conn.execute(
            "INSERT INTO admin_users (username, password_hash, password_version, created_at, updated_at) VALUES (?, ?, 1, ?, ?)",
            (username, generate_password_hash(password, method="pbkdf2:sha256:600000"), now, now),
        )
        conn.commit()
        print(f"Seeded admin user: {username}", flush=True)
    finally:
        conn.close()


def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    return dict(row) if row is not None else None


def rows_to_list(rows: Iterable[sqlite3.Row]) -> list[dict[str, Any]]:
    return [dict(r) for r in rows]


def normalize_phone(raw: str) -> str:
    """Return international digits (e.g. 963932480595, 905321234567) or ''."""
    value = str(raw or "").strip()
    if not value:
        return ""
    digits = re.sub(r"\D", "", value)
    if not digits:
        return ""
    has_plus = value.startswith("+")
    has_00 = value.startswith("00")
    if has_plus or has_00:
        if has_00:
            digits = digits[2:]
        if 8 <= len(digits) <= 15 and not digits.startswith("0"):
            return digits
        return ""
    if digits.startswith("963"):
        return digits if 11 <= len(digits) <= 13 else ""
    if digits.startswith("0"):
        local = digits.lstrip("0")
        return "963" + local if 8 <= len(local) <= 10 else ""
    if re.fullmatch(r"9\d{8}", digits):
        return "963" + digits
    if 10 <= len(digits) <= 15:
        return digits
    return ""


def pretty_phone(raw: str) -> str:
    raw = str(raw or "").strip()
    norm = normalize_phone(raw)
    if not norm:
        return raw
    if norm.startswith("963"):
        local = norm[3:]
        if len(local) == 9:
            return f"+963 {local[:3]} {local[3:6]} {local[6:]}"
        return f"+963 {local}"
    return f"+{norm}"


def new_patient_code(conn: sqlite3.Connection, patient_id: int) -> str:
    return f"P-{patient_id:04d}"


def create_patient(conn: sqlite3.Connection, data: dict[str, Any]) -> dict[str, Any]:
    now = now_utc()
    phone = (data.get("phone") or "").strip()
    cur = conn.execute(
        """INSERT INTO patients (full_name, phone, phone_norm, gender, birth_date, address, allergies, medical_notes, dental_notes, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            (data.get("full_name") or "").strip(),
            phone,
            normalize_phone(phone),
            (data.get("gender") or "").strip(),
            (data.get("birth_date") or "").strip(),
            (data.get("address") or "").strip(),
            (data.get("allergies") or "").strip(),
            (data.get("medical_notes") or "").strip(),
            (data.get("dental_notes") or "").strip(),
            now,
            now,
        ),
    )
    patient_id = cur.lastrowid
    conn.execute("UPDATE patients SET code = ? WHERE id = ?", (new_patient_code(conn, patient_id), patient_id))
    conn.commit()
    return row_to_dict(conn.execute("SELECT * FROM patients WHERE id = ?", (patient_id,)).fetchone())  # type: ignore[return-value]


def find_or_create_patient(conn: sqlite3.Connection, name: str, phone: str) -> int:
    name = (name or "").strip() or "مريض"
    norm = normalize_phone(phone)
    if norm:
        existing = conn.execute("SELECT id FROM patients WHERE phone_norm = ? ORDER BY id LIMIT 1", (norm,)).fetchone()
        if existing:
            return int(existing["id"])
    patient = create_patient(conn, {"full_name": name, "phone": pretty_phone(phone)})
    return int(patient["id"])


def create_appointment(
    conn: sqlite3.Connection,
    *,
    patient_id: int | None,
    patient_name: str,
    phone: str,
    service: str,
    date: str,
    time: str,
    notes: str = "",
    status: str = "pending",
    source: str = "admin",
    source_ref: str | None = None,
    commit: bool = True,
) -> int:
    now = now_utc()
    cur = conn.execute(
        """INSERT INTO appointments (patient_id, patient_name, phone, service, date, time, notes, status, source, source_ref, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (patient_id, patient_name, phone, service, date, time, notes, status, source, source_ref, now, now),
    )
    if commit:
        conn.commit()
    return int(cur.lastrowid)


def get_setting(key: str, default: str = "") -> str:
    conn = connect()
    try:
        row = conn.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
        return str(row["value"]) if row else default
    finally:
        conn.close()


def set_setting(key: str, value: str) -> None:
    conn = connect()
    try:
        conn.execute(
            """INSERT INTO app_settings (key, value, updated_at) VALUES (?, ?, ?)
               ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at""",
            (key, str(value), now_utc()),
        )
        conn.commit()
    finally:
        conn.close()


def set_setting_if_absent(key: str, value: str) -> None:
    conn = connect()
    try:
        conn.execute(
            "INSERT OR IGNORE INTO app_settings (key, value, updated_at) VALUES (?, ?, ?)",
            (key, str(value), now_utc()),
        )
        conn.commit()
    finally:
        conn.close()


def delete_expired_login_attempts(conn: sqlite3.Connection) -> None:
    cutoff = (datetime.now(timezone.utc) - timedelta(minutes=15)).replace(microsecond=0).isoformat()
    conn.execute("DELETE FROM login_attempts WHERE attempted_at < ?", (cutoff,))
    conn.commit()

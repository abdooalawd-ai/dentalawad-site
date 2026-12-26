"""Clinic admin backend: auth, patients, appointments, reports + PDF sharing."""
from __future__ import annotations

import base64
import hashlib
import hmac
import io
import json
import os
import re
import secrets
import shutil
import sqlite3
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from functools import wraps
from typing import Any

from flask import Flask, Response, g, jsonify, make_response, render_template, request, send_file, send_from_directory, session
from PIL import Image, ImageOps, UnidentifiedImageError
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import check_password_hash, generate_password_hash

import db
from pdf_report import build_report_pdf

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def env_bool(name: str, default: bool) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


app = Flask(__name__, template_folder=os.path.join(BASE_DIR, "templates"), static_folder=None)

_secret = os.environ.get("SECRET_KEY")
if not _secret:
    _secret = secrets.token_urlsafe(48)
    print("WARNING: SECRET_KEY is not set; using an ephemeral key (sessions reset on restart).", flush=True)

try:
    SESSION_LIFETIME_DAYS = max(1, min(90, int(os.environ.get("SESSION_LIFETIME_DAYS") or "15")))
except ValueError:
    SESSION_LIFETIME_DAYS = 15

app.config.update(
    SECRET_KEY=_secret,
    SESSION_COOKIE_NAME="clinic_admin_session",
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=env_bool("SESSION_COOKIE_SECURE", True),
    PERMANENT_SESSION_LIFETIME=timedelta(days=SESSION_LIFETIME_DAYS),
    MAX_CONTENT_LENGTH=14 * 1024 * 1024,
    JSON_AS_ASCII=False,
)
app.json.ensure_ascii = False
try:
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=0)
except Exception:
    pass

SHARE_EXPIRY_DAYS = max(1, min(60, int(os.environ.get("SHARE_EXPIRY_DAYS") or "14")))
DOCTOR_NAME = os.environ.get("DOCTOR_NAME") or "د. عبدالله عبد الحكيم العوض"
PUBLIC_BASE_URL = (os.environ.get("PUBLIC_BASE_URL") or "").rstrip("/")
DEFAULT_SERVICES = [
    "استشارة / فحص عام",
    "زراعة الأسنان",
    "تجميل الأسنان",
    "قلع الأسنان وجراحة الفم",
    "معالجة لبية وترميمية",
    "التيجان والجسور",
    "أسنان الأطفال",
    "متابعة / مراجعة",
]
MAX_LOGIN_ATTEMPTS = 8
LOGIN_WINDOW_MINUTES = 15

# Patient photos / camera uploads
UPLOAD_DIR = os.path.join(db.DATA_DIR, "uploads")
PHOTO_MAX_BYTES = 8 * 1024 * 1024
PHOTO_MAX_DIM = 2048

# Optional AI report enhancement (OpenAI-compatible chat completions endpoint)
AI_API_KEY = (os.environ.get("AI_API_KEY") or os.environ.get("OPENAI_API_KEY") or "").strip()
AI_BASE_URL = (os.environ.get("AI_BASE_URL") or os.environ.get("OPENAI_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
AI_MODEL = (os.environ.get("AI_MODEL") or os.environ.get("OPENAI_MODEL") or "gpt-4o-mini").strip()
AI_TIMEOUT_SECONDS = 45

# WhatsApp Cloud API (automatic replies to patient messages inside the 24h service window)
WA_ACCESS_TOKEN = (os.environ.get("WHATSAPP_ACCESS_TOKEN") or "").strip()
WA_PHONE_NUMBER_ID = (os.environ.get("WHATSAPP_PHONE_NUMBER_ID") or "").strip()
WA_VERIFY_TOKEN = (os.environ.get("WHATSAPP_VERIFY_TOKEN") or "").strip()
WA_APP_SECRET = (os.environ.get("WHATSAPP_APP_SECRET") or "").strip()
WA_API_VERSION = (os.environ.get("WHATSAPP_API_VERSION") or "v23.0").strip()
WA_GRAPH_BASE = (os.environ.get("WHATSAPP_GRAPH_BASE") or "https://graph.facebook.com").rstrip("/")
WA_TIMEOUT_SECONDS = 10

# Telegram bot (sends new website booking requests to the clinic admin)
TG_BOT_TOKEN = (os.environ.get("TELEGRAM_BOT_TOKEN") or "").strip()
TG_ADMIN_CHAT_ID = (os.environ.get("TELEGRAM_ADMIN_CHAT_ID") or "").strip()
TG_BOT_USERNAME = (os.environ.get("TELEGRAM_BOT_USERNAME") or "Dentalawad_bot").strip().lstrip("@")
TG_API_BASE = (os.environ.get("TELEGRAM_API_BASE") or "https://api.telegram.org").rstrip("/")
TG_TIMEOUT_SECONDS = 8

# Web Push (notifications for the installed admin PWA on iPhone/Android/desktop)
PUSH_SUBJECT = (os.environ.get("VAPID_SUBJECT") or "mailto:info@dentalawad.com").strip()
PUSH_TIMEOUT_SECONDS = 6
PUSH_TTL_SECONDS = 86400

db.init_db()
db.seed_admin()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def clean(value: Any, max_len: int = 500) -> str:
    text = "" if value is None else str(value)
    text = text.replace("\x00", "").strip()
    return text[:max_len]


def ltr_isolate(value: Any) -> str:
    """Wrap a value (phone, date, time) in a Unicode LTR isolate so it renders correctly inside RTL text."""
    text = str(value or "").strip()
    return f"\u2066{text}\u2069" if text else ""


def format_slot_display(time_value: str) -> str:
    """'صباحاً — 10:00 – 12:00' -> 'صباحاً (⁦10:00 – 12:00⁩)' so the numeric range never flips in RTL."""
    text = str(time_value or "").strip()
    if " — " in text:
        period, time_part = text.split(" — ", 1)
        return f"{period.strip()} ({ltr_isolate(time_part)})"
    return ltr_isolate(text)


def is_valid_date(value: str) -> bool:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value or ""):
        return False
    try:
        datetime.strptime(value, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def page_args(default_per_page: int = 20) -> tuple[int, int]:
    try:
        page = int(request.args.get("page") or 1)
    except (TypeError, ValueError):
        page = 1
    try:
        per_page = int(request.args.get("per_page") or default_per_page)
    except (TypeError, ValueError):
        per_page = default_per_page
    return max(1, page), max(1, min(100, per_page))


def page_count(total: int, per_page: int) -> int:
    return max(1, (int(total) + per_page - 1) // per_page)


def search_clause(q: str, text_cols: list[str], phone_cols: list[str] | None = None) -> tuple[str, list[Any]]:
    """Build a forgiving search clause: normalized Arabic text tokens and/or phone digits."""
    raw = clean(q, 80)
    if not raw:
        return "", []
    phone_cols = phone_cols or []
    digits = db.search_digits(raw)
    if digits:
        parts: list[str] = []
        params: list[Any] = []
        if phone_cols:
            for col in phone_cols:
                parts.append(f"REPLACE(COALESCE({col}, ''), ' ', '') LIKE ?")
                params.append(f"%{digits}%")
        norm_raw = db.normalize_search_text(raw)
        for col in text_cols:
            parts.append(f"ar_norm({col}) LIKE ?")
            params.append(f"%{norm_raw}%")
        return "(" + " OR ".join(parts) + ")", params
    tokens = db.search_tokens(raw)
    token_clauses: list[str] = []
    params = []
    for token in tokens:
        like = f"%{token}%"
        parts = [f"ar_norm({col}) LIKE ?" for col in text_cols]
        token_clauses.append("(" + " OR ".join(parts) + ")")
        params += [like] * len(parts)
    return (("(" + " AND ".join(token_clauses) + ")") if token_clauses else ""), params


def parse_iso_utc(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed
    except ValueError:
        return None


def json_body() -> dict[str, Any]:
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def api_error(message: str, status: int = 400):
    return jsonify({"error": message}), status


def client_ip() -> str:
    return request.remote_addr or "unknown"


def base_url() -> str:
    if PUBLIC_BASE_URL:
        return PUBLIC_BASE_URL
    return request.url_root.rstrip("/")


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        uid = session.get("uid")
        pwv = session.get("pwv")
        if not uid or pwv is None:
            return api_error("انتهت الجلسة. يرجى تسجيل الدخول مرة أخرى.", 401)
        conn = db.connect()
        try:
            user = conn.execute("SELECT * FROM admin_users WHERE id = ?", (uid,)).fetchone()
        finally:
            conn.close()
        if not user or int(user["password_version"]) != int(pwv):
            session.clear()
            return api_error("انتهت الجلسة. يرجى تسجيل الدخول مرة أخرى.", 401)
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            sent = request.headers.get("X-CSRF-Token") or ""
            expected = session.get("csrf") or ""
            if not sent or not expected or not secrets.compare_digest(sent, expected):
                return api_error("طلب غير صالح (رمز الحماية مفقود). يرجى تحديث الصفحة.", 403)
        g.admin = dict(user)
        return fn(*args, **kwargs)

    return wrapper


@app.after_request
def add_headers(response: Response):
    path = request.path or ""
    if path.startswith("/api/") or path.startswith("/admin"):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["X-Robots-Tag"] = "noindex, nofollow, noarchive"
    if path.startswith("/r/"):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["X-Robots-Tag"] = "noindex, nofollow, noarchive"
    if path == "/admin" or path.startswith("/admin/"):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data: blob:; style-src 'self'; script-src 'self'; "
            "connect-src 'self'; font-src 'self'; frame-ancestors 'self'; base-uri 'self'; form-action 'self'"
        )
    return response


@app.errorhandler(413)
def too_large(_error):
    if request.path.startswith("/api/"):
        return api_error("حجم البيانات المرسلة كبير جداً.", 413)
    return "Request too large", 413


@app.errorhandler(404)
def not_found(_error):
    if request.path.startswith("/api/"):
        return api_error("العنصر المطلوب غير موجود.", 404)
    return Response("الصفحة غير موجودة", status=404, mimetype="text/plain; charset=utf-8")


@app.errorhandler(500)
def server_error(_error):
    if request.path.startswith("/api/"):
        return api_error("حدث خطأ غير متوقع في الخادم. يرجى المحاولة مرة أخرى.", 500)
    return Response("حدث خطأ غير متوقع", status=500, mimetype="text/plain; charset=utf-8")


# ---------------------------------------------------------------------------
# Admin page + static assets (Flask fallback for local development; Nginx in production)
# ---------------------------------------------------------------------------
@app.get("/admin")
@app.get("/admin/")
def admin_page():
    return render_template("admin.html", doctor_name=DOCTOR_NAME)


@app.get("/admin-assets/<path:filename>")
def admin_assets(filename: str):
    return send_from_directory(os.path.join(BASE_DIR, "static"), filename, max_age=3600)


@app.get("/admin/manifest.webmanifest")
def admin_manifest():
    return send_from_directory(
        os.path.join(BASE_DIR, "static"), "manifest.webmanifest",
        mimetype="application/manifest+json", max_age=0,
    )


@app.get("/admin/sw.js")
def admin_service_worker():
    resp = send_from_directory(
        os.path.join(BASE_DIR, "static"), "sw.js",
        mimetype="application/javascript", max_age=0,
    )
    resp.headers["Service-Worker-Allowed"] = "/admin"
    resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    return resp


@app.get("/favicon.ico")
def favicon():
    return send_from_directory(os.path.join(BASE_DIR, "static"), "favicon.svg", mimetype="image/svg+xml", max_age=86400)


# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------
def _too_many_attempts(conn: sqlite3.Connection, ip: str) -> bool:
    cutoff = (datetime.now(timezone.utc) - timedelta(minutes=LOGIN_WINDOW_MINUTES)).replace(microsecond=0).isoformat()
    conn.execute("DELETE FROM login_attempts WHERE attempted_at < ?", (cutoff,))
    row = conn.execute("SELECT COUNT(*) AS c FROM login_attempts WHERE ip = ?", (ip,)).fetchone()
    conn.commit()
    return int(row["c"]) >= MAX_LOGIN_ATTEMPTS


def _record_failure(conn: sqlite3.Connection, ip: str) -> None:
    conn.execute("INSERT INTO login_attempts (ip, attempted_at) VALUES (?, ?)", (ip, db.now_utc()))
    conn.commit()


@app.post("/api/admin/login")
def login():
    data = json_body()
    username = clean(data.get("username"), 64)
    password = str(data.get("password") or "")[:256]
    ip = client_ip()
    conn = db.connect()
    try:
        if _too_many_attempts(conn, ip):
            return api_error(f"محاولات دخول كثيرة. حاول مرة أخرى بعد {LOGIN_WINDOW_MINUTES} دقيقة.", 429)
        user = conn.execute("SELECT * FROM admin_users WHERE username = ?", (username,)).fetchone()
        ok = bool(user) and check_password_hash(user["password_hash"], password)
        if not ok:
            _record_failure(conn, ip)
            return api_error("اسم المستخدم أو كلمة المرور غير صحيحة.", 401)
        conn.execute("DELETE FROM login_attempts WHERE ip = ?", (ip,))
        conn.commit()
        session.clear()
        session.permanent = True
        session["uid"] = int(user["id"])
        session["pwv"] = int(user["password_version"])
        session["csrf"] = secrets.token_urlsafe(32)
        return jsonify({"ok": True, "username": user["username"], "csrf": session["csrf"], "doctor_name": DOCTOR_NAME})
    finally:
        conn.close()


@app.post("/api/admin/logout")
@admin_required
def logout():
    session.clear()
    return jsonify({"ok": True})


@app.get("/api/admin/me")
def me():
    uid = session.get("uid")
    pwv = session.get("pwv")
    if not uid or pwv is None:
        return jsonify({"authenticated": False}), 200
    conn = db.connect()
    try:
        user = conn.execute("SELECT * FROM admin_users WHERE id = ?", (uid,)).fetchone()
    finally:
        conn.close()
    if not user or int(user["password_version"]) != int(pwv):
        session.clear()
        return jsonify({"authenticated": False}), 200
    if not session.get("csrf"):
        session["csrf"] = secrets.token_urlsafe(32)
    return jsonify({
        "authenticated": True,
        "username": user["username"],
        "csrf": session["csrf"],
        "doctor_name": DOCTOR_NAME,
        "share_expiry_days": SHARE_EXPIRY_DAYS,
        "session_days": SESSION_LIFETIME_DAYS,
    })


@app.post("/api/admin/change-password")
@admin_required
def change_password():
    data = json_body()
    current = str(data.get("current_password") or "")
    new = str(data.get("new_password") or "")
    if not check_password_hash(g.admin["password_hash"], current):
        return api_error("كلمة المرور الحالية غير صحيحة.", 400)
    if len(new) < 8:
        return api_error("كلمة المرور الجديدة يجب أن تكون 8 أحرف على الأقل.", 400)
    if len(new) > 128:
        return api_error("كلمة المرور طويلة جداً.", 400)
    if new == current:
        return api_error("اختر كلمة مرور جديدة مختلفة عن الحالية.", 400)
    conn = db.connect()
    try:
        conn.execute(
            "UPDATE admin_users SET password_hash = ?, password_version = password_version + 1, updated_at = ? WHERE id = ?",
            (generate_password_hash(new, method="pbkdf2:sha256:600000"), db.now_utc(), g.admin["id"]),
        )
        conn.commit()
        row = conn.execute("SELECT password_version FROM admin_users WHERE id = ?", (g.admin["id"],)).fetchone()
    finally:
        conn.close()
    session["pwv"] = int(row["password_version"])
    session["csrf"] = secrets.token_urlsafe(32)
    return jsonify({"ok": True, "message": "تم تغيير كلمة المرور بنجاح.", "csrf": session["csrf"]})


# ---------------------------------------------------------------------------
# Patients
# ---------------------------------------------------------------------------
def _validate_patient_payload(data: dict[str, Any], *, partial: bool = False) -> tuple[dict[str, Any], str | None]:
    out: dict[str, Any] = {}
    fields = {
        "full_name": 120, "phone": 40, "gender": 10, "birth_date": 10,
        "address": 300, "allergies": 1000, "medical_notes": 3000, "dental_notes": 3000,
    }
    for key, limit in fields.items():
        if key in data or not partial:
            out[key] = clean(data.get(key), limit)
    if "full_name" in out and len(out["full_name"]) < 2:
        return out, "يرجى إدخال اسم المريض الكامل."
    if "phone" in out:
        if not out["phone"] or not db.normalize_phone(out["phone"]):
            return out, "يرجى إدخال رقم هاتف صحيح مع رمز الدولة (مثال: +963 932 480 595)."
        out["phone"] = db.pretty_phone(out["phone"])
    if "gender" in out and out["gender"] not in ("", "male", "female"):
        return out, "قيمة الجنس غير صحيحة."
    if "birth_date" in out and out["birth_date"] and not is_valid_date(out["birth_date"]):
        return out, "تاريخ الميلاد غير صحيح."
    return out, None


@app.get("/api/admin/patients")
@admin_required
def list_patients():
    q = clean(request.args.get("q"), 80)
    page, per_page = page_args()
    where_sql = ""
    params: list[Any] = []
    if q:
        clause, params = search_clause(q, ["p.full_name", "p.code"], ["p.phone_norm", "p.phone"])
        if clause:
            where_sql = " WHERE " + clause
    conn = db.connect()
    try:
        total = int(conn.execute("SELECT COUNT(*) AS c FROM patients p" + where_sql, params).fetchone()["c"])
        pages = page_count(total, per_page)
        page = min(page, pages)
        rows = db.rows_to_list(conn.execute(
            """SELECT p.*,
                 (SELECT MAX(a.date) FROM appointments a WHERE a.patient_id = p.id) AS last_visit,
                 (SELECT COUNT(*) FROM appointments a WHERE a.patient_id = p.id) AS appointments_count,
                 (SELECT COUNT(*) FROM reports r WHERE r.patient_id = p.id) AS reports_count
               FROM patients p""" + where_sql + " ORDER BY p.updated_at DESC, p.id DESC LIMIT ? OFFSET ?",
            [*params, per_page, (page - 1) * per_page],
        ).fetchall())
        return jsonify({"patients": rows, "total": total, "page": page, "pages": pages, "per_page": per_page})
    finally:
        conn.close()


@app.post("/api/admin/patients")
@admin_required
def create_patient():
    data, error = _validate_patient_payload(json_body())
    if error:
        return api_error(error)
    conn = db.connect()
    try:
        patient = db.create_patient(conn, data)
        return jsonify({"patient": patient}), 201
    finally:
        conn.close()


@app.get("/api/admin/patients/<int:patient_id>")
@admin_required
def get_patient(patient_id: int):
    conn = db.connect()
    try:
        patient = conn.execute("SELECT * FROM patients WHERE id = ?", (patient_id,)).fetchone()
        if not patient:
            return api_error("المريض غير موجود.", 404)
        appointments = db.rows_to_list(conn.execute(
            """SELECT a.*, (SELECT COUNT(*) FROM reports r WHERE r.appointment_id = a.id) AS reports_count
               FROM appointments a WHERE a.patient_id = ? ORDER BY a.date DESC, a.id DESC LIMIT 100""",
            (patient_id,),
        ).fetchall())
        reports = db.rows_to_list(conn.execute(
            """SELECT r.id, r.patient_id, r.appointment_id, r.title, r.visit_date, r.created_at, r.updated_at,
                      r.share_expires_at,
                      CASE WHEN r.share_token IS NOT NULL AND r.share_expires_at > ? THEN 1 ELSE 0 END AS share_active
               FROM reports r WHERE r.patient_id = ? ORDER BY r.visit_date DESC, r.id DESC""",
            (db.now_utc(), patient_id),
        ).fetchall())
        images = db.rows_to_list(conn.execute(
            "SELECT id, patient_id, original_name, mime, size, created_at FROM patient_images WHERE patient_id = ? ORDER BY id DESC",
            (patient_id,),
        ).fetchall())
        return jsonify({"patient": dict(patient), "appointments": appointments, "reports": reports, "images": images})
    finally:
        conn.close()


@app.delete("/api/admin/patients/<int:patient_id>")
@admin_required
def delete_patient(patient_id: int):
    conn = db.connect()
    try:
        row = conn.execute("SELECT id FROM patients WHERE id = ?", (patient_id,)).fetchone()
        if not row:
            return api_error("المريض غير موجود.", 404)
        # Remove the patient's appointments and reports (share links stop working immediately).
        conn.execute("DELETE FROM appointments WHERE patient_id = ?", (patient_id,))
        conn.execute("DELETE FROM patients WHERE id = ?", (patient_id,))
        conn.commit()
    finally:
        conn.close()
    shutil.rmtree(_patient_upload_dir(patient_id), ignore_errors=True)
    return jsonify({"ok": True})


# ---------------------------------------------------------------------------
# Patient photos (camera / gallery uploads)
# ---------------------------------------------------------------------------
def _patient_upload_dir(patient_id: int) -> str:
    return os.path.join(UPLOAD_DIR, f"p{int(patient_id)}")


def _normalize_photo(raw: bytes) -> tuple[bytes, int, int]:
    """Validate, auto-orient, strip metadata, resize and re-encode as JPEG."""
    try:
        with Image.open(io.BytesIO(raw)) as im:
            im.load()
            im = ImageOps.exif_transpose(im)
            if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
                rgba = im.convert("RGBA")
                bg = Image.new("RGB", rgba.size, (255, 255, 255))
                bg.paste(rgba, mask=rgba.split()[-1])
                im = bg
            elif im.mode != "RGB":
                im = im.convert("RGB")
            im.thumbnail((PHOTO_MAX_DIM, PHOTO_MAX_DIM), Image.Resampling.LANCZOS)
            out = io.BytesIO()
            im.save(out, format="JPEG", quality=86, optimize=True)
            return out.getvalue(), im.width, im.height
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
        raise ValueError("invalid image") from exc


@app.post("/api/admin/patients/<int:patient_id>/images")
@admin_required
def upload_patient_image(patient_id: int):
    conn = db.connect()
    try:
        if not conn.execute("SELECT id FROM patients WHERE id = ?", (patient_id,)).fetchone():
            return api_error("المريض غير موجود.", 404)
        upload = request.files.get("file")
        if upload is None:
            return api_error("يرجى اختيار صورة للرفع.")
        raw = upload.read(PHOTO_MAX_BYTES + 1)
        if not raw:
            return api_error("الملف فارغ.")
        if len(raw) > PHOTO_MAX_BYTES:
            return api_error("حجم الصورة كبير جداً. الحد الأقصى 8 ميغابايت.", 413)
        try:
            normalized, _width, _height = _normalize_photo(raw)
        except ValueError:
            return api_error("الملف المختار ليس صورة صالحة. استخدم صور JPG أو PNG أو WebP.", 400)
        original = clean(upload.filename, 180) or "photo.jpg"
        filename = secrets.token_hex(16) + ".jpg"
        folder = _patient_upload_dir(patient_id)
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, filename), "wb") as fh:
            fh.write(normalized)
        cur = conn.execute(
            "INSERT INTO patient_images (patient_id, filename, original_name, mime, size, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (patient_id, filename, original, "image/jpeg", len(normalized), db.now_utc()),
        )
        conn.commit()
        row = conn.execute(
            "SELECT id, patient_id, original_name, mime, size, created_at FROM patient_images WHERE id = ?",
            (cur.lastrowid,),
        ).fetchone()
        return jsonify({"image": dict(row)}), 201
    finally:
        conn.close()


@app.get("/api/admin/patients/<int:patient_id>/images/<int:image_id>")
@admin_required
def get_patient_image(patient_id: int, image_id: int):
    conn = db.connect()
    try:
        row = conn.execute(
            "SELECT filename, mime FROM patient_images WHERE id = ? AND patient_id = ?",
            (image_id, patient_id),
        ).fetchone()
    finally:
        conn.close()
    if not row:
        return api_error("الصورة غير موجودة.", 404)
    path = os.path.join(_patient_upload_dir(patient_id), row["filename"])
    if not os.path.isfile(path):
        return api_error("الصورة غير موجودة.", 404)
    return send_file(path, mimetype=row["mime"] or "image/jpeg", max_age=0)


@app.delete("/api/admin/patients/<int:patient_id>/images/<int:image_id>")
@admin_required
def delete_patient_image(patient_id: int, image_id: int):
    conn = db.connect()
    try:
        row = conn.execute(
            "SELECT filename FROM patient_images WHERE id = ? AND patient_id = ?",
            (image_id, patient_id),
        ).fetchone()
        if not row:
            return api_error("الصورة غير موجودة.", 404)
        conn.execute("DELETE FROM patient_images WHERE id = ?", (image_id,))
        conn.commit()
    finally:
        conn.close()
    try:
        os.remove(os.path.join(_patient_upload_dir(patient_id), row["filename"]))
    except FileNotFoundError:
        pass
    return jsonify({"ok": True})


@app.patch("/api/admin/patients/<int:patient_id>")
@admin_required
def update_patient(patient_id: int):
    data, error = _validate_patient_payload(json_body(), partial=True)
    if error:
        return api_error(error)
    conn = db.connect()
    try:
        patient = conn.execute("SELECT * FROM patients WHERE id = ?", (patient_id,)).fetchone()
        if not patient:
            return api_error("المريض غير موجود.", 404)
        if not data:
            return api_error("لا توجد بيانات للتحديث.")
        if "phone" in data:
            data["phone_norm"] = db.normalize_phone(data["phone"])
        data["updated_at"] = db.now_utc()
        cols = ", ".join(f"{k} = ?" for k in data.keys())
        conn.execute(f"UPDATE patients SET {cols} WHERE id = ?", [*data.values(), patient_id])
        conn.commit()
        updated = conn.execute("SELECT * FROM patients WHERE id = ?", (patient_id,)).fetchone()
        return jsonify({"patient": dict(updated)})
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Appointments
# ---------------------------------------------------------------------------
APPT_SELECT = """
    SELECT a.*,
           COALESCE(NULLIF(p.full_name, ''), a.patient_name) AS display_name,
           COALESCE(NULLIF(p.phone, ''), a.phone) AS display_phone,
           COALESCE(p.code, '') AS patient_code,
           (SELECT COUNT(*) FROM reports r WHERE r.appointment_id = a.id) AS reports_count
    FROM appointments a
    LEFT JOIN patients p ON p.id = a.patient_id
"""


def _fetch_appointment(conn: sqlite3.Connection, appt_id: int) -> dict[str, Any] | None:
    row = conn.execute(APPT_SELECT + " WHERE a.id = ?", (appt_id,)).fetchone()
    return dict(row) if row else None


@app.get("/api/admin/appointments")
@admin_required
def list_appointments():
    flt = clean(request.args.get("filter") or "all", 20)
    q = clean(request.args.get("q"), 80)
    date_filter = clean(request.args.get("date"), 10)
    page, per_page = page_args()
    today = db.today_clinic()
    conn = db.connect()
    try:
        where: list[str] = []
        params: list[Any] = []
        order = " ORDER BY a.date DESC, a.id DESC"
        if flt == "today":
            where.append("a.date = ?")
            params.append(today)
            order = " ORDER BY a.id ASC"
        elif flt == "upcoming":
            where.append("a.date >= ? AND a.status IN ('pending','confirmed')")
            params.append(today)
            order = " ORDER BY a.date ASC, a.id ASC"
        elif flt in db.APPOINTMENT_STATUSES:
            where.append("a.status = ?")
            params.append(flt)
            order = " ORDER BY a.date DESC, a.id DESC"
        if is_valid_date(date_filter):
            where.append("a.date = ?")
            params.append(date_filter)
        if q:
            clause, q_params = search_clause(
                q,
                ["COALESCE(p.full_name, a.patient_name)", "p.code", "a.service", "a.notes", "a.patient_name"],
                ["COALESCE(p.phone_norm, '')", "a.phone", "p.phone"],
            )
            if clause:
                where.append(clause)
                params += q_params
        where_sql = (" WHERE " + " AND ".join(where)) if where else ""
        total = int(conn.execute(
            "SELECT COUNT(*) AS c FROM appointments a LEFT JOIN patients p ON p.id = a.patient_id" + where_sql,
            params,
        ).fetchone()["c"])
        pages = page_count(total, per_page)
        page = min(page, pages)
        rows = db.rows_to_list(conn.execute(
            APPT_SELECT + where_sql + order + " LIMIT ? OFFSET ?",
            [*params, per_page, (page - 1) * per_page],
        ).fetchall())
        return jsonify({"appointments": rows, "today": today, "total": total, "page": page, "pages": pages, "per_page": per_page})
    finally:
        conn.close()


@app.post("/api/admin/appointments")
@admin_required
def create_appointment_admin():
    data = json_body()
    service = clean(data.get("service"), 140)
    date_value = clean(data.get("date"), 10)
    time_value = clean(data.get("time"), 60)
    notes = clean(data.get("notes"), 1500)
    status = clean(data.get("status") or "confirmed", 20)
    if service not in DEFAULT_SERVICES:
        service = clean(service, 100) or DEFAULT_SERVICES[0]
    if not is_valid_date(date_value):
        return api_error("يرجى اختيار تاريخ صحيح للموعد.")
    if not time_value:
        return api_error("يرجى تحديد وقت الموعد.")
    if status not in db.APPOINTMENT_STATUSES:
        return api_error("حالة الموعد غير صحيحة.")
    conn = db.connect()
    try:
        patient_id = data.get("patient_id")
        if patient_id:
            try:
                patient = conn.execute("SELECT * FROM patients WHERE id = ?", (int(patient_id),)).fetchone()
            except (TypeError, ValueError):
                patient = None
            if not patient:
                return api_error("المريض المحدد غير موجود.", 404)
            pid = int(patient["id"])
            patient_name, phone = patient["full_name"], patient["phone"]
        else:
            patient_name = clean(data.get("patient_name"), 120)
            phone_raw = clean(data.get("phone"), 40)
            if len(patient_name) < 2:
                return api_error("يرجى إدخال اسم المريض.")
            if not db.normalize_phone(phone_raw):
                return api_error("يرجى إدخال رقم هاتف صحيح مع رمز الدولة.")
            phone = db.pretty_phone(phone_raw)
            pid = db.find_or_create_patient(conn, patient_name, phone)
        appt_id = db.create_appointment(
            conn, patient_id=pid, patient_name=patient_name, phone=phone, service=service,
            date=date_value, time=time_value, notes=notes, status=status, source="admin",
        )
        return jsonify({"appointment": _fetch_appointment(conn, appt_id)}), 201
    finally:
        conn.close()


@app.patch("/api/admin/appointments/<int:appt_id>")
@admin_required
def update_appointment(appt_id: int):
    data = json_body()
    conn = db.connect()
    try:
        row = conn.execute("SELECT * FROM appointments WHERE id = ?", (appt_id,)).fetchone()
        if not row:
            return api_error("الموعد غير موجود.", 404)
        updates: dict[str, Any] = {}
        if "service" in data:
            service = clean(data.get("service"), 140)
            if not service:
                return api_error("يرجى تحديد الخدمة.")
            updates["service"] = service
        if "date" in data:
            date_value = clean(data.get("date"), 10)
            if not is_valid_date(date_value):
                return api_error("تاريخ الموعد غير صحيح.")
            updates["date"] = date_value
        if "time" in data:
            time_value = clean(data.get("time"), 60)
            if not time_value:
                return api_error("يرجى تحديد وقت الموعد.")
            updates["time"] = time_value
        if "notes" in data:
            updates["notes"] = clean(data.get("notes"), 1500)
        if "status" in data:
            status = clean(data.get("status"), 20)
            if status not in db.APPOINTMENT_STATUSES:
                return api_error("حالة الموعد غير صحيحة.")
            updates["status"] = status
        if not updates:
            return api_error("لا توجد تغييرات لحفظها.")
        updates["updated_at"] = db.now_utc()
        cols = ", ".join(f"{k} = ?" for k in updates.keys())
        conn.execute(f"UPDATE appointments SET {cols} WHERE id = ?", [*updates.values(), appt_id])
        conn.commit()
        return jsonify({"appointment": _fetch_appointment(conn, appt_id)})
    finally:
        conn.close()


@app.delete("/api/admin/appointments/<int:appt_id>")
@admin_required
def delete_appointment(appt_id: int):
    conn = db.connect()
    try:
        cur = conn.execute("DELETE FROM appointments WHERE id = ?", (appt_id,))
        conn.commit()
        if cur.rowcount == 0:
            return api_error("الموعد غير موجود.", 404)
        return jsonify({"ok": True})
    finally:
        conn.close()


@app.get("/api/admin/dashboard")
@admin_required
def dashboard():
    today = db.today_clinic()
    month = today[:7]
    conn = db.connect()
    try:
        stats = {
            "today_total": conn.execute("SELECT COUNT(*) AS c FROM appointments WHERE date = ? AND status != 'cancelled'", (today,)).fetchone()["c"],
            "pending": conn.execute("SELECT COUNT(*) AS c FROM appointments WHERE status = 'pending'").fetchone()["c"],
            "patients": conn.execute("SELECT COUNT(*) AS c FROM patients").fetchone()["c"],
            "reports_month": conn.execute("SELECT COUNT(*) AS c FROM reports WHERE substr(visit_date, 1, 7) = ?", (month,)).fetchone()["c"],
        }
        today_rows = db.rows_to_list(conn.execute(
            APPT_SELECT + " WHERE a.date = ? ORDER BY a.id ASC", (today,)
        ).fetchall())
        upcoming_rows = db.rows_to_list(conn.execute(
            APPT_SELECT + " WHERE a.date > ? AND a.status IN ('pending','confirmed') ORDER BY a.date ASC, a.id ASC LIMIT 6",
            (today,),
        ).fetchall())
        recent_patients = db.rows_to_list(conn.execute(
            "SELECT id, code, full_name, phone, created_at FROM patients ORDER BY id DESC LIMIT 5"
        ).fetchall())
        return jsonify({"today": today, "stats": stats, "today_appointments": today_rows, "upcoming": upcoming_rows, "recent_patients": recent_patients})
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Telegram bot: notify the clinic admin about new website bookings
# ---------------------------------------------------------------------------
def tg_configured() -> bool:
    return bool(TG_BOT_TOKEN)


def _tg_api(method: str, payload: dict[str, Any] | None = None) -> tuple[bool, Any, str]:
    """Call a Telegram Bot API method. Never logs the bot token."""
    if not TG_BOT_TOKEN:
        return False, None, "not configured"
    url = f"{TG_API_BASE}/bot{TG_BOT_TOKEN}/{method}"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload or {}, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=TG_TIMEOUT_SECONDS) as resp:
            raw = resp.read(1024 * 1024)
            body = json.loads(raw.decode("utf-8", errors="replace")) if raw else {}
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            detail = exc.read(500).decode("utf-8", errors="replace")
        except Exception:
            pass
        print(f"Telegram {method} failed: HTTP {exc.code}: {detail[:200]}", flush=True)
        return False, None, f"HTTP {exc.code}"
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        print(f"Telegram {method} failed: {type(exc).__name__}", flush=True)
        return False, None, type(exc).__name__
    if not isinstance(body, dict) or not body.get("ok"):
        desc = clean(body.get("description") if isinstance(body, dict) else "", 200)
        print(f"Telegram {method} rejected: {desc}", flush=True)
        return False, body, desc or "rejected"
    return True, body.get("result"), ""


def _tg_admin_chat_id(*, refresh: bool = False) -> str:
    """Return the admin chat id from env or DB, discovering it from bot updates once."""
    if TG_ADMIN_CHAT_ID:
        return TG_ADMIN_CHAT_ID
    if not TG_BOT_TOKEN:
        return ""
    stored = db.get_setting("telegram_admin_chat_id", "")
    if stored and not refresh:
        return stored
    ok, updates, _err = _tg_api("getUpdates", {"timeout": 0, "limit": 100, "allowed_updates": ["message", "edited_message", "my_chat_member"]})
    if not ok or not isinstance(updates, list):
        return stored
    chat_id = ""
    chat_name = ""
    for upd in updates:
        if not isinstance(upd, dict):
            continue
        msg = upd.get("message") or upd.get("edited_message") or upd.get("my_chat_member") or {}
        if not isinstance(msg, dict):
            continue
        chat = msg.get("chat") if isinstance(msg.get("chat"), dict) else {}
        if chat.get("id"):
            chat_id = str(chat["id"])
            chat_name = clean(chat.get("first_name") or chat.get("title") or "", 80)
    if not chat_id:
        return stored
    if chat_id != stored:
        db.set_setting("telegram_admin_chat_id", chat_id)
        if stored:
            # Re-link silently if the admin switched to another chat/account.
            print(f"Telegram admin chat updated: {chat_id}", flush=True)
        else:
            greet = "✅ تم ربط هذا الحساب لاستقبال طلبات الحجز الجديدة من موقع عيادة الدكتور عبدالله العوض."
            if chat_name:
                greet = f"مرحباً {chat_name} 👋\n{greet}"
            _tg_api("sendMessage", {"chat_id": chat_id, "text": greet, "disable_web_page_preview": True})
            print(f"Telegram admin chat linked: {chat_id}", flush=True)
    return chat_id


def _tg_notify_booking(*, ref: str, name: str, phone: str, service: str, date_value: str,
                       time_value: str, notes: str, lang: str) -> bool:
    if not tg_configured():
        print("Telegram booking notification skipped: TELEGRAM_BOT_TOKEN is not set.", flush=True)
        return False
    chat_id = _tg_admin_chat_id()
    if not chat_id:
        print("Telegram booking notification skipped: no admin chat linked yet (send /start to the bot).", flush=True)
        return False
    time_display = format_slot_display(time_value)
    if lang == "en":
        lines = [
            "🦷 New appointment request — Dr. Abdullah Al-Awad Clinic",
            "",
            f"👤 Name: {name}",
            f"📞 Phone: {ltr_isolate(phone)}",
            f"🦷 Service: {service}",
            f"📅 Date: {ltr_isolate(date_value)}",
            f"🕐 Preferred time: {time_display}",
        ]
        if notes:
            lines.append(f"📝 Notes: {notes}")
        if ref:
            lines.append(f"🔖 Ref: {ltr_isolate(ref)}")
        button_text = "Open admin panel"
    else:
        lines = [
            "🦷 طلب حجز موعد جديد — عيادة الدكتور عبدالله العوض",
            "",
            f"👤 الاسم: {name}",
            f"📞 الهاتف: {ltr_isolate(phone)}",
            f"🦷 الخدمة: {service}",
            f"📅 التاريخ: {ltr_isolate(date_value)}",
            f"🕐 الوقت المفضل: {time_display}",
        ]
        if notes:
            lines.append(f"📝 ملاحظات: {notes}")
        if ref:
            lines.append(f"🔖 رقم الطلب: {ltr_isolate(ref)}")
        button_text = "فتح لوحة الإدارة"
    payload: dict[str, Any] = {
        "chat_id": chat_id,
        "text": "\n".join(lines)[:4000],
        "disable_web_page_preview": True,
    }
    admin_url = base_url() + "/admin"
    if admin_url.startswith("https://"):
        payload["reply_markup"] = {"inline_keyboard": [[{"text": button_text, "url": admin_url}]]}
    ok, _result, _err = _tg_api("sendMessage", payload)
    if not ok:
        fresh = _tg_admin_chat_id(refresh=True)
        if fresh and fresh != chat_id:
            payload["chat_id"] = fresh
            ok, _result, _err = _tg_api("sendMessage", payload)
    if not ok:
        print("Telegram booking notification failed.", flush=True)
    return ok


# ---------------------------------------------------------------------------
# Web Push notifications (for the installed admin PWA / iPhone home-screen app)
# ---------------------------------------------------------------------------
def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _vapid_keys() -> tuple[str, bytes]:
    """Return (applicationServerKey base64url, private PEM). Keys are generated once and stored in DB."""
    raw = db.get_setting("vapid_keys", "")
    if not raw:
        try:
            from cryptography.hazmat.primitives import serialization
            from py_vapid import Vapid02
        except Exception as exc:
            print(f"Web push is unavailable: {type(exc).__name__}", flush=True)
            return "", b""
        vapid = Vapid02()
        vapid.generate_keys()
        pem = vapid.private_pem()
        public_raw = vapid.public_key.public_bytes(
            serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
        )
        payload = json.dumps({"public": _b64url(public_raw), "private": pem.decode("utf-8")})
        db.set_setting_if_absent("vapid_keys", payload)
        raw = db.get_setting("vapid_keys", "")
    try:
        data = json.loads(raw)
        return str(data.get("public") or ""), str(data.get("private") or "").encode("utf-8")
    except (ValueError, TypeError, AttributeError):
        return "", b""


def _push_remove_subscription(endpoint: str) -> None:
    conn = db.connect()
    try:
        conn.execute("DELETE FROM push_subscriptions WHERE endpoint = ?", (endpoint,))
        conn.commit()
    finally:
        conn.close()


def _push_send_all(payload: dict[str, Any]) -> int:
    """Send a Web Push message to every subscribed admin device. Returns number sent."""
    conn = db.connect()
    try:
        rows = conn.execute("SELECT endpoint, p256dh, auth FROM push_subscriptions").fetchall()
    finally:
        conn.close()
    if not rows:
        return 0
    try:
        from py_vapid import Vapid02
        from pywebpush import WebPushException, webpush
    except Exception as exc:
        print(f"Web push dependency missing: {type(exc).__name__}", flush=True)
        return 0
    public_key, private_pem = _vapid_keys()
    if not public_key or not private_pem:
        return 0
    try:
        vapid = Vapid02.from_pem(private_pem)
    except Exception as exc:
        print(f"Web push VAPID init failed: {type(exc).__name__}", flush=True)
        return 0
    body = json.dumps(payload, ensure_ascii=False)
    sent = 0
    for row in rows:
        endpoint = str(row["endpoint"])
        subscription = {
            "endpoint": endpoint,
            "keys": {"p256dh": str(row["p256dh"]), "auth": str(row["auth"])},
        }
        try:
            webpush(
                subscription_info=subscription,
                data=body,
                vapid_private_key=vapid,
                vapid_claims={"sub": PUSH_SUBJECT},
                ttl=PUSH_TTL_SECONDS,
                timeout=PUSH_TIMEOUT_SECONDS,
                headers={"Urgency": "high"},
            )
            sent += 1
        except WebPushException as exc:
            status = getattr(getattr(exc, "response", None), "status_code", None)
            if status in (404, 410):
                _push_remove_subscription(endpoint)
            else:
                print(f"Web push failed: {status or type(exc).__name__}", flush=True)
        except Exception as exc:
            print(f"Web push error: {type(exc).__name__}", flush=True)
    return sent


def _push_notify_booking(*, booking_id: int, ref: str, name: str, phone: str, service: str,
                         date_value: str, time_value: str, notes: str, lang: str) -> int:
    time_display = format_slot_display(time_value)
    if lang == "en":
        title = "🦷 New appointment request"
    else:
        title = "🦷 حجز موعد جديد — عيادة الدكتور عبدالله العوض"
    body = f"{name} — {service}\n{ltr_isolate(date_value)} · {time_display}"
    if phone:
        body += f"\n{ltr_isolate(phone)}"
    if notes:
        body += f"\n📝 {notes[:120]}"
    return _push_send_all({
        "title": title,
        "body": body[:500],
        "url": "/admin",
        "tag": f"booking-{booking_id}" if booking_id else f"booking-{ref or 'new'}",
        "bookingId": booking_id,
        "lang": lang,
    })


# ---------------------------------------------------------------------------
# Public website booking endpoint (from the static site form)
# ---------------------------------------------------------------------------
@app.post("/api/bookings")
def public_booking():
    data = json_body()
    name = clean(data.get("name"), 120)
    phone_raw = clean(data.get("phone"), 40)
    service = clean(data.get("service"), 140)
    date_value = clean(data.get("date"), 10)
    time_value = clean(data.get("time"), 80)
    notes = clean(data.get("notes"), 1200)
    ref = clean(data.get("ref"), 40)
    if ref and not re.fullmatch(r"[A-Za-z0-9\-]{4,40}", ref):
        ref = ""
    if len(name) < 2 or not service or not is_valid_date(date_value) or not time_value:
        return api_error("بيانات الحجز غير مكتملة.", 400)
    today = datetime.strptime(db.today_clinic(), "%Y-%m-%d").date()
    try:
        req_date = datetime.strptime(date_value, "%Y-%m-%d").date()
    except ValueError:
        return api_error("تاريخ الحجز غير صحيح.", 400)
    if req_date < today or (req_date - today).days > 120:
        return api_error("تاريخ الحجز غير متاح.", 400)
    phone = db.pretty_phone(phone_raw)
    if not db.normalize_phone(phone_raw):
        return api_error("رقم الهاتف غير صحيح.", 400)
    conn = db.connect()
    try:
        if ref:
            existing = conn.execute("SELECT id FROM appointments WHERE source_ref = ?", (ref,)).fetchone()
            if existing:
                return jsonify({"ok": True, "duplicate": True}), 200
        pid = db.find_or_create_patient(conn, name, phone)
        try:
            appointment_id = db.create_appointment(
                conn, patient_id=pid, patient_name=name, phone=phone, service=service, date=date_value,
                time=time_value, notes=notes, status="pending", source="website", source_ref=ref or None,
            )
        except sqlite3.IntegrityError:
            return jsonify({"ok": True, "duplicate": True}), 200
    finally:
        conn.close()
    lang = "en" if clean(data.get("lang"), 5).lower() == "en" else "ar"
    notified = _tg_notify_booking(
        ref=ref, name=name, phone=phone, service=service, date_value=date_value,
        time_value=time_value, notes=notes, lang=lang,
    )
    pushed = _push_notify_booking(
        booking_id=appointment_id, ref=ref, name=name, phone=phone, service=service,
        date_value=date_value, time_value=time_value, notes=notes, lang=lang,
    )
    return jsonify({"ok": True, "notified": notified, "pushed": pushed}), 201


# ---------------------------------------------------------------------------
# WhatsApp Cloud API: webhook + automatic replies (24h service window)
# ---------------------------------------------------------------------------
def wa_configured() -> bool:
    return bool(WA_ACCESS_TOKEN and WA_PHONE_NUMBER_ID and WA_VERIFY_TOKEN and WA_APP_SECRET)


def _wa_extract_text(msg: dict[str, Any]) -> str:
    mtype = str(msg.get("type") or "text")
    if mtype == "text":
        return clean((msg.get("text") or {}).get("body"), 4096)
    if mtype == "button":
        return clean((msg.get("button") or {}).get("text"), 1024)
    if mtype == "interactive":
        inter = msg.get("interactive") if isinstance(msg.get("interactive"), dict) else {}
        for key in ("button_reply", "list_reply"):
            reply = inter.get(key)
            if isinstance(reply, dict):
                return clean(reply.get("title") or reply.get("id"), 1024)
    if mtype in ("image", "video", "document", "audio", "sticker"):
        media = msg.get(mtype) if isinstance(msg.get(mtype), dict) else {}
        return clean(media.get("caption") or f"[{mtype}]", 1024)
    if mtype == "location":
        loc = msg.get("location") if isinstance(msg.get("location"), dict) else {}
        return clean(f"[location {loc.get('latitude', '')},{loc.get('longitude', '')}]", 1024)
    return ""


def _wa_reply_ar(text: str, profile_name: str) -> str:
    greet = f"أهلاً {profile_name} 👋" if profile_name else "أهلاً بكم 👋"
    hours = "ساعات العمل: يومياً من 10:00 صباحاً حتى 8:00 مساءً."
    booking = "الحجز أونلاين: https://dentalawad.com/#booking"
    phone = "الهاتف: +963 932 480 595"
    footer = "\n— رسالة آلية من عيادة الدكتور عبدالله العوض"
    emergency = bool(re.search(r"(?<!\w)(?:ألم|الم|وجع|تورم|نزيف|طوارئ)(?!\w)", text)) or any(k in text for k in ("emergency", "pain", "swelling", "bleeding"))
    if emergency:
        body = (
            f"{greet}\nإذا كنتم تعانون من ألم شديد أو تورم أو نزيف غير طبيعي، يرجى الاتصال بالعيادة مباشرة على +963 932 480 595 أو مراجعة أقرب طوارئ أسنان. "
            f"سيتواصل معكم فريق العيادة في أقرب وقت خلال ساعات العمل.\n{hours}"
        )
    elif any(k in text for k in ("عنوان", "موقع", "مكان", "وين", "فين", "address", "location", "map", "where")):
        body = (
            f"{greet}\nعنوان العيادة: الحسينية، ريف دمشق، سوريا.\n"
            "الموقع على خرائط Google: https://www.google.com/maps/search/?api=1&query=33.423892,36.354022\n"
            f"{hours}"
        )
    elif any(k in text for k in ("سعر", "تكلفة", "كم", "price", "cost")):
        body = (
            f"{greet}\nتختلف التكلفة حسب الحالة ونوع العلاج، وننصح بحجز موعد للفحص وشرح الخيارات والتكلفة قبل البدء.\n"
            f"{booking}\n{phone}"
        )
    elif any(k in text for k in ("تقرير", "report", "نتيجة", "نتائج")):
        body = (
            f"{greet}\nللاستفسار عن التقارير الطبية يرجى التواصل مع العيادة على الرقم +963 932 480 595، "
            "وسنعود إليكم في أقرب وقت خلال ساعات العمل."
        )
    elif any(k in text for k in ("موعد", "حجز", "احجز", "appointment", "book")):
        body = f"{greet}\nلحجز موعد في عيادة الدكتور عبدالله العوض:\n• {booking}\n• {phone}\n{hours}"
    elif any(k in text for k in ("ساعات", "دوام", "وقت", "متى", "تفتح", "hours", "open", "time")):
        body = f"{greet}\n{hours}\n{booking}\n{phone}"
    elif any(k in text for k in ("شكرا", "شكراً", "مشكور", "thanks", "thank")):
        body = f"{greet}\nشكراً لتواصلكم معنا. نتمنى لكم دوام الصحة والعافية."
    else:
        body = (
            f"{greet}\nوصلتنا رسالتكم في عيادة الدكتور عبدالله العوض، وسيتواصل معكم فريق العيادة في أقرب وقت خلال ساعات العمل.\n"
            f"{hours}\n{booking}\n{phone}"
        )
    return body + footer


def _wa_reply_en(text: str, profile_name: str) -> str:
    greet = f"Hello {profile_name} 👋" if profile_name else "Hello 👋"
    hours = "Working hours: daily from 10:00 AM to 8:00 PM."
    booking = "Book online: https://dentalawad.com/en/#booking"
    phone = "Phone: +963 932 480 595"
    footer = "\n— Automated message from Dr. Abdullah Al-Awad Clinic"
    if any(k in text for k in ("emergency", "pain", "swelling", "bleeding", "toothache", "bleeding")):
        body = (
            f"{greet}\nIf you have severe pain, swelling, or unusual bleeding, please call the clinic directly at +963 932 480 595 "
            f"or visit the nearest dental emergency service. Our team will get back to you soon during working hours.\n{hours}"
        )
    elif any(k in text for k in ("address", "location", "map", "where", "directions")):
        body = (
            f"{greet}\nClinic address: Al-Husseiniyah, Rif Dimashq, Syria.\n"
            "Google Maps: https://www.google.com/maps/search/?api=1&query=33.423892,36.354022\n"
            f"{hours}"
        )
    elif any(k in text for k in ("price", "cost", "how much", "fee")):
        body = (
            f"{greet}\nThe cost depends on your case and treatment type. We recommend booking an appointment for an examination "
            f"and a clear explanation of options and expected cost before starting.\n{booking}\n{phone}"
        )
    elif any(k in text for k in ("report", "result")):
        body = (
            f"{greet}\nFor medical reports, please contact the clinic at +963 932 480 595 and our team will get back to you "
            "soon during working hours."
        )
    elif any(k in text for k in ("appointment", "book", "booking", "schedule")):
        body = f"{greet}\nTo book an appointment at Dr. Abdullah Al-Awad Clinic:\n• {booking}\n• {phone}\n{hours}"
    elif any(k in text for k in ("hours", "open", "time", "when")):
        body = f"{greet}\n{hours}\n{booking}\n{phone}"
    elif any(k in text for k in ("thank", "thanks")):
        body = f"{greet}\nThank you for contacting us. We wish you good health."
    else:
        body = (
            f"{greet}\nThank you for your message. Our clinic team will get back to you soon during working hours.\n"
            f"{hours}\n{booking}\n{phone}"
        )
    return body + footer


def _wa_auto_reply(text: str, profile_name: str) -> str:
    raw = str(text or "").strip()
    if re.search(r"[\u0600-\u06FF]", raw):
        return _wa_reply_ar(raw, profile_name)
    return _wa_reply_en(raw.lower(), profile_name)


def _wa_send_text(to_phone: str, body: str) -> tuple[bool, str, dict[str, Any]]:
    url = f"{WA_GRAPH_BASE}/{WA_API_VERSION}/{WA_PHONE_NUMBER_ID}/messages"
    payload = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": to_phone,
        "type": "text",
        "text": {"preview_url": False, "body": body[:4096]},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {WA_ACCESS_TOKEN}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=WA_TIMEOUT_SECONDS) as resp:
            raw = resp.read(1024 * 1024)
            data = json.loads(raw.decode("utf-8", errors="replace")) if raw else {}
            return True, "", data if isinstance(data, dict) else {}
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            detail = exc.read(1000).decode("utf-8", errors="replace")
        except Exception:
            pass
        print(f"WhatsApp send failed: HTTP {exc.code}: {detail[:300]}", flush=True)
        return False, f"HTTP {exc.code}", {}
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        print(f"WhatsApp send failed: {type(exc).__name__}", flush=True)
        return False, type(exc).__name__, {}


def _wa_save_message(conn: sqlite3.Connection, *, wa_id: str, phone: str, profile_name: str,
                     direction: str, body: str, msg_type: str, status: str, is_auto: int) -> int:
    now = db.now_utc()
    cur = conn.execute(
        """INSERT OR IGNORE INTO whatsapp_messages
           (wa_message_id, phone, profile_name, direction, body, msg_type, status, is_auto, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (wa_id, phone, profile_name, direction, body, msg_type, status, is_auto, now, now),
    )
    conn.commit()
    return int(cur.rowcount or 0)


def _wa_process_inbound(msg: dict[str, Any], contacts: dict[str, str]) -> int:
    msg_id = clean(msg.get("id"), 200)
    from_phone = re.sub(r"\D", "", str(msg.get("from") or ""))
    if not msg_id or not from_phone:
        return 0
    mtype = clean(msg.get("type") or "text", 30)
    text = _wa_extract_text(msg)
    profile_name = clean(contacts.get(from_phone, ""), 80)
    conn = db.connect()
    try:
        inserted = _wa_save_message(
            conn, wa_id=msg_id, phone=from_phone, profile_name=profile_name,
            direction="in", body=text, msg_type=mtype, status="received", is_auto=0,
        )
    finally:
        conn.close()
    if not inserted:
        return 0

    # Reply immediately inside the 24h customer service window (non-template service message).
    if WA_ACCESS_TOKEN and WA_PHONE_NUMBER_ID:
        reply = _wa_auto_reply(text, profile_name)
        ok, _err, data = _wa_send_text(from_phone, reply)
        out_id = "local-" + secrets.token_hex(8)
        if ok:
            try:
                out_id = clean(data["messages"][0]["id"], 200) or out_id
            except (KeyError, IndexError, TypeError):
                pass
        conn = db.connect()
        try:
            _wa_save_message(
                conn, wa_id=out_id, phone=from_phone, profile_name=profile_name,
                direction="out", body=reply, msg_type="text",
                status="sent" if ok else "failed", is_auto=1,
            )
        finally:
            conn.close()
    return 1


def _handle_whatsapp_webhook(data: Any) -> int:
    if not isinstance(data, dict):
        return 0
    processed = 0
    for entry in data.get("entry") or []:
        if not isinstance(entry, dict):
            continue
        for change in entry.get("changes") or []:
            if not isinstance(change, dict) or change.get("field") != "messages":
                continue
            value = change.get("value") if isinstance(change.get("value"), dict) else {}
            metadata = value.get("metadata") if isinstance(value.get("metadata"), dict) else {}
            incoming_phone_id = str(metadata.get("phone_number_id") or "")
            if WA_PHONE_NUMBER_ID and incoming_phone_id and incoming_phone_id != WA_PHONE_NUMBER_ID:
                continue

            contacts: dict[str, str] = {}
            for contact in value.get("contacts") or []:
                if isinstance(contact, dict) and contact.get("wa_id"):
                    wa_id = re.sub(r"\D", "", str(contact.get("wa_id")))
                    profile = contact.get("profile") if isinstance(contact.get("profile"), dict) else {}
                    contacts[wa_id] = clean(profile.get("name"), 80)

            statuses = value.get("statuses") or []
            if isinstance(statuses, list) and statuses:
                conn = db.connect()
                try:
                    for status_update in statuses:
                        if not isinstance(status_update, dict):
                            continue
                        sid = clean(status_update.get("id"), 200)
                        new_status = clean(status_update.get("status"), 20)
                        if sid and new_status in ("sent", "delivered", "read", "failed"):
                            conn.execute(
                                "UPDATE whatsapp_messages SET status = ?, updated_at = ? WHERE wa_message_id = ? AND direction = 'out'",
                                (new_status, db.now_utc(), sid),
                            )
                    conn.commit()
                finally:
                    conn.close()

            for msg in value.get("messages") or []:
                if isinstance(msg, dict):
                    processed += _wa_process_inbound(msg, contacts)
    return processed


@app.get("/api/whatsapp/webhook")
def whatsapp_webhook_verify():
    mode = request.args.get("hub.mode") or ""
    token = request.args.get("hub.verify_token") or ""
    challenge = request.args.get("hub.challenge") or ""
    if not WA_VERIFY_TOKEN:
        return Response("WhatsApp webhook is not configured.", status=503, mimetype="text/plain")
    if mode == "subscribe" and token and secrets.compare_digest(token, WA_VERIFY_TOKEN):
        return Response(challenge, status=200, mimetype="text/plain")
    return Response("Forbidden", status=403, mimetype="text/plain")


@app.post("/api/whatsapp/webhook")
def whatsapp_webhook_receive():
    raw = request.get_data(cache=False)
    if not WA_APP_SECRET:
        return Response("WhatsApp webhook is not configured.", status=503, mimetype="text/plain")
    signature = request.headers.get("X-Hub-Signature-256") or ""
    expected = "sha256=" + hmac.new(WA_APP_SECRET.encode("utf-8"), raw, hashlib.sha256).hexdigest()
    if not signature or not hmac.compare_digest(signature, expected):
        return Response("Invalid signature", status=403, mimetype="text/plain")
    try:
        data = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return Response("Bad request", status=400, mimetype="text/plain")
    processed = _handle_whatsapp_webhook(data)
    return jsonify({"ok": True, "processed": processed})


@app.get("/api/admin/telegram/status")
@admin_required
def admin_telegram_status():
    configured = tg_configured()
    chat_id = _tg_admin_chat_id() if configured else ""
    return jsonify({
        "configured": configured,
        "linked": bool(chat_id),
        "bot_username": TG_BOT_USERNAME,
        "bot_link": f"https://t.me/{TG_BOT_USERNAME}",
    })


@app.get("/api/admin/notifications")
@admin_required
def admin_notifications():
    """Polling endpoint for in-app alerts about new website bookings."""
    raw_after = request.args.get("after")
    conn = db.connect()
    try:
        latest = int(conn.execute("SELECT COALESCE(MAX(id), 0) AS m FROM appointments").fetchone()["m"] or 0)
        bookings: list[dict[str, Any]] = []
        if raw_after is not None:
            try:
                after = max(0, int(raw_after))
            except (TypeError, ValueError):
                after = 0
            bookings = db.rows_to_list(conn.execute(
                """SELECT id, patient_id, patient_name, phone, service, date, time, notes, status, created_at
                   FROM appointments
                   WHERE source = 'website' AND id > ? ORDER BY id ASC LIMIT 20""",
                (after,),
            ).fetchall())
        pending_website = conn.execute(
            "SELECT COUNT(*) AS c FROM appointments WHERE source = 'website' AND status = 'pending'"
        ).fetchone()["c"]
    finally:
        conn.close()
    return jsonify({"latest_id": latest, "bookings": bookings, "pending_website": int(pending_website or 0)})


@app.get("/api/admin/push/key")
@admin_required
def admin_push_key():
    public_key, _private_pem = _vapid_keys()
    conn = db.connect()
    try:
        count = conn.execute("SELECT COUNT(*) AS c FROM push_subscriptions").fetchone()["c"]
    finally:
        conn.close()
    return jsonify({"public_key": public_key, "subscriptions": int(count or 0)})


@app.post("/api/admin/push/subscribe")
@admin_required
def admin_push_subscribe():
    data = json_body()
    endpoint = clean(data.get("endpoint"), 1000)
    keys = data.get("keys") if isinstance(data.get("keys"), dict) else {}
    p256dh = clean(keys.get("p256dh"), 300)
    auth = clean(keys.get("auth"), 300)
    allowed_endpoint = (
        endpoint.startswith("https://")
        or endpoint.startswith("http://127.0.0.1")
        or endpoint.startswith("http://localhost")
    )
    if not allowed_endpoint or not p256dh or not auth:
        return api_error("بيانات اشتراك الإشعارات غير صالحة.", 400)
    now = db.now_utc()
    user_agent = clean(request.headers.get("User-Agent"), 300)
    conn = db.connect()
    try:
        conn.execute(
            """INSERT INTO push_subscriptions (endpoint, p256dh, auth, user_agent, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT(endpoint) DO UPDATE SET
                 p256dh = excluded.p256dh, auth = excluded.auth,
                 user_agent = excluded.user_agent, updated_at = excluded.updated_at""",
            (endpoint, p256dh, auth, user_agent, now, now),
        )
        conn.commit()
    finally:
        conn.close()
    return jsonify({"ok": True})


@app.post("/api/admin/push/unsubscribe")
@admin_required
def admin_push_unsubscribe():
    endpoint = clean(json_body().get("endpoint"), 1000)
    if endpoint:
        _push_remove_subscription(endpoint)
    return jsonify({"ok": True})


@app.post("/api/admin/push/test")
@admin_required
def admin_push_test():
    sent = _push_send_all({
        "title": "🦷 إشعار تجريبي — عيادة الدكتور عبدالله العوض",
        "body": "الإشعارات تعمل بنجاح. ستصلك إشعارات الحجوزات الجديدة هنا.",
        "url": "/admin",
        "tag": "clinic-test",
    })
    if not sent:
        return api_error("لم يتم إرسال الإشعار. تأكد من تفعيل الإشعارات على جهاز واحد على الأقل.", 400)
    return jsonify({"ok": True, "sent": sent})


@app.get("/api/admin/whatsapp/messages")
@admin_required
def admin_whatsapp_messages():
    try:
        limit = int(request.args.get("limit") or 20)
    except (TypeError, ValueError):
        limit = 20
    limit = max(1, min(100, limit))
    conn = db.connect()
    try:
        rows = db.rows_to_list(conn.execute(
            "SELECT * FROM whatsapp_messages ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall())
    finally:
        conn.close()
    for row in rows:
        digits = re.sub(r"\D", "", str(row.get("phone") or ""))
        row["display_phone"] = db.pretty_phone("+" + digits) if digits else ""
        row["is_auto"] = bool(row.get("is_auto"))
    ready = wa_configured()
    return jsonify({
        "configured": ready,
        "auto_reply": ready,
        "webhook_url": base_url() + "/api/whatsapp/webhook",
        "messages": rows,
    })


# ---------------------------------------------------------------------------
# Reports + PDF sharing
# ---------------------------------------------------------------------------
REPORT_FIELDS = {
    "title": 140, "visit_date": 10, "complaint": 4000, "diagnosis": 4000,
    "treatment": 5000, "medications": 4000, "follow_up": 1500, "notes": 3000,
}


def _report_select() -> str:
    return """
        SELECT r.*, p.full_name, p.code AS patient_code, p.phone AS patient_phone, p.gender, p.birth_date, p.address,
               p.allergies, p.medical_notes, p.dental_notes,
               CASE WHEN r.share_token IS NOT NULL AND r.share_expires_at > ? THEN 1 ELSE 0 END AS share_active
        FROM reports r
        JOIN patients p ON p.id = r.patient_id
    """


def _get_report(conn: sqlite3.Connection, report_id: int) -> dict[str, Any] | None:
    row = conn.execute(_report_select() + " WHERE r.id = ?", (db.now_utc(), report_id)).fetchone()
    return dict(row) if row else None


def _validate_report_payload(data: dict[str, Any], *, partial: bool) -> tuple[dict[str, Any], str | None]:
    out: dict[str, Any] = {}
    for key, limit in REPORT_FIELDS.items():
        if key in data or not partial:
            out[key] = clean(data.get(key), limit)
    if "title" in out and not out["title"]:
        out["title"] = "تقرير طبي"
    if "visit_date" in out:
        if not out["visit_date"]:
            out["visit_date"] = db.today_clinic()
        if not is_valid_date(out["visit_date"]):
            return out, "تاريخ الزيارة غير صحيح."
    return out, None


# ---------------------------------------------------------------------------
# AI report enhancement (optional; requires AI_API_KEY)
# ---------------------------------------------------------------------------
class AiServiceError(Exception):
    pass


class _AiBadRequest(AiServiceError):
    pass


def _ai_endpoint() -> str:
    if AI_BASE_URL.endswith("/chat/completions"):
        return AI_BASE_URL
    return AI_BASE_URL + "/chat/completions"


def _ai_request(payload: dict[str, Any]) -> dict[str, Any]:
    req = urllib.request.Request(
        _ai_endpoint(),
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": f"Bearer {AI_API_KEY}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=AI_TIMEOUT_SECONDS) as resp:
            raw = resp.read(2 * 1024 * 1024)
            data = json.loads(raw.decode("utf-8", errors="replace"))
            if not isinstance(data, dict):
                raise ValueError("unexpected response")
            return data
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            detail = exc.read(1500).decode("utf-8", errors="replace")
        except Exception:
            pass
        print(f"AI request failed: HTTP {exc.code}: {detail[:300]}", flush=True)
        if exc.code == 400:
            raise _AiBadRequest("bad request") from exc
        if exc.code in (401, 403):
            raise AiServiceError("مفتاح خدمة الذكاء الاصطناعي غير صحيح أو منتهي الصلاحية.") from exc
        if exc.code == 429:
            raise AiServiceError("خدمة الذكاء الاصطناعي مشغولة حالياً. حاول مرة أخرى بعد قليل.") from exc
        raise AiServiceError("تعذّر الاتصال بخدمة الذكاء الاصطناعي حالياً. حاول مرة أخرى.") from exc
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        raise AiServiceError("تعذّر الاتصال بخدمة الذكاء الاصطناعي. تحقق من الاتصال وحاول مرة أخرى.") from exc


def _ai_message_text(data: dict[str, Any]) -> str:
    try:
        content = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise AiServiceError("تعذّر قراءة استجابة خدمة الذكاء الاصطناعي. حاول مرة أخرى.") from exc
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and isinstance(item.get("text"), str):
                parts.append(item["text"])
            elif isinstance(item, str):
                parts.append(item)
        content = "\n".join(parts)
    if not isinstance(content, str) or not content.strip():
        raise AiServiceError("تعذّر قراءة استجابة خدمة الذكاء الاصطناعي. حاول مرة أخرى.")
    return content


def _parse_ai_json(text: str) -> dict[str, Any] | None:
    cleaned = re.sub(r"^```(?:json)?\s*", "", str(text or "").strip(), flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except (ValueError, TypeError):
        pass
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start != -1 and end > start:
        try:
            parsed = json.loads(cleaned[start:end + 1])
            if isinstance(parsed, dict):
                return parsed
        except (ValueError, TypeError):
            pass
    return None


AI_TEXT_LIMITS = {
    "complaint": 4000,
    "diagnosis": 4000,
    "treatment": 5000,
    "medications": 4000,
    "follow_up": 1500,
    "notes": 3000,
}


@app.post("/api/admin/ai/enhance")
@admin_required
def ai_enhance_report():
    if not AI_API_KEY:
        return api_error("خدمة التحسين بالذكاء الاصطناعي غير مفعّلة حالياً. أضف مفتاح API (AI_API_KEY) في إعدادات الخادم ثم أعد التشغيل.", 503)
    data = json_body()
    fields = data.get("fields") if isinstance(data.get("fields"), dict) else {}
    source = {key: clean(fields.get(key), limit) for key, limit in AI_TEXT_LIMITS.items()}
    active = {key: value for key, value in source.items() if value}
    if not active:
        return api_error("لا يوجد نص لتحسينه. اكتب الشكوى أو التشخيص أولاً.")

    system_prompt = (
        "أنت مساعد طبي خبير في طب الأسنان يساعد الطبيب على تحسين صياغة تقريره الطبي باللغة العربية. "
        "أعد صياغة الحقول المعطاة فقط: صحّح الأخطاء الإملائية والنحوية، وحسّن وضوح وترتيب شرح الحالة والتشخيص والعلاج والتعليمات بأسلوب طبي مهني وطبيعي ومختصر. "
        "قواعد مهمة: لا تضف أي معلومة أو تشخيص أو دواء أو جرعة أو مدة علاج غير موجودة في النص الأصلي، ولا تحذف أي معلومة مهمة، "
        "وحافظ على أسماء الأدوية والجرعات والأرقام كما هي، ولا تذكر اسم المريض أو أي بيانات شخصية. "
        "أعد النتيجة بصيغة JSON فقط بدون أي شرح إضافي، وبالمفاتيح التالية فقط للحقول التي تحتوي نصاً: "
        + ", ".join(active.keys())
    )
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": json.dumps({"report_fields": active}, ensure_ascii=False)},
    ]
    payload: dict[str, Any] = {
        "model": AI_MODEL,
        "messages": messages,
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
    }
    try:
        try:
            response_data = _ai_request(payload)
        except _AiBadRequest:
            # Some OpenAI-compatible providers do not support response_format.
            payload.pop("response_format", None)
            response_data = _ai_request(payload)
    except AiServiceError as exc:
        return api_error(str(exc), 502)

    try:
        content = _ai_message_text(response_data)
    except AiServiceError as exc:
        return api_error(str(exc), 502)
    parsed = _parse_ai_json(content)
    if parsed is None:
        return api_error("تعذّر قراءة استجابة خدمة الذكاء الاصطناعي. حاول مرة أخرى.", 502)
    for wrapper in ("fields", "report_fields", "report"):
        if isinstance(parsed.get(wrapper), dict):
            parsed = parsed[wrapper]
            break

    enhanced: dict[str, str] = {}
    for key, original in source.items():
        if not original:
            enhanced[key] = ""
            continue
        value = parsed.get(key)
        if isinstance(value, list):
            value = "\n".join(str(item) for item in value if isinstance(item, (str, int, float)))
        if isinstance(value, str) and value.strip():
            enhanced[key] = clean(value, AI_TEXT_LIMITS[key])
        else:
            enhanced[key] = original
    if not any(parsed.get(key) for key in active):
        return api_error("تعذّر قراءة استجابة خدمة الذكاء الاصطناعي. حاول مرة أخرى.", 502)
    return jsonify({"ok": True, "fields": enhanced, "model": AI_MODEL})


@app.get("/api/admin/monthly-reports")
@admin_required
def monthly_reports():
    month = clean(request.args.get("month"), 7)
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
        month = db.today_clinic()[:7]
    page, per_page = page_args()
    q = clean(request.args.get("q"), 80)
    conn = db.connect()
    try:
        month_reports_total = int(conn.execute(
            "SELECT COUNT(*) AS c FROM reports r WHERE substr(r.visit_date, 1, 7) = ?", (month,)
        ).fetchone()["c"])
        where_sql = " WHERE substr(r.visit_date, 1, 7) = ?"
        where_params: list[Any] = [month]
        if q:
            clause, q_params = search_clause(
                q,
                ["p.full_name", "p.code", "r.title", "r.visit_date", "r.diagnosis", "r.complaint", "r.treatment", "r.medications", "r.follow_up", "r.notes"],
                ["p.phone_norm", "p.phone"],
            )
            if clause:
                where_sql += " AND " + clause
                where_params += q_params
        reports_total = int(conn.execute(
            "SELECT COUNT(*) AS c FROM reports r JOIN patients p ON p.id = r.patient_id" + where_sql, where_params
        ).fetchone()["c"])
        reports_pages = page_count(reports_total, per_page)
        page = min(page, reports_pages)
        reports = db.rows_to_list(conn.execute(
            """SELECT r.id, r.patient_id, r.appointment_id, r.title, r.visit_date, r.created_at, r.updated_at,
                      r.share_expires_at,
                      CASE WHEN r.share_token IS NOT NULL AND r.share_expires_at > ? THEN 1 ELSE 0 END AS share_active,
                      p.full_name, p.code AS patient_code, p.phone AS patient_phone
               FROM reports r JOIN patients p ON p.id = r.patient_id""" + where_sql
            + " ORDER BY r.visit_date DESC, r.id DESC LIMIT ? OFFSET ?",
            (db.now_utc(), *where_params, per_page, (page - 1) * per_page),
        ).fetchall())
        appt_rows = conn.execute(
            "SELECT status, COUNT(*) AS c FROM appointments WHERE substr(date, 1, 7) = ? GROUP BY status",
            (month,),
        ).fetchall()
        status_counts = {status: 0 for status in db.APPOINTMENT_STATUSES}
        for row in appt_rows:
            if row["status"] in status_counts:
                status_counts[row["status"]] = int(row["c"])
        new_patients = int(conn.execute(
            "SELECT COUNT(*) AS c FROM patients WHERE substr(created_at, 1, 7) = ?", (month,)
        ).fetchone()["c"])
        services = db.rows_to_list(conn.execute(
            """SELECT service, COUNT(*) AS count FROM appointments
               WHERE substr(date, 1, 7) = ? GROUP BY service ORDER BY count DESC, service ASC LIMIT 6""",
            (month,),
        ).fetchall())
        month_rows = conn.execute(
            """SELECT substr(visit_date, 1, 7) AS m FROM reports
               UNION SELECT substr(date, 1, 7) AS m FROM appointments
               UNION SELECT substr(created_at, 1, 7) AS m FROM patients"""
        ).fetchall()
        current = db.today_clinic()[:7]
        months = sorted(
            {row["m"] for row in month_rows if row["m"] and re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", row["m"])}
            | {current, month},
            reverse=True,
        )
        return jsonify({
            "month": month,
            "today": db.today_clinic(),
            "stats": {
                "reports": month_reports_total,
                "appointments": sum(status_counts.values()),
                "completed": status_counts["completed"],
                "pending": status_counts["pending"],
                "confirmed": status_counts["confirmed"],
                "cancelled": status_counts["cancelled"],
                "new_patients": new_patients,
            },
            "services": services,
            "reports": reports,
            "reports_total": reports_total,
            "reports_page": page,
            "reports_pages": reports_pages,
            "reports_per_page": per_page,
            "available_months": months,
        })
    finally:
        conn.close()


@app.get("/api/admin/reports")
@admin_required
def list_reports():
    q = clean(request.args.get("q"), 80)
    patient_id = request.args.get("patient_id", type=int)
    page, per_page = page_args()
    where: list[str] = []
    where_params: list[Any] = []
    if patient_id:
        where.append("r.patient_id = ?")
        where_params.append(patient_id)
    if q:
        clause, q_params = search_clause(
            q,
            ["p.full_name", "p.code", "r.title", "r.visit_date", "r.diagnosis", "r.complaint", "r.treatment", "r.medications", "r.follow_up", "r.notes"],
            ["p.phone_norm", "p.phone"],
        )
        if clause:
            where.append(clause)
            where_params += q_params
    where_sql = (" WHERE " + " AND ".join(where)) if where else ""
    conn = db.connect()
    try:
        total = int(conn.execute(
            "SELECT COUNT(*) AS c FROM reports r JOIN patients p ON p.id = r.patient_id" + where_sql,
            where_params,
        ).fetchone()["c"])
        pages = page_count(total, per_page)
        page = min(page, pages)
        rows = db.rows_to_list(conn.execute(
            """SELECT r.id, r.patient_id, r.appointment_id, r.title, r.visit_date, r.created_at, r.updated_at,
                   r.share_expires_at,
                   CASE WHEN r.share_token IS NOT NULL AND r.share_expires_at > ? THEN 1 ELSE 0 END AS share_active,
                   p.full_name, p.code AS patient_code, p.phone AS patient_phone
            FROM reports r JOIN patients p ON p.id = r.patient_id""" + where_sql
            + " ORDER BY r.visit_date DESC, r.id DESC LIMIT ? OFFSET ?",
            [db.now_utc(), *where_params, per_page, (page - 1) * per_page],
        ).fetchall())
        return jsonify({"reports": rows, "total": total, "page": page, "pages": pages, "per_page": per_page})
    finally:
        conn.close()


@app.post("/api/admin/reports")
@admin_required
def create_report():
    data = json_body()
    patient_id = data.get("patient_id")
    try:
        patient_id = int(patient_id)
    except (TypeError, ValueError):
        return api_error("يرجى اختيار المريض.")
    payload, error = _validate_report_payload(data, partial=False)
    if error:
        return api_error(error)
    conn = db.connect()
    try:
        patient = conn.execute("SELECT id FROM patients WHERE id = ?", (patient_id,)).fetchone()
        if not patient:
            return api_error("المريض غير موجود.", 404)
        appt_id = data.get("appointment_id")
        if appt_id:
            try:
                appt_id = int(appt_id)
            except (TypeError, ValueError):
                appt_id = None
            if appt_id and not conn.execute("SELECT id FROM appointments WHERE id = ? AND patient_id = ?", (appt_id, patient_id)).fetchone():
                appt_id = None
        else:
            appt_id = None
        now = db.now_utc()
        cur = conn.execute(
            """INSERT INTO reports (patient_id, appointment_id, title, visit_date, complaint, diagnosis, treatment,
                                    medications, follow_up, notes, doctor_name, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (patient_id, appt_id, payload["title"], payload["visit_date"], payload["complaint"], payload["diagnosis"],
             payload["treatment"], payload["medications"], payload["follow_up"], payload["notes"], DOCTOR_NAME, now, now),
        )
        conn.commit()
        report = _get_report(conn, int(cur.lastrowid))
        return jsonify({"report": report}), 201
    finally:
        conn.close()


@app.get("/api/admin/reports/<int:report_id>")
@admin_required
def get_report(report_id: int):
    conn = db.connect()
    try:
        report = _get_report(conn, report_id)
        if not report:
            return api_error("التقرير غير موجود.", 404)
        report["share_url"] = f"{base_url()}/r/{report['share_token']}" if report.get("share_active") and report.get("share_token") else ""
        return jsonify({"report": report})
    finally:
        conn.close()


@app.patch("/api/admin/reports/<int:report_id>")
@admin_required
def update_report(report_id: int):
    data = json_body()
    payload, error = _validate_report_payload(data, partial=True)
    if error:
        return api_error(error)
    conn = db.connect()
    try:
        if not conn.execute("SELECT id FROM reports WHERE id = ?", (report_id,)).fetchone():
            return api_error("التقرير غير موجود.", 404)
        if not payload:
            return api_error("لا توجد تغييرات لحفظها.")
        payload["updated_at"] = db.now_utc()
        cols = ", ".join(f"{k} = ?" for k in payload.keys())
        conn.execute(f"UPDATE reports SET {cols} WHERE id = ?", [*payload.values(), report_id])
        conn.commit()
        report = _get_report(conn, report_id)
        if report:
            report["share_url"] = f"{base_url()}/r/{report['share_token']}" if report.get("share_active") and report.get("share_token") else ""
        return jsonify({"report": report})
    finally:
        conn.close()


@app.delete("/api/admin/reports/<int:report_id>")
@admin_required
def delete_report(report_id: int):
    conn = db.connect()
    try:
        cur = conn.execute("DELETE FROM reports WHERE id = ?", (report_id,))
        conn.commit()
        if cur.rowcount == 0:
            return api_error("التقرير غير موجود.", 404)
        return jsonify({"ok": True})
    finally:
        conn.close()


@app.post("/api/admin/reports/<int:report_id>/share")
@admin_required
def share_report(report_id: int):
    data = json_body()
    regenerate = bool(data.get("regenerate"))
    try:
        days = int(data.get("days") or SHARE_EXPIRY_DAYS)
    except (TypeError, ValueError):
        days = SHARE_EXPIRY_DAYS
    days = max(1, min(60, days))
    conn = db.connect()
    try:
        report = conn.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
        if not report:
            return api_error("التقرير غير موجود.", 404)
        now_iso = db.now_utc()
        valid = bool(report["share_token"]) and bool(report["share_expires_at"]) and report["share_expires_at"] > now_iso
        token = report["share_token"]
        expires = report["share_expires_at"]
        if regenerate or not valid:
            token = secrets.token_urlsafe(32)
            expires = db.add_days_iso(days)
            conn.execute("UPDATE reports SET share_token = ?, share_expires_at = ?, updated_at = ? WHERE id = ?",
                         (token, expires, now_iso, report_id))
            conn.commit()
        return jsonify({"token": token, "share_url": f"{base_url()}/r/{token}", "expires_at": expires,
                        "share_expiry_days": SHARE_EXPIRY_DAYS})
    finally:
        conn.close()


@app.post("/api/admin/reports/<int:report_id>/revoke-share")
@admin_required
def revoke_report_share(report_id: int):
    conn = db.connect()
    try:
        cur = conn.execute("UPDATE reports SET share_token = NULL, share_expires_at = NULL, updated_at = ? WHERE id = ?",
                           (db.now_utc(), report_id))
        conn.commit()
        if cur.rowcount == 0:
            return api_error("التقرير غير موجود.", 404)
        return jsonify({"ok": True})
    finally:
        conn.close()


def _report_for_pdf(conn: sqlite3.Connection, where_sql: str, params: tuple[Any, ...]) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    row = conn.execute(_report_select() + " " + where_sql, (db.now_utc(), *params)).fetchone()
    if not row:
        return None, None
    report = dict(row)
    patient = {
        "id": report.pop("patient_id"),
        "full_name": report.pop("full_name"), "code": report.pop("patient_code"),
        "phone": report.pop("patient_phone"), "gender": report.pop("gender"),
        "birth_date": report.pop("birth_date"), "address": report.pop("address"),
        "allergies": report.pop("allergies"), "medical_notes": report.pop("medical_notes"),
        "dental_notes": report.pop("dental_notes"),
    }
    return report, patient


def _pdf_response(report: dict[str, Any], patient: dict[str, Any], *, as_attachment: bool) -> Response:
    pdf_bytes = build_report_pdf(report, patient)
    filename = f"report-{patient.get('code') or 'patient'}-{report.get('visit_date') or 'visit'}.pdf"
    resp = send_file(io.BytesIO(pdf_bytes), mimetype="application/pdf", as_attachment=as_attachment, download_name=filename, max_age=0)
    resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    resp.headers["X-Robots-Tag"] = "noindex, nofollow, noarchive"
    return resp


@app.get("/api/admin/reports/<int:report_id>/pdf")
@admin_required
def report_pdf(report_id: int):
    conn = db.connect()
    try:
        report, patient = _report_for_pdf(conn, "WHERE r.id = ?", (report_id,))
        if not report or not patient:
            return api_error("التقرير غير موجود.", 404)
        return _pdf_response(report, patient, as_attachment=request.args.get("download") == "1")
    finally:
        conn.close()


@app.get("/r/<token>")
def shared_report_pdf(token: str):
    if not re.fullmatch(r"[A-Za-z0-9_\-]{20,80}", token or ""):
        return Response("الرابط غير صالح أو انتهت صلاحيته.", status=404, mimetype="text/plain; charset=utf-8")
    conn = db.connect()
    try:
        report, patient = _report_for_pdf(conn, "WHERE r.share_token = ?", (token,))
        if not report or not patient:
            return Response("الرابط غير صالح أو انتهت صلاحيته.", status=404, mimetype="text/plain; charset=utf-8")
        expires = parse_iso_utc(report.get("share_expires_at"))
        if not expires or expires <= datetime.now(timezone.utc):
            return Response("انتهت صلاحية رابط التقرير. يرجى التواصل مع العيادة للحصول على رابط جديد.", status=410, mimetype="text/plain; charset=utf-8")
        return _pdf_response(report, patient, as_attachment=False)
    finally:
        conn.close()


@app.get("/api/health")
def api_health():
    try:
        conn = db.connect()
        conn.execute("SELECT 1").fetchone()
        conn.close()
        return jsonify({"ok": True})
    except Exception:
        return jsonify({"ok": False}), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT") or 8001)
    app.run(host="127.0.0.1", port=port, debug=False)

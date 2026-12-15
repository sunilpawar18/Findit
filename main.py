import os
import random
import smtplib
import threading
import time
from email.message import EmailMessage
from pathlib import Path

from dotenv import load_dotenv
from email_validator import EmailNotValidError, validate_email
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from db import creatconn
from vision_poc import (
    clear_active_alert_session,
    disable_vision_capture,
    enable_vision_capture,
    get_latest_annotated_jpeg,
    recent_alerts,
    run_vision_poc,
    set_active_alert_session,
    set_signup_alert_email,
)

load_dotenv()

app = FastAPI(title="FindIt AI API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

SNAPSHOT_DIR = Path("snapshots")
SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/snapshots", StaticFiles(directory=str(SNAPSHOT_DIR)), name="snapshots")

vision_stop_event = threading.Event()
vision_thread: threading.Thread | None = None

pending_otps: dict[str, dict] = {}
OTP_TTL_SECONDS = 300


class SignupRequest(BaseModel):
    full_name: str
    email: str


class VerifyOtpRequest(BaseModel):
    email: str
    otp: str


class RestoreSessionRequest(BaseModel):
    email: str
    user_id: int = 1


def get_db_connection():
    conn = creatconn()
    if conn is None:
        raise HTTPException(status_code=500, detail="Database connection failed")
    return conn


def send_otp_email(to_email: str, otp: str) -> None:
    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    sender_email = os.getenv("SMTP_SENDER", "").strip()
    app_password = os.getenv("SMTP_APP_PASSWORD", "").replace(" ", "").strip()

    if not sender_email or not app_password:
        print(f"[DEV OTP] Email: {to_email} | OTP: {otp}")
        return

    msg = EmailMessage()
    msg["Subject"] = "FindIt AI — Verify Your Email (OTP)"
    msg["From"] = sender_email
    msg["To"] = to_email
    msg.set_content(
        f"Your FindIt AI verification code is: {otp}\n\n"
        f"This code expires in 5 minutes."
    )

    with smtplib.SMTP(smtp_host, smtp_port) as server:
        server.starttls()
        server.login(sender_email, app_password)
        server.send_message(msg)


def iter_mjpeg_frames():
    while True:
        frame_bytes = get_latest_annotated_jpeg()
        if frame_bytes is not None:
            yield (
                b"--frame\r\n"
                b"Content-Type: image/jpeg\r\n\r\n" + frame_bytes + b"\r\n"
            )
        time.sleep(0.05)


@app.on_event("startup")
def start_vision_on_boot():
    global vision_thread
    vision_stop_event.clear()
    vision_thread = threading.Thread(
        target=run_vision_poc,
        kwargs={"show_window": False, "stop_event": vision_stop_event},
        daemon=True,
    )
    vision_thread.start()


@app.on_event("shutdown")
def stop_vision_on_shutdown():
    vision_stop_event.set()
    if vision_thread and vision_thread.is_alive():
        vision_thread.join(timeout=3.0)


@app.post("/auth/signup-send-otp")
def signup_send_otp(payload: SignupRequest):
    full_name = payload.full_name.strip()
    if not full_name:
        raise HTTPException(status_code=400, detail="Full name is required")

    try:
        email_info = validate_email(payload.email.strip(), check_deliverability=False)
        normalized_email = email_info.normalized
    except EmailNotValidError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid email: {exc}")

    set_signup_alert_email(normalized_email)
    enable_vision_capture()

    otp = f"{random.randint(100000, 999999)}"
    pending_otps[normalized_email] = {
        "otp": otp,
        "expires_at": time.time() + OTP_TTL_SECONDS,
        "full_name": full_name,
    }

    try:
        send_otp_email(normalized_email, otp)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to send OTP email: {exc}")

    return {"message": "OTP sent to your email", "email": normalized_email}


@app.post("/auth/verify-otp")
def verify_otp(payload: VerifyOtpRequest):
    try:
        email_info = validate_email(payload.email.strip(), check_deliverability=False)
        normalized_email = email_info.normalized
    except EmailNotValidError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid email: {exc}")

    record = pending_otps.get(normalized_email)
    if not record:
        raise HTTPException(status_code=400, detail="No pending OTP found for this email")

    if time.time() > record["expires_at"]:
        pending_otps.pop(normalized_email, None)
        raise HTTPException(status_code=400, detail="OTP has expired. Please request a new one.")

    if payload.otp.strip() != record["otp"]:
        raise HTTPException(status_code=400, detail="Invalid OTP")

    full_name = record["full_name"]
    pending_otps.pop(normalized_email, None)

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT user_id, full_name, email FROM users WHERE email = %s",
            (normalized_email,),
        )
        existing = cursor.fetchone()
        if existing:
            cursor.execute(
                "UPDATE users SET full_name = %s WHERE user_id = %s",
                (full_name, existing["user_id"]),
            )
            conn.commit()
            user_id = int(existing["user_id"])
        else:
            cursor.execute(
                "INSERT INTO users (full_name, email) VALUES (%s, %s)",
                (full_name, normalized_email),
            )
            conn.commit()
            user_id = int(cursor.lastrowid)

        set_active_alert_session(normalized_email, user_id=user_id)
        enable_vision_capture()

        return {
            "verified": True,
            "user_id": user_id,
            "full_name": full_name,
            "email": normalized_email,
        }
    finally:
        cursor.close()
        conn.close()


@app.post("/auth/restore-session")
def restore_session(payload: RestoreSessionRequest):
    set_active_alert_session(payload.email, user_id=payload.user_id)
    enable_vision_capture()
    return {"restored": True}


@app.post("/auth/logout")
def logout_user():
    clear_active_alert_session()
    disable_vision_capture()
    return {"logged_out": True}


@app.get("/vision/stream")
def vision_stream():
    return StreamingResponse(
        iter_mjpeg_frames(),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


@app.get("/alerts/lost")
def get_lost_alerts():
    return {"alerts": recent_alerts}


@app.get("/")
def root():
    return {"message": "FindIt AI API is running", "docs": "/docs"}


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.get("/search")
def search_object(
    name: str = Query(..., min_length=1, description="Object name to search"),
    user_id: int = 1,
):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT
                d.detection_id,
                o.object_name,
                o.category,
                d.track_id,
                d.confidence,
                d.timestamp AS last_seen,
                c.camera_name,
                c.location_label,
                s.image_path
            FROM detections d
            JOIN objects o ON d.object_id = o.object_id
            JOIN cameras c ON d.camera_id = c.camera_id
            LEFT JOIN snapshots s ON d.detection_id = s.detection_id
            WHERE o.user_id = %s
              AND LOWER(o.object_name) LIKE LOWER(%s)
            ORDER BY d.timestamp DESC, d.detection_id DESC
            LIMIT 1
            """,
            (user_id, f"%{name.strip()}%"),
        )
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail=f"No sighting found for '{name}'")

        if row.get("image_path"):
            row["snapshot_url"] = f"/snapshots/{Path(row['image_path']).name}"
        else:
            row["snapshot_url"] = None

        return row
    finally:
        cursor.close()
        conn.close()


@app.get("/detections/recent")
def recent_detections(limit: int = 20, user_id: int = 1):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT
                d.detection_id,
                o.object_name,
                d.track_id,
                d.confidence,
                d.timestamp AS last_seen,
                c.camera_name,
                c.location_label,
                s.image_path
            FROM detections d
            JOIN objects o ON d.object_id = o.object_id
            JOIN cameras c ON d.camera_id = c.camera_id
            LEFT JOIN snapshots s ON d.detection_id = s.detection_id
            WHERE o.user_id = %s
            ORDER BY d.timestamp DESC, d.detection_id DESC
            LIMIT %s
            """,
            (user_id, limit),
        )
        rows = cursor.fetchall()
        for r in rows:
            if r.get("image_path"):
                r["snapshot_url"] = f"/snapshots/{Path(r['image_path']).name}"
            else:
                r["snapshot_url"] = None
        return {"items": rows}
    finally:
        cursor.close()
        conn.close()

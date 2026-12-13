import mimetypes
import os
import smtplib
import time
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path

import cv2
from dotenv import load_dotenv
from email_validator import EmailNotValidError, validate_email
from ultralytics import YOLO

from db_logger import DetectionLogger

load_dotenv()

recent_alerts: list[dict] = []
active_alert_email: str | None = None
active_user_id: int = 1
vision_enabled: bool = False


def set_signup_alert_email(email: str) -> str:
    global active_alert_email
    normalized = validate_email(email.strip(), check_deliverability=False).normalized
    active_alert_email = normalized
    return normalized


def set_active_alert_session(email: str, user_id: int = 1) -> None:
    global active_alert_email, active_user_id
    active_alert_email = validate_email(email.strip(), check_deliverability=False).normalized
    active_user_id = int(user_id)


def clear_active_alert_session() -> None:
    global active_alert_email
    active_alert_email = None


def enable_vision_capture() -> None:
    global vision_enabled
    vision_enabled = True


def disable_vision_capture() -> None:
    global vision_enabled
    vision_enabled = False


def get_active_alert_email() -> str | None:
    if not active_alert_email:
        return None
    try:
        return validate_email(active_alert_email.strip(), check_deliverability=False).normalized
    except EmailNotValidError:
        return None


def format_missing_item_message(item_name: str) -> str:
    cleaned = " ".join(item_name.strip().split())
    if cleaned.lower().startswith("missing "):
        return cleaned
    return f"missing {cleaned}"


def send_lost_item_email(
    recipient_email: str | None,
    item_name: str,
    snapshot_path: str | None = None,
) -> bool:
    if not recipient_email or not recipient_email.strip():
        print(f"[ALERT SKIPPED - No recipient email] {item_name}")
        return False

    try:
        target = validate_email(recipient_email.strip(), check_deliverability=False).normalized
    except EmailNotValidError as exc:
        print(f"[ALERT SKIPPED - Invalid email '{recipient_email}']: {exc}")
        return False

    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    sender_email = os.getenv("SMTP_SENDER", "").strip()
    app_password = os.getenv("SMTP_APP_PASSWORD", "").replace(" ", "").strip()

    alert_text = format_missing_item_message(item_name)

    if not sender_email or not app_password:
        print(f"[ALERT LOGGED - SMTP not set] {alert_text} -> {target} (snap={snapshot_path})")
        return False

    msg = EmailMessage()
    msg["Subject"] = alert_text
    msg["From"] = sender_email
    msg["To"] = target
    msg.set_content(alert_text)

    if snapshot_path:
        snap_file = Path(snapshot_path)
        if snap_file.is_file():
            mime_type, _ = mimetypes.guess_type(snap_file.name)
            maintype, subtype = (
                mime_type.split("/", 1) if mime_type and "/" in mime_type else ("image", "jpeg")
            )
            msg.add_attachment(
                snap_file.read_bytes(),
                maintype=maintype,
                subtype=subtype,
                filename=snap_file.name,
            )

    with smtplib.SMTP(smtp_host, smtp_port) as server:
        server.starttls()
        server.login(sender_email, app_password)
        server.send_message(msg)

    print(f"[EMAIL SENT -> {target}] {alert_text}")
    return True


def run_vision_poc(
    model_name: str = "yolov8n.pt",
    camera_index: int = 0,
    conf_threshold: float = 0.5,
    cooldown_seconds: float = 5.0,
    missing_alert_seconds: float = 6.5,
    snapshot_dir: str = "snapshots",
    target_labels: set[str] | None = None,
    flip_code: int | None = 1,
    show_window: bool = True,
    stop_event=None,
) -> None:
    out_dir = Path(snapshot_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    model = YOLO(model_name)
    logger = DetectionLogger(user_id=active_user_id, camera_id=1)

    cap = None
    last_saved: dict[int, float] = {}
    active_tracks: dict[int, dict] = {}

    try:
        while True:
            if stop_event is not None and stop_event.is_set():
                break

            if not vision_enabled:
                if cap is not None:
                    cap.release()
                    cap = None
                    active_tracks.clear()
                    last_saved.clear()
                    print("[VISION PAUSED] User logged out — camera released.")
                time.sleep(0.2)
                continue

            if cap is None:
                cap = cv2.VideoCapture(camera_index)
                if not cap.isOpened():
                    cap = None
                    time.sleep(0.5)
                    continue
                print("[VISION STARTED] User signed in — camera capturing.")

            if logger.user_id != active_user_id:
                logger.user_id = active_user_id

            ok, frame = cap.read()
            if not ok or frame is None:
                time.sleep(0.1)
                continue

            if flip_code is not None:
                frame = cv2.flip(frame, flip_code)

            results = model.track(
                source=frame,
                persist=True,
                conf=conf_threshold,
                tracker="bytetrack.yaml",
                verbose=False,
            )

            result = results[0]
            boxes = result.boxes
            annotated_frame = frame.copy()
            now = time.monotonic()

            if boxes is not None and boxes.id is not None:
                xyxy_list = boxes.xyxy.cpu().numpy()
                ids_list = boxes.id.int().cpu().tolist()
                cls_list = boxes.cls.int().cpu().tolist()
                conf_list = boxes.conf.cpu().numpy()

                for box, track_id, cls_id, conf in zip(
                    xyxy_list, ids_list, cls_list, conf_list
                ):
                    label = model.names[int(cls_id)]
                    if target_labels is not None and label not in target_labels:
                        continue

                    tid = int(track_id)
                    x1, y1, x2, y2 = map(int, box)
                    x1, y1 = max(0, x1), max(0, y1)
                    x2, y2 = min(frame.shape[1], x2), min(frame.shape[0], y2)

                    prev_track = active_tracks.get(tid)
                    if prev_track and prev_track.get("alert_sent"):
                        print(f"[RETURNED] '{label}' (ID:{tid}) back in view")

                    active_tracks[tid] = {
                        "label": label,
                        "detection_id": prev_track.get("detection_id") if prev_track else tid,
                        "last_seen_mono": now,
                        "last_seen_dt": datetime.now(),
                        "snapshot_path": prev_track.get("snapshot_path") if prev_track else None,
                        "alert_sent": False,
                    }

                    if show_window:
                        caption = f"ID:{tid} {label} {conf:.2f}"
                        cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), (0, 200, 0), 2)
                        cv2.putText(
                            annotated_frame,
                            caption,
                            (x1, max(20, y1 - 8)),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.6,
                            (0, 200, 0),
                            2,
                        )

                    prev_time = last_saved.get(tid, -cooldown_seconds)
                    if now - prev_time >= cooldown_seconds:
                        last_saved[tid] = now
                        seen_at = datetime.now()
                        stamp = seen_at.strftime("%Y%m%d_%H%M%S_%f")[:-3]
                        filename = f"{label.replace(' ', '_')}_id{tid}_{stamp}.jpg"
                        filepath = out_dir / filename
                        norm_path = str(filepath).replace("\\", "/")

                        crop = frame[y1:y2, x1:x2]
                        image_to_save = crop if crop.size > 0 else frame
                        cv2.imwrite(str(filepath), image_to_save)

                        detection_id = logger.log_detection(
                            label=label,
                            track_id=tid,
                            confidence=float(conf),
                            seen_at=seen_at,
                            snapshot_path=norm_path,
                        )
                        active_tracks[tid]["detection_id"] = detection_id
                        active_tracks[tid]["snapshot_path"] = norm_path
                        print(f"[LOGGED id={detection_id}] {label} -> {norm_path}")

            for tid, info in active_tracks.items():
                absent_for = now - info["last_seen_mono"]
                if absent_for >= missing_alert_seconds and not info["alert_sent"]:
                    info["alert_sent"] = True
                    snap = info["snapshot_path"]
                    snap_url = f"/snapshots/{Path(snap).name}" if snap else None
                    item_id = info.get("detection_id") or tid
                    item_name = info["label"]
                    recipient = get_active_alert_email()

                    emailed = False
                    try:
                        emailed = send_lost_item_email(
                            recipient_email=recipient,
                            item_name=item_name,
                            snapshot_path=snap,
                        )
                    except Exception as e:
                        print(f"[EMAIL ERROR] {e}")

                    recent_alerts.insert(
                        0,
                        {
                            "id": f"{tid}_{int(time.time() * 1000)}",
                            "item_id": item_id,
                            "object_name": item_name,
                            "track_id": tid,
                            "missing_seconds": round(absent_for, 1),
                            "last_seen": info["last_seen_dt"].strftime("%Y-%m-%d %H:%M:%S"),
                            "alerted_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                            "snapshot_url": snap_url,
                            "email_sent": emailed,
                        },
                    )
                    del recent_alerts[20:]

            if show_window:
                cv2.imshow("FindIt AI - YOLO + ByteTrack PoC", annotated_frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
            else:
                time.sleep(0.01)

    finally:
        if cap is not None:
            cap.release()
        if show_window:
            cv2.destroyAllWindows()
        logger.close()


if __name__ == "__main__":
    enable_vision_capture()
    run_vision_poc(show_window=True)
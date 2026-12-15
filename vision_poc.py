import mimetypes
import os
import smtplib
import threading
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

EXCLUDED_LABELS: set[str] = {"person"}

state_lock = threading.Lock()
recent_alerts: list[dict] = []
latest_frame_jpeg: bytes | None = None
active_alert_email: str | None = None
active_user_id: int = 1
vision_enabled: bool = False


def set_latest_annotated_jpeg(frame) -> None:
    global latest_frame_jpeg
    if frame is None:
        with state_lock:
            latest_frame_jpeg = None
        return
    ok, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
    if ok:
        with state_lock:
            latest_frame_jpeg = buf.tobytes()


def get_latest_annotated_jpeg() -> bytes | None:
    with state_lock:
        return latest_frame_jpeg


def set_signup_alert_email(email: str, user_id: int | None = None) -> str:
    global active_alert_email, active_user_id
    normalized = validate_email(email.strip(), check_deliverability=False).normalized
    with state_lock:
        active_alert_email = normalized
        if user_id is not None:
            active_user_id = int(user_id)
    return normalized


def set_active_alert_session(email: str, user_id: int = 1) -> None:
    global active_alert_email, active_user_id
    normalized = validate_email(email.strip(), check_deliverability=False).normalized
    with state_lock:
        active_alert_email = normalized
        active_user_id = int(user_id)


def clear_active_alert_session() -> None:
    global active_alert_email
    with state_lock:
        active_alert_email = None


def enable_vision_capture() -> None:
    global vision_enabled
    with state_lock:
        vision_enabled = True
        email = active_alert_email
        uid = active_user_id
    print(
        f"[VISION FLAG] enable_vision_capture() -> vision_enabled=True, "
        f"email={email}, user_id={uid}"
    )


def disable_vision_capture() -> None:
    global vision_enabled
    with state_lock:
        vision_enabled = False
    set_latest_annotated_jpeg(None)
    print("[VISION FLAG] disable_vision_capture() -> vision_enabled=False")


def is_vision_enabled() -> bool:
    with state_lock:
        return vision_enabled


def get_active_user_id() -> int:
    with state_lock:
        return active_user_id


def get_active_alert_email() -> str | None:
    with state_lock:
        raw_email = active_alert_email
    if not raw_email:
        return None
    try:
        return validate_email(raw_email.strip(), check_deliverability=False).normalized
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


def _open_camera(camera_index: int):
    if os.name == "nt":
        cap = cv2.VideoCapture(camera_index, cv2.CAP_DSHOW)
        if cap.isOpened():
            return cap
        cap.release()
    cap = cv2.VideoCapture(camera_index)
    if cap.isOpened():
        return cap
    cap.release()
    return None


def run_vision_poc(
    model_name: str = "yolov8s.pt",
    camera_index: int = 0,
    conf_threshold: float = 0.68,
    min_hits: int = 4,
    min_box_area_ratio: float = 0.005,
    max_box_area_ratio: float = 0.75,
    cooldown_seconds: float = 5.0,
    missing_alert_seconds: float = 6.5,
    snapshot_dir: str = "snapshots",
    target_labels: set[str] | None = None,
    flip_code: int | None = 1,
    show_window: bool = False,
    stop_event=None,
) -> None:
    out_dir = Path(snapshot_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"[VISION THREAD] Loading YOLO model ({model_name})...")
    model = YOLO(model_name)
    print("[VISION THREAD] Ready and waiting for signup/login...")

    logger: DetectionLogger | None = None
    cap = None
    paused_logged = False
    last_db_error_at = 0.0
    last_cam_error_at = 0.0
    last_saved: dict[int, float] = {}
    candidate_tracks: dict[int, dict] = {}
    active_tracks: dict[int, dict] = {}

    try:
        while True:
            if stop_event is not None and stop_event.is_set():
                break

            if not is_vision_enabled():
                if cap is not None:
                    cap.release()
                    cap = None
                    candidate_tracks.clear()
                    active_tracks.clear()
                    last_saved.clear()
                    model = YOLO(model_name)
                set_latest_annotated_jpeg(None)
                if logger is not None:
                    logger.close()
                    logger = None
                if not paused_logged:
                    print("[VISION PAUSED] Camera released.")
                    paused_logged = True
                time.sleep(0.2)
                continue

            paused_logged = False
            desired_user_id = get_active_user_id()

            if logger is None:
                try:
                    logger = DetectionLogger(user_id=desired_user_id, camera_id=1)
                except Exception as db_err:
                    now_err = time.monotonic()
                    if now_err - last_db_error_at >= 3.0:
                        print(f"[VISION ERROR] DB logger init failed: {db_err}")
                        last_db_error_at = now_err
                    time.sleep(1.0)
                    continue

            if cap is None:
                cap = _open_camera(camera_index)
                if cap is None:
                    now_err = time.monotonic()
                    if now_err - last_cam_error_at >= 3.0:
                        print(
                            f"[VISION ERROR] Could not open camera index {camera_index}. Retrying..."
                        )
                        last_cam_error_at = now_err
                    time.sleep(1.0)
                    continue
                print(
                    f"[VISION STARTED] Camera capturing (user_id={desired_user_id}, "
                    f"email={get_active_alert_email()})."
                )

            if logger.user_id != desired_user_id:
                logger.user_id = desired_user_id

            ok, frame = cap.read()
            if not ok or frame is None:
                time.sleep(0.1)
                continue

            if flip_code is not None:
                frame = cv2.flip(frame, flip_code)

            frame_h, frame_w = frame.shape[:2]
            frame_area = float(frame_h * frame_w)

            results = model.track(
                source=frame,
                persist=True,
                conf=conf_threshold,
                iou=0.5,
                tracker="bytetrack.yaml",
                verbose=False,
            )

            result = results[0]
            boxes = result.boxes
            annotated_frame = frame.copy()
            now = time.monotonic()
            seen_this_frame: set[int] = set()

            if boxes is not None and boxes.id is not None:
                xyxy_list = boxes.xyxy.cpu().numpy()
                ids_list = boxes.id.int().cpu().tolist()
                cls_list = boxes.cls.int().cpu().tolist()
                conf_list = boxes.conf.cpu().numpy()

                for box, track_id, cls_id, conf in zip(
                    xyxy_list, ids_list, cls_list, conf_list
                ):
                    if float(conf) < conf_threshold:
                        continue

                    label = model.names[int(cls_id)]
                    if label in EXCLUDED_LABELS:
                        continue
                    if target_labels is not None and label not in target_labels:
                        continue

                    tid = int(track_id)
                    x1, y1, x2, y2 = map(int, box)
                    x1, y1 = max(0, x1), max(0, y1)
                    x2, y2 = min(frame_w, x2), min(frame_h, y2)

                    box_area_ratio = ((x2 - x1) * (y2 - y1)) / frame_area
                    if box_area_ratio < min_box_area_ratio or box_area_ratio > max_box_area_ratio:
                        continue

                    seen_this_frame.add(tid)

                    if tid not in active_tracks:
                        cand = candidate_tracks.get(tid)
                        if cand and cand["label"] == label:
                            cand["hits"] += 1
                            cand["last_seen_mono"] = now
                        else:
                            cand = {"label": label, "hits": 1, "last_seen_mono": now}
                            candidate_tracks[tid] = cand

                        if cand["hits"] < min_hits:
                            continue

                        candidate_tracks.pop(tid, None)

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

                    caption = f"ID:{tid} {label} {conf:.2f}"
                    cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), (13, 122, 133), 2)
                    cv2.putText(
                        annotated_frame,
                        caption,
                        (x1, max(24, y1 - 8)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.65,
                        (95, 208, 217),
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

                        try:
                            detection_id = logger.log_detection(
                                label=label,
                                track_id=tid,
                                confidence=float(conf),
                                seen_at=seen_at,
                                snapshot_path=norm_path,
                            )
                            active_tracks[tid]["detection_id"] = detection_id
                            active_tracks[tid]["snapshot_path"] = norm_path
                            print(
                                f"[LOGGED id={detection_id}] {label} "
                                f"(conf={conf:.2f}) -> {norm_path}"
                            )
                        except Exception as log_err:
                            print(f"[VISION ERROR] Failed to log detection: {log_err}")

            for cid in list(candidate_tracks.keys()):
                if cid not in seen_this_frame:
                    candidate_tracks.pop(cid, None)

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

                    with state_lock:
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

            set_latest_annotated_jpeg(annotated_frame)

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
        if logger is not None:
            logger.close()


if __name__ == "__main__":
    enable_vision_capture()
    run_vision_poc(show_window=True)

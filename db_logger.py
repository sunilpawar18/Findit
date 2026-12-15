from datetime import datetime
from db import creatconn


class DetectionLogger:
    def __init__(self, user_id: int = 1, camera_id: int = 1) -> None:
        self.user_id = user_id
        self.camera_id = camera_id
        self.conn = creatconn()
        if self.conn is None:
            raise RuntimeError("Could not connect to database using db.creatconn()")
        self.conn.autocommit = False

    def _get_or_create_object_id(self, cursor, label: str) -> int:
        cursor.execute(
            "SELECT object_id FROM objects WHERE user_id = %s AND object_name = %s",
            (self.user_id, label),
        )
        row = cursor.fetchone()
        if row:
            return int(row[0])

        cursor.execute(
            "INSERT INTO objects (user_id, object_name, category) VALUES (%s, %s, %s)",
            (self.user_id, label, "coco"),
        )
        return int(cursor.lastrowid)

    def log_detection(
        self,
        label: str,
        track_id: int,
        confidence: float,
        seen_at: datetime,
        snapshot_path: str,
    ) -> int:
        cursor = self.conn.cursor()
        try:
            object_id = self._get_or_create_object_id(cursor, label)

            cursor.execute(
                """
                INSERT INTO detections (object_id, camera_id, track_id, confidence, timestamp)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (object_id, self.camera_id, track_id, float(confidence), seen_at),
            )
            detection_id = int(cursor.lastrowid)

            cursor.execute(
                """
                INSERT INTO snapshots (detection_id, image_path)
                VALUES (%s, %s)
                """,
                (detection_id, snapshot_path),
            )

            self.conn.commit()
            return detection_id
        except Exception:
            self.conn.rollback()
            raise
        finally:
            cursor.close()

    def close(self) -> None:
        if self.conn and self.conn.is_connected():
            self.conn.close()

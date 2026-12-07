import math
import os
import sys
import time
from collections import defaultdict, deque
from typing import Dict, List

import cv2
from PySide6.QtCore import QThread, Signal

from app.categories import CATEGORIES, CATEGORY_COLORS, DIRECTION_VECTORS, map_class_to_category
from app.video_canvas import CountingZone


def resolve_model_path(model_name: str) -> str:
    if os.path.isabs(model_name) and os.path.exists(model_name):
        return model_name
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        bundled = os.path.join(sys._MEIPASS, model_name)
        if os.path.exists(bundled):
            return bundled
    return model_name


def format_duration(seconds: float) -> str:
    sec = max(0, int(seconds))
    mm, ss = divmod(sec, 60)
    hh, mm = divmod(mm, 60)
    return f"{hh:02d}:{mm:02d}:{ss:02d}"


class TrafficWorker(QThread):
    frame_ready = Signal(object, int, int)
    counts_updated = Signal(object, object)
    status_changed = Signal(str)
    finished_video = Signal(float, float)  # processed_video_sec, elapsed_real_sec
    error_occurred = Signal(str)

    def __init__(
        self,
        video_path: str,
        zones: List[CountingZone],
        model_name: str = "yolov8n.pt",
        conf_threshold: float = 0.35,
        frame_skip: int = 1,
        use_pickup_heuristic: bool = False,
        start_clock_sec: int = 0,
        parent=None,
    ):
        super().__init__(parent)
        self.video_path = video_path
        self.zones = list(zones)
        self.model_name = model_name
        self.conf_threshold = conf_threshold
        self.frame_skip = max(1, frame_skip)
        self.use_pickup_heuristic = use_pickup_heuristic
        self.start_clock_sec = start_clock_sec

        self._running = True
        self._paused = False

        # Penghitungan terpisah untuk setiap zona: zone.id -> {cat: count}
        self.zone_counts: Dict[int, Dict[str, int]] = {
            z.id: {cat: 0 for cat in CATEGORIES} for z in self.zones
        }
        self.log_events: List[dict] = []
        self.track_history = defaultdict(lambda: deque(maxlen=15))
        self.counted_ids = defaultdict(set)
        self.last_video_sec = 0.0
        self.elapsed_real_sec = 0.0

    def set_paused(self, paused: bool):
        self._paused = paused

    def stop(self):
        self._running = False
        self._paused = False

    def _direction_matches(self, track_id: int, direction: str) -> bool:
        if direction == "all" or direction not in DIRECTION_VECTORS:
            return True
        hist = self.track_history[track_id]
        if len(hist) < 2:
            return False
        x0, y0 = hist[0]
        x1, y1 = hist[-1]
        dx = x1 - x0
        dy = y1 - y0
        mag = math.hypot(dx, dy)
        if mag < 0.0015:
            return False
        tx, ty = DIRECTION_VECTORS[direction]
        cos_sim = (dx * tx + dy * ty) / mag
        return cos_sim >= 0.45

    def run(self):
        t_start = time.monotonic()
        try:
            self.status_changed.emit("Memuat model AI...")
            if getattr(sys, "frozen", False):
                local_dir = os.path.join(
                    os.environ.get("LOCALAPPDATA", os.path.expanduser("~")),
                    "AITrafficCounter",
                    "weights",
                )
                os.makedirs(local_dir, exist_ok=True)
                os.chdir(local_dir)

            import torch  # noqa: F401
            import torchvision  # noqa: F401
            from ultralytics import YOLO

            model_path = resolve_model_path(self.model_name)
            model = YOLO(model_path)

            cap = cv2.VideoCapture(self.video_path)
            if not cap.isOpened():
                self.error_occurred.emit("Gagal membuka file video CCTV.")
                return

            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
            fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
            frame_idx = 0

            self.status_changed.emit("Menganalisis video CCTV...")

            while self._running:
                if self._paused:
                    self.msleep(50)
                    continue

                ret, frame = cap.read()
                if not ret:
                    break

                frame_idx += 1
                self.last_video_sec = frame_idx / fps
                if self.frame_skip > 1 and (frame_idx % self.frame_skip != 0):
                    continue

                h, w = frame.shape[:2]
                results = model.track(
                    frame,
                    persist=True,
                    conf=self.conf_threshold,
                    tracker="bytetrack.yaml",
                    verbose=False,
                )

                if results and results[0].boxes is not None and len(results[0].boxes) > 0:
                    boxes = results[0].boxes
                    xyxy_list = boxes.xyxy.cpu().numpy()
                    cls_list = boxes.cls.cpu().numpy().astype(int)
                    ids_list = (
                        boxes.id.cpu().numpy().astype(int)
                        if boxes.id is not None
                        else [-1] * len(xyxy_list)
                    )
                    names = results[0].names

                    for (x1, y1, x2, y2), cls_id, track_id in zip(xyxy_list, cls_list, ids_list):
                        raw_name = names.get(int(cls_id), "other")
                        bw, bh = float(x2 - x1), float(y2 - y1)
                        category = map_class_to_category(
                            raw_name, bw, bh, use_pickup_heuristic=self.use_pickup_heuristic
                        )
                        if category is None:
                            continue

                        cx = ((x1 + x2) / 2.0) / w
                        cy = ((y1 + y2) / 2.0) / h

                        if track_id != -1:
                            self.track_history[track_id].append((cx, cy))
                            for zone in self.zones:
                                if zone.contains_norm(cx, cy) and track_id not in self.counted_ids[zone.id]:
                                    if self._direction_matches(track_id, zone.direction):
                                        self.counted_ids[zone.id].add(track_id)
                                        self.zone_counts[zone.id][category] += 1
                                        clock_sec = (self.start_clock_sec + int(self.last_video_sec)) % 86400
                                        self.log_events.append({
                                            "video_sec": float(self.last_video_sec),
                                            "Waktu Video": format_duration(self.last_video_sec),
                                            "Jam CCTV": format_duration(clock_sec)[:5],
                                            "Zona": zone.name,
                                            "Arah Zona": zone.direction,
                                            "Kategori": category,
                                            "ID Objek": int(track_id),
                                        })
                                        copied_counts = {
                                            zid: dict(cmap) for zid, cmap in self.zone_counts.items()
                                        }
                                        self.counts_updated.emit(copied_counts, list(self.log_events))

                        rgb_col = CATEGORY_COLORS.get(category, (200, 200, 200))
                        bgr_col = (rgb_col[2], rgb_col[1], rgb_col[0])
                        cv2.rectangle(frame, (int(x1), int(y1)), (int(x2), int(y2)), bgr_col, 2)
                        cv2.circle(frame, (int((x1 + x2) / 2.0), int((y1 + y2) / 2.0)), 4, (0, 255, 0), -1)
                        is_counted = track_id != -1 and any(track_id in self.counted_ids[z.id] for z in self.zones)
                        suffix = " [OK]" if is_counted else ""
                        label = f"{category} #{track_id}{suffix}" if track_id != -1 else category
                        cv2.putText(
                            frame,
                            label,
                            (int(x1), max(18, int(y1) - 6)),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.55,
                            bgr_col,
                            2,
                        )

                rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                self.frame_ready.emit(rgb_frame, frame_idx, total_frames)

            cap.release()
            self.elapsed_real_sec = time.monotonic() - t_start
            self.status_changed.emit("Analisis selesai." if self._running else "Dihentikan (data tersimpan).")
            self.finished_video.emit(self.last_video_sec, self.elapsed_real_sec)
        except Exception as exc:
            self.error_occurred.emit(f"Terjadi kesalahan: {exc}")

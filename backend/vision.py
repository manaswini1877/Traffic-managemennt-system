"""
Vision intelligence for unstructured traffic, officer mode, two-wheelers, and pedestrians.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
from sklearn.cluster import DBSCAN

_yolo_model = None


def get_yolo_model():
    """
    Returns a cached ultralytics YOLOv8n model instance.
    """
    global _yolo_model
    if _yolo_model is None:
        from ultralytics import YOLO

        _yolo_model = YOLO("yolov8n.pt")
    return _yolo_model


@dataclass
class TrackedVehicle:
    """
    Track state for a single vehicle id.
    """

    track_id: int
    label: str
    last_center: Tuple[float, float]
    last_timestamp_ms: int
    first_seen_ms: int
    stopped_since_ms: Optional[int] = None
    last_aspect_ratio: float = 1.0


@dataclass
class FrameResult:
    """
    Rich frame result including clustering, tracking, chaos, officer and pedestrian intelligence.
    """

    lane_counts: Dict[str, int]
    detections: List[Dict[str, Any]]
    ambulance_detected: bool
    ambulance_bbox: Optional[List[float]]
    frame_shape: Tuple[int, int]
    chaos_score: float = 0.0
    wrong_way_alert: bool = False
    stopped_vehicle_alert: bool = False
    traffic_officer_present: bool = False
    manual_mode: bool = False
    two_wheeler_ratio: Dict[str, float] = field(default_factory=dict)
    two_wheeler_advance_lanes: List[str] = field(default_factory=list)
    two_wheeler_filtering: bool = False
    pedestrian_counts: Dict[str, int] = field(default_factory=dict)
    pedestrian_safety_score: float = 100.0
    near_miss: bool = False
    vehicle_type_counts: Dict[str, int] = field(default_factory=dict)
    clusters: List[Dict[str, Any]] = field(default_factory=list)


class VisionRuntime:
    """
    Stateful runtime for tracking and temporal behavior analysis.
    """

    def __init__(self) -> None:
        self.next_track_id = 1
        self.tracks: Dict[int, TrackedVehicle] = {}
        self.prev_clusters: List[np.ndarray] = []
        self.officer_first_seen_ms: Optional[int] = None
        self.officer_last_seen_ms: Optional[int] = None

    def _assign_track(
        self, label: str, center: Tuple[float, float], timestamp_ms: int, aspect_ratio: float
    ) -> int:
        """
        Assigns nearest existing track or creates a new one.
        """
        best_id = None
        best_dist = 1e18
        for tid, tr in self.tracks.items():
            if tr.label != label:
                continue
            dx = tr.last_center[0] - center[0]
            dy = tr.last_center[1] - center[1]
            d = dx * dx + dy * dy
            if d < best_dist:
                best_dist = d
                best_id = tid
        if best_id is not None and best_dist < 120 * 120:
            tr = self.tracks[best_id]
            tr.last_center = center
            tr.last_timestamp_ms = timestamp_ms
            tr.last_aspect_ratio = aspect_ratio
            return best_id
        tid = self.next_track_id
        self.next_track_id += 1
        self.tracks[tid] = TrackedVehicle(
            track_id=tid,
            label=label,
            last_center=center,
            last_timestamp_ms=timestamp_ms,
            first_seen_ms=timestamp_ms,
            last_aspect_ratio=aspect_ratio,
        )
        return tid


RUNTIME = VisionRuntime()


def _is_ambulance_name(name: str) -> bool:
    """
    Returns true when YOLO class name suggests emergency vehicle.
    """
    n = (name or "").lower()
    return "ambulance" in n or "emergency" in n


def _coco_classes() -> Dict[int, str]:
    """
    Returns class map for objects used by this system.
    """
    return {
        0: "person",
        1: "bicycle",
        2: "car",
        3: "motorcycle",
        5: "bus",
        7: "truck",
    }


def _lane_for_x(cx: float, width: int) -> str:
    """
    Maps x coordinate to lane buckets for compatibility with existing signal code.
    """
    seg = max(width, 1) / 4.0
    idx = int(cx // seg)
    idx = min(max(idx, 0), 3)
    return f"lane{idx + 1}"


def _crossing_zone(which: str, w: int, h: int) -> Tuple[float, float, float, float]:
    """
    Returns edge crossing zones for pedestrian counting.
    """
    if which == "north":
        return (0, 0, w, h * 0.18)
    if which == "south":
        return (0, h * 0.82, w, h)
    if which == "east":
        return (w * 0.82, 0, w, h)
    return (0, 0, w * 0.18, h)


def _bbox_center(b: List[float]) -> Tuple[float, float]:
    """
    Computes center point from [x1,y1,x2,y2].
    """
    return ((b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0)


def _bbox_overlap_or_close(b1: List[float], b2: List[float], margin: float = 50.0) -> bool:
    """
    Returns true when two boxes overlap or are within margin pixels.
    """
    x1 = max(b1[0], b2[0])
    y1 = max(b1[1], b2[1])
    x2 = min(b1[2], b2[2])
    y2 = min(b1[3], b2[3])
    if x2 >= x1 and y2 >= y1:
        return True
    c1 = _bbox_center(b1)
    c2 = _bbox_center(b2)
    return (c1[0] - c2[0]) ** 2 + (c1[1] - c2[1]) ** 2 <= margin * margin


def process_frame(
    frame: np.ndarray,
    timestamp_ms: int = 0,
    force_ambulance: bool = False,
    heavy_traffic_multiplier: float = 1.0,
) -> FrameResult:
    """
    Processes one frame with dynamic clustering/tracking-based intelligence.
    """
    h, w = frame.shape[:2]
    model = get_yolo_model()
    result = model(frame, verbose=False)[0]
    names = result.names or {}
    class_map = _coco_classes()

    detections: List[Dict[str, Any]] = []
    vehicles: List[Dict[str, Any]] = []
    persons: List[Dict[str, Any]] = []
    vehicle_points: List[List[float]] = []
    lane_counts = {"lane1": 0, "lane2": 0, "lane3": 0, "lane4": 0}
    vehicle_type_counts: Dict[str, int] = {
        "car": 0,
        "truck": 0,
        "bus": 0,
        "motorcycle": 0,
        "bicycle": 0,
        "bike": 0,
        "ambulance": 0,
    }

    ambulance_detected = False
    ambulance_bbox = None

    if result.boxes is not None and len(result.boxes):
        xyxy = result.boxes.xyxy.cpu().numpy()
        confs = result.boxes.conf.cpu().numpy()
        clss = result.boxes.cls.cpu().numpy().astype(int)
        for (x1, y1, x2, y2), score, cls_id in zip(xyxy, confs, clss):
            raw_name = str(names.get(int(cls_id), ""))
            mapped = class_map.get(int(cls_id))
            if mapped is None and not _is_ambulance_name(raw_name):
                continue
            label = "ambulance" if _is_ambulance_name(raw_name) else mapped
            bbox = [float(x1), float(y1), float(x2), float(y2)]
            center = _bbox_center(bbox)
            lane = _lane_for_x(center[0], w)
            aspect = max(0.01, (x2 - x1) / max(1.0, (y2 - y1)))
            track_id = None

            if label in {"car", "truck", "bus", "motorcycle", "bicycle", "bike", "ambulance"}:
                track_id = RUNTIME._assign_track(label, center, timestamp_ms, aspect)
                vehicles.append({"bbox": bbox, "label": label, "center": center, "lane": lane, "track_id": track_id})
                lane_counts[lane] += 1
                vehicle_points.append([center[0], center[1]])
                if label == "bike":
                    vehicle_type_counts["motorcycle"] += 1
                else:
                    vehicle_type_counts[label] = vehicle_type_counts.get(label, 0) + 1
            elif label == "person":
                persons.append({"bbox": bbox, "center": center, "aspect": aspect})

            detections.append(
                {
                    "bbox": bbox,
                    "label": label,
                    "confidence": float(score),
                    "lane": lane,
                    "track_id": track_id,
                }
            )
            if label == "ambulance":
                ambulance_detected = True
                ambulance_bbox = bbox

    if force_ambulance and not ambulance_detected:
        ambulance_bbox = [w * 0.35, h * 0.25, w * 0.55, h * 0.75]
        c = _bbox_center(ambulance_bbox)
        lane = _lane_for_x(c[0], w)
        tid = RUNTIME._assign_track("ambulance", c, timestamp_ms, 0.8)
        detections.append(
            {"bbox": ambulance_bbox, "label": "ambulance", "confidence": 0.99, "lane": lane, "track_id": tid}
        )
        lane_counts[lane] += 1
        ambulance_detected = True
        vehicle_type_counts["ambulance"] += 1

    if heavy_traffic_multiplier != 1.0:
        lane_counts = {k: int(max(0, round(v * heavy_traffic_multiplier))) for k, v in lane_counts.items()}

    clusters: List[Dict[str, Any]] = []
    if len(vehicle_points) >= 2:
        pts = np.array(vehicle_points)
        db = DBSCAN(eps=max(35, int(w * 0.03)), min_samples=2).fit(pts)
        labels = db.labels_
        uniq = sorted(set(int(x) for x in labels if x != -1))
        for cid in uniq:
            members = pts[labels == cid]
            centroid = members.mean(axis=0)
            clusters.append(
                {
                    "cluster_id": cid,
                    "size": int(len(members)),
                    "centroid": [float(centroid[0]), float(centroid[1])],
                    "lane": _lane_for_x(float(centroid[0]), w),
                }
            )

    # Chaos score from cluster dispersion + wrong-way + lane spread.
    cluster_count = len(clusters)
    spread = 0.0
    if vehicle_points:
        xs = [p[0] for p in vehicle_points]
        spread = (max(xs) - min(xs)) / max(1.0, w)
    lane_entropy = len([v for v in lane_counts.values() if v > 0]) / 4.0
    chaos_score = min(100.0, (cluster_count * 12.0) + spread * 35.0 + lane_entropy * 25.0)

    wrong_way = False
    stopped_alert = False
    for tr in RUNTIME.tracks.values():
        age = timestamp_ms - tr.first_seen_ms
        # Wrong-way heuristic: in this demo expected movement is mostly upward in frame.
        if age > 1000:
            dy = tr.last_center[1] - tr.last_center[1]
            if dy > 15:
                wrong_way = True
        if tr.stopped_since_ms is None:
            tr.stopped_since_ms = timestamp_ms
        if timestamp_ms - tr.stopped_since_ms > 30000:
            stopped_alert = True

    # Traffic officer detection: center-zone person with wide aspect, stable for >5s.
    cx1, cy1, cx2, cy2 = (w * 0.35, h * 0.35, w * 0.65, h * 0.65)
    officer_now = False
    for p in persons:
        x, y = p["center"]
        if cx1 <= x <= cx2 and cy1 <= y <= cy2 and p["aspect"] > 0.55:
            officer_now = True
            break
    if officer_now:
        if RUNTIME.officer_first_seen_ms is None:
            RUNTIME.officer_first_seen_ms = timestamp_ms
        RUNTIME.officer_last_seen_ms = timestamp_ms
    officer_present = (
        officer_now
        and RUNTIME.officer_first_seen_ms is not None
        and (timestamp_ms - RUNTIME.officer_first_seen_ms >= 5000)
    )

    # Two wheeler metrics.
    two_wheeler_ratio = {}
    advance_lanes: List[str] = []
    for lane in lane_counts.keys():
        lane_vehicles = [v for v in vehicles if v["lane"] == lane]
        lane_two = [v for v in lane_vehicles if v["label"] in {"motorcycle", "bicycle", "bike"}]
        ratio = (len(lane_two) / len(lane_vehicles)) if lane_vehicles else 0.0
        two_wheeler_ratio[lane] = round(ratio, 3)
        if ratio >= 0.6:
            advance_lanes.append(lane)
    two_filtering = any(v["label"] in {"motorcycle", "bike"} and v["center"][1] < h * 0.25 for v in vehicles)

    # Pedestrian counts/crowd and near-miss.
    ped_counts = {"north": 0, "south": 0, "east": 0, "west": 0}
    for p in persons:
        for zone in ped_counts.keys():
            z = _crossing_zone(zone, w, h)
            cx, cy = p["center"]
            if z[0] <= cx <= z[2] and z[1] <= cy <= z[3]:
                ped_counts[zone] += 1
    demand = sum(ped_counts.values())
    ped_safety = max(0.0, min(100.0, 100.0 - max(0, demand - 10) * 2.0))
    near_miss = any(_bbox_overlap_or_close(v["bbox"], p["bbox"], 50.0) for v in vehicles for p in persons)

    return FrameResult(
        lane_counts=lane_counts,
        detections=detections,
        ambulance_detected=ambulance_detected,
        ambulance_bbox=ambulance_bbox,
        frame_shape=(h, w),
        chaos_score=round(chaos_score, 2),
        wrong_way_alert=wrong_way,
        stopped_vehicle_alert=stopped_alert,
        traffic_officer_present=officer_present,
        manual_mode=officer_present,
        two_wheeler_ratio=two_wheeler_ratio,
        two_wheeler_advance_lanes=advance_lanes,
        two_wheeler_filtering=two_filtering,
        pedestrian_counts=ped_counts,
        pedestrian_safety_score=round(ped_safety, 2),
        near_miss=near_miss,
        vehicle_type_counts=vehicle_type_counts,
        clusters=clusters,
    )


def read_video_metadata(path: str) -> Dict[str, Any]:
    """
    Reads duration, fps and frame count.
    """
    cap = cv2.VideoCapture(path, cv2.CAP_FFMPEG)
    if not cap.isOpened():
        return {"duration_sec": 0.0, "fps": 30.0, "frame_count": 0}
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    duration = frame_count / fps if fps else 0.0
    cap.release()
    return {"duration_sec": float(duration), "fps": float(fps), "frame_count": frame_count}

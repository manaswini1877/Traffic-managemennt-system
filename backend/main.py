"""
FastAPI runtime for AI traffic optimization with security and unique feature modules.
"""

import asyncio
import json
import os
import random
import shutil
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

import cv2
from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address
from sqlalchemy.orm import Session

from database import Base, SessionLocal, engine, get_db
from emissions import EmissionsTracker
from emergency import CORRIDOR_CLEAR_SECONDS, EmergencyService
from event_planner import EventPlanner
from forecast import run_prophet_forecast
from models import (
    AuditLog,
    EmergencyEvent,
    Event,
    Junction,
    OfficerEvent,
    SafetyIncident,
    SignalCycle,
    VehicleCount,
)
from security import (
    authenticate_user,
    audit_log,
    create_access_token,
    get_current_user,
    get_current_user_from_ws_token,
    limiter,
)
from signals import SignalController, estimate_average_wait_time, fixed_timing_green
from vision import process_frame, read_video_metadata

UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", str(Path(__file__).resolve().parent / "uploads")))
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


@dataclass
class DashboardState:
    """
    Shared runtime state broadcast to connected dashboards.
    """

    lane_counts: Dict[str, int] = field(default_factory=lambda: {f"lane{i}": 0 for i in range(1, 5)})
    detections: List[Dict[str, Any]] = field(default_factory=list)
    frame_number: int = 0
    timestamp_ms: int = 0
    video_width: int = 1280
    video_height: int = 720
    video_fps: float = 30.0
    processing: bool = False
    scenario: str = "normal"
    mode: str = "simulated"
    current_video_name: Optional[str] = None
    last_db_second: int = -1
    session_summary: Optional[Dict[str, Any]] = None
    total_detection_events: int = 0
    emergencies_handled: int = 0
    highlight_section: str = ""
    chaos_score: float = 0.0
    wrong_way_alert: bool = False
    stopped_vehicle_alert: bool = False
    manual_control_mode: bool = False
    officer_detected: bool = False
    officer_leave_confirm_ms: int = 0
    near_miss_count: int = 0
    two_wheeler_ratio: Dict[str, float] = field(default_factory=dict)
    two_wheeler_advance_events: int = 0
    pedestrian_counts: Dict[str, int] = field(default_factory=dict)
    pedestrian_safety_score: float = 100.0
    clusters: List[Dict[str, Any]] = field(default_factory=list)
    vehicle_type_counts: Dict[str, int] = field(default_factory=dict)


STATE = DashboardState()
emergency_service = EmergencyService(get_db_session=SessionLocal)
event_planner = EventPlanner()
emissions_tracker = EmissionsTracker()


def _get_lane_counts() -> Dict[str, int]:
    """
    Returns latest lane counts.
    """
    return dict(STATE.lane_counts)


def _get_emergency() -> tuple[bool, Optional[str]]:
    """
    Returns emergency state tuple.
    """
    return emergency_service.active, emergency_service.ambulance_lane


def _get_signal_context() -> Dict[str, object]:
    """
    Returns additional context for advanced signal timing.
    """
    planned = None
    if event_planner.state.active and event_planner.state.target_lane:
        current = fixed_timing_green()
        planned = event_planner.apply_to_signal_timings(current)
    return {
        "manual_mode": STATE.manual_control_mode,
        "chaos_score": STATE.chaos_score,
        "two_wheeler_ratio": STATE.two_wheeler_ratio,
        "pedestrian_counts": STATE.pedestrian_counts,
        "event_plan": planned,
    }


signal_controller = SignalController(_get_lane_counts, _get_emergency, _get_signal_context)
emergency_service.attach_signals(signal_controller)


def _persist_vehicle_counts(db: Session, junction_id: int, frame_number: int, lane_counts: Dict[str, int], vehicle_types: Optional[Dict[str, Any]] = None) -> None:
    """
    Persists per-lane counts.
    """
    ts = datetime.utcnow()
    vt = json.dumps(vehicle_types or {})
    for lane, cnt in lane_counts.items():
        db.add(VehicleCount(junction_id=junction_id, lane=lane, count=int(cnt), vehicle_types=vt, frame_number=frame_number, timestamp=ts))
    db.commit()


def _persist_signal_cycle(db: Session, junction_id: int, phase: str, green: float, veh: int) -> None:
    """
    Persists signal phase sample.
    """
    db.add(SignalCycle(junction_id=junction_id, phase=phase, green_duration=green, vehicle_count=veh))
    db.commit()


class ConnectionManager:
    """
    WebSocket connection manager.
    """

    def __init__(self) -> None:
        self.active: Set[WebSocket] = set()

    async def connect(self, websocket: WebSocket) -> None:
        """
        Accepts and stores socket.
        """
        await websocket.accept()
        self.active.add(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        """
        Removes socket from active set.
        """
        self.active.discard(websocket)

    async def broadcast(self, payload: Dict[str, Any]) -> None:
        """
        Sends payload to all active sockets.
        """
        dead = []
        for ws in self.active:
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)


manager = ConnectionManager()


def _build_payload() -> Dict[str, Any]:
    """
    Builds frontend live payload.
    """
    sc = signal_controller.state
    ai_wait = estimate_average_wait_time(STATE.lane_counts, sc.green_durations)
    fixed_wait = estimate_average_wait_time(STATE.lane_counts, fixed_timing_green())
    emissions = emissions_tracker.snapshot()
    return {
        "frame_number": STATE.frame_number,
        "timestamp_ms": STATE.timestamp_ms,
        "lane_counts": STATE.lane_counts,
        "signal_timings": sc.green_durations,
        "current_green_lane": sc.current_green_lane,
        "signal_seconds_remaining": round(sc.seconds_remaining, 1),
        "emergency_active": emergency_service.active,
        "ambulance_detected": any(d.get("label") == "ambulance" for d in STATE.detections),
        "ambulance_bbox": next((d["bbox"] for d in STATE.detections if d.get("label") == "ambulance"), None),
        "detections": STATE.detections,
        "video_width": STATE.video_width,
        "video_height": STATE.video_height,
        "video_fps": STATE.video_fps,
        "mode": STATE.mode,
        "processing": STATE.processing,
        "scenario": STATE.scenario,
        "highlight_section": STATE.highlight_section,
        "comparison": {
            "ai_avg_wait_sec": ai_wait,
            "fixed_avg_wait_sec": fixed_wait,
            "time_saved_sec": round(max(0.0, fixed_wait - ai_wait), 2),
            "ambulance_delay_fixed_sec": 45.0,
            "ambulance_clearance_ai_sec": CORRIDOR_CLEAR_SECONDS,
        },
        "chaos_score": STATE.chaos_score,
        "wrong_way_alert": STATE.wrong_way_alert,
        "stopped_vehicle_alert": STATE.stopped_vehicle_alert,
        "manual_control_mode": STATE.manual_control_mode,
        "officer_detected": STATE.officer_detected,
        "two_wheeler_ratio": STATE.two_wheeler_ratio,
        "two_wheeler_advance_countdown": sc.two_wheeler_advance_countdown,
        "two_wheeler_advance_lanes": sc.two_wheeler_advance_lanes,
        "pedestrian_counts": STATE.pedestrian_counts,
        "pedestrian_safety_score": STATE.pedestrian_safety_score,
        "near_miss_count": STATE.near_miss_count,
        "event_planner": event_planner.snapshot(),
        "emissions": emissions,
        "session_summary": STATE.session_summary,
    }


async def _broadcast_loop() -> None:
    """
    Emits simulated data when idle.
    """
    while True:
        if not STATE.processing:
            STATE.mode = "simulated"
            STATE.lane_counts = {f"lane{i}": random.randint(1, 14) for i in range(1, 5)}
            STATE.frame_number += 1
            STATE.timestamp_ms += 1000
            STATE.chaos_score = random.uniform(15, 65)
            STATE.two_wheeler_ratio = {f"lane{i}": random.uniform(0.2, 0.8) for i in range(1, 5)}
            STATE.pedestrian_counts = {"north": random.randint(0, 6), "south": random.randint(0, 6), "east": random.randint(0, 6), "west": random.randint(0, 6)}
            event_planner.tick(datetime.utcnow())
            await manager.broadcast(_build_payload())
        await asyncio.sleep(1.0)


async def _process_video_task(path: Path, junction_id: int = 1) -> None:
    """
    Processes uploaded video in background and streams frame-synchronized metrics.
    """
    STATE.processing = True
    STATE.mode = "live"
    STATE.session_summary = None
    STATE.total_detection_events = 0
    STATE.emergencies_handled = 0
    STATE.near_miss_count = 0
    meta = await asyncio.to_thread(read_video_metadata, str(path))
    fps = max(1.0, float(meta.get("fps") or 30.0))
    STATE.video_fps = fps
    cap = await asyncio.to_thread(cv2.VideoCapture, str(path), cv2.CAP_FFMPEG)
    if not cap.isOpened():
        STATE.processing = False
        return

    db = SessionLocal()
    frame_num = 0
    ai_waits: List[float] = []
    fixed_waits: List[float] = []
    officer_event_id: Optional[int] = None
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            t_sec = frame_num / fps
            force_amb = STATE.scenario == "ambulance" and t_sec >= 10.0
            heavy = 2.5 if STATE.scenario == "heavy" else 1.0
            if STATE.scenario == "surge" and frame_num % 2 == 0:
                heavy = 3.0
            res = process_frame(frame, timestamp_ms=int(t_sec * 1000), force_ambulance=force_amb, heavy_traffic_multiplier=heavy)

            STATE.lane_counts = res.lane_counts
            STATE.detections = res.detections
            STATE.frame_number = frame_num
            STATE.timestamp_ms = int(t_sec * 1000)
            STATE.video_height, STATE.video_width = res.frame_shape
            STATE.total_detection_events += len(res.detections)
            STATE.chaos_score = res.chaos_score
            STATE.wrong_way_alert = res.wrong_way_alert
            STATE.stopped_vehicle_alert = res.stopped_vehicle_alert
            STATE.officer_detected = res.traffic_officer_present
            STATE.two_wheeler_ratio = res.two_wheeler_ratio
            STATE.pedestrian_counts = res.pedestrian_counts
            STATE.pedestrian_safety_score = res.pedestrian_safety_score
            STATE.clusters = res.clusters
            STATE.vehicle_type_counts = res.vehicle_type_counts

            if res.near_miss:
                STATE.near_miss_count += 1
                db.add(SafetyIncident(incident_type="near_miss", junction_id=1, vehicle_id=None, pedestrian_count_nearby=sum(res.pedestrian_counts.values())))
                db.commit()

            if res.traffic_officer_present:
                if not STATE.manual_control_mode:
                    STATE.manual_control_mode = True
                    ev = OfficerEvent(junction_id=1, detected_at=datetime.utcnow(), duration_minutes=0.0)
                    db.add(ev)
                    db.commit()
                    db.refresh(ev)
                    officer_event_id = ev.id
                    audit_log(db, "officer_manual_control_start", "system", "Traffic officer detected in center zone")
            else:
                if STATE.manual_control_mode:
                    STATE.officer_leave_confirm_ms += int(1000 / fps)
                    if STATE.officer_leave_confirm_ms >= 10000:
                        STATE.manual_control_mode = False
                        STATE.officer_leave_confirm_ms = 0
                        if officer_event_id:
                            row = db.get(OfficerEvent, officer_event_id)
                            if row:
                                row.handed_back_at = datetime.utcnow()
                                row.duration_minutes = round((row.handed_back_at - row.detected_at).total_seconds() / 60.0, 2)
                                db.add(row)
                                db.commit()
                        audit_log(db, "officer_manual_control_end", "system", "AI control resumed")

            if res.ambulance_detected and not emergency_service.active:
                amb_lane = next((d.get("lane") for d in res.detections if d.get("label") == "ambulance"), "lane1")
                emergency_service.trigger(str(amb_lane), junction_id=1)
                STATE.emergencies_handled += 1
                audit_log(db, "emergency_trigger", "system", f"Ambulance detected at {amb_lane}")

            emergency_service.tick_countdown(1.0 / fps)
            event_planner.tick(datetime.utcnow())

            sc = signal_controller.state
            ai_wait = estimate_average_wait_time(STATE.lane_counts, sc.green_durations)
            fixed_wait = estimate_average_wait_time(STATE.lane_counts, fixed_timing_green())
            ai_waits.append(ai_wait)
            fixed_waits.append(fixed_wait)
            emissions_tracker.tick(STATE.vehicle_type_counts, ai_wait, fixed_wait)
            if sc.two_wheeler_advance_lanes:
                STATE.two_wheeler_advance_events += 1

            sec_mark = int(t_sec)
            if sec_mark != STATE.last_db_second:
                STATE.last_db_second = sec_mark
                _persist_vehicle_counts(db, junction_id, frame_num, STATE.lane_counts, STATE.vehicle_type_counts)

            await manager.broadcast(_build_payload())
            frame_num += 1
            await asyncio.sleep(1.0 / fps)
    finally:
        cap.release()
        db.close()
        STATE.processing = False
        STATE.mode = "simulated"
        avg_ai = sum(ai_waits) / max(1, len(ai_waits))
        avg_fx = sum(fixed_waits) / max(1, len(fixed_waits))
        STATE.session_summary = {
            "total_frames": frame_num,
            "total_detections": STATE.total_detection_events,
            "emergencies_handled": STATE.emergencies_handled,
            "avg_wait_ai_sec": round(avg_ai, 2),
            "avg_wait_fixed_sec": round(avg_fx, 2),
            "avg_wait_improvement_sec": round(max(0.0, avg_fx - avg_ai), 2),
            "response_time_saved_sec": round(emergency_service.response_time_saved_total, 2),
            "near_miss_count": STATE.near_miss_count,
            "co2_saved_kg": emissions_tracker.snapshot()["co2_saved_kg"],
        }
        await manager.broadcast(_build_payload())


def _on_signal_tick(state) -> None:
    """
    Persists signal timeline and audit info each tick.
    """
    db = SessionLocal()
    try:
        veh = sum(int(STATE.lane_counts.get(l, 0)) for l in ("lane1", "lane2", "lane3", "lane4"))
        _persist_signal_cycle(db, 1, state.current_green_lane, float(state.green_durations.get(state.current_green_lane, 15)), veh)
        audit_log(db, "signal_tick", "system", f"lane={state.current_green_lane},manual={state.manual_mode}")
    except Exception:
        db.rollback()
    finally:
        db.close()


signal_controller.on_tick(_on_signal_tick)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """
    Initializes schema and background loops.
    """
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.query(Junction).first() is None:
            db.add(Junction(name="Central Junction", location_lat=40.7128, location_lng=-74.0060, num_lanes=4))
            db.commit()
    finally:
        db.close()
    signal_controller.start()
    task = asyncio.create_task(_broadcast_loop())
    yield
    task.cancel()
    signal_controller.shutdown()


app = FastAPI(title="Traffic Junction AI", lifespan=lifespan)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, lambda request, exc: JSONResponse({"detail": "Rate limit exceeded"}, status_code=429))
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "*").split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class LoginBody(BaseModel):
    """
    Login request payload.
    """

    username: str
    password: str


class ScenarioBody(BaseModel):
    """
    Scenario switch payload.
    """

    scenario: str = "normal"


class EventBody(BaseModel):
    """
    Event creation payload.
    """

    name: str
    event_date: str
    event_time: str
    expected_crowd: int
    direction: str


@app.get("/health")
def health() -> dict:
    """
    Public health endpoint.
    """
    return {"ok": True}


@app.post("/api/auth/login")
def auth_login(payload: LoginBody, db: Session = Depends(get_db)) -> dict:
    """
    Authenticates user and returns 8-hour JWT.
    """
    ok = authenticate_user(payload.username, payload.password)
    audit_log(db, "login_attempt", payload.username, "success" if ok else "failure")
    if not ok:
        raise HTTPException(status_code=401, detail="Invalid username or password")
    return {"access_token": create_access_token(payload.username), "token_type": "bearer", "expires_hours": 8}


@app.post("/api/video/upload")
async def upload_video(file: UploadFile = File(...), user: str = Depends(get_current_user), db: Session = Depends(get_db)):
    """
    Uploads a video and starts async processing.
    """
    suffix = Path(file.filename or "clip.mp4").suffix.lower()
    if suffix not in {".mp4", ".avi", ".mov"}:
        raise HTTPException(400, "Only .mp4, .avi, .mov are allowed")
    dest = UPLOAD_DIR / f"{datetime.utcnow().strftime('%Y%m%d%H%M%S')}_{Path(file.filename).name}"
    def save_and_meta():
        with dest.open("wb") as out:
            shutil.copyfileobj(file.file, out)
        return read_video_metadata(str(dest))
    meta = await asyncio.to_thread(save_and_meta)
    STATE.current_video_name = dest.name
    STATE.last_db_second = -1
    audit_log(db, "video_upload", user, f"file={dest.name}")
    asyncio.create_task(_process_video_task(dest, junction_id=1))
    return {"filename": dest.name, "duration_sec": meta["duration_sec"], "fps": meta["fps"], "frame_count": meta["frame_count"]}


@app.get("/api/video/file/{filename}")
async def get_video_file(filename: str, request: Request, token: Optional[str] = None):
    """
    Serves uploaded video file.
    """
    user = None
    auth = request.headers.get("Authorization", "")
    if auth.lower().startswith("bearer "):
        try:
            user = get_current_user_from_ws_token(auth.split(" ", 1)[1].strip())
        except HTTPException:
            user = None
    if not user and token:
        user = get_current_user_from_ws_token(token)
    if not user:
        raise HTTPException(401, "Unauthorized")
    path = UPLOAD_DIR / Path(filename).name
    if not path.exists():
        raise HTTPException(404, "Video not found")
    return FileResponse(path)


@app.websocket("/ws/junction")
async def ws_junction(websocket: WebSocket):
    """
    Authenticated live socket endpoint.
    """
    token = websocket.query_params.get("token", "")
    try:
        get_current_user_from_ws_token(token)
    except HTTPException:
        await websocket.close(code=4401)
        return
    await manager.connect(websocket)
    try:
        await websocket.send_json(_build_payload())
        while True:
            await asyncio.sleep(30)
            await websocket.send_json({"ping": True})
    except WebSocketDisconnect:
        manager.disconnect(websocket)


@app.get("/api/forecast")
def api_forecast(user: str = Depends(get_current_user), db: Session = Depends(get_db)):
    """
    Returns 60-minute forecast.
    """
    return run_prophet_forecast(db, junction_id=1, horizon_minutes=60, peak_hour_boost=STATE.scenario == "peak")


@app.get("/api/stats")
def api_stats(user: str = Depends(get_current_user), db: Session = Depends(get_db)):
    """
    Returns operational statistics.
    """
    total_rows = db.query(VehicleCount).count()
    total_vehicles = sum(int(r[0]) for r in db.query(VehicleCount.count).all())
    emergencies = db.query(EmergencyEvent).count()
    officer_events = db.query(OfficerEvent).order_by(OfficerEvent.detected_at.desc()).limit(50).all()
    two_total = sum(STATE.vehicle_type_counts.get(k, 0) for k in ("motorcycle", "bicycle", "bike"))
    overall = max(1, sum(STATE.vehicle_type_counts.values()))
    return {
        "total_vehicle_count_rows": total_rows,
        "total_vehicles_observed": total_vehicles,
        "emergencies_handled": emergencies,
        "total_response_time_saved_sec": round(emergency_service.response_time_saved_total, 2),
        "two_wheeler_percentage": round(100.0 * two_total / overall, 2),
        "two_wheeler_advance_events": STATE.two_wheeler_advance_events,
        "near_miss_count": STATE.near_miss_count,
        "officer_events": [{"detected_at": o.detected_at.isoformat(), "handed_back_at": o.handed_back_at.isoformat() if o.handed_back_at else None, "duration_minutes": o.duration_minutes} for o in officer_events],
        "emissions": emissions_tracker.snapshot(),
    }


@app.get("/api/audit")
def api_audit(user: str = Depends(get_current_user), db: Session = Depends(get_db)):
    """
    Returns latest audit entries.
    """
    rows = db.query(AuditLog).order_by(AuditLog.timestamp.desc()).limit(50).all()
    return [{"action": r.action, "user": r.user, "details": r.details, "timestamp": r.timestamp.isoformat()} for r in rows]


@app.post("/api/scenario")
async def set_scenario(payload: ScenarioBody, user: str = Depends(get_current_user), db: Session = Depends(get_db)):
    """
    Sets active demo scenario.
    """
    name = payload.scenario.lower()
    allowed = {"normal", "heavy", "ambulance", "peak", "surge"}
    if name not in allowed:
        raise HTTPException(400, "Invalid scenario")
    STATE.scenario = name
    STATE.highlight_section = {"normal": "signals", "heavy": "comparison", "ambulance": "emergency", "peak": "forecast", "surge": "event"}[name]
    audit_log(db, "scenario_changed", user, name)
    await manager.broadcast(_build_payload())
    return {"ok": True, "scenario": STATE.scenario, "highlight": STATE.highlight_section}


@app.post("/api/events")
def create_event(payload: EventBody, user: str = Depends(get_current_user), db: Session = Depends(get_db)):
    """
    Creates an event and schedules surge pre-plan.
    """
    row = Event(
        name=payload.name,
        event_date=payload.event_date,
        event_time=payload.event_time,
        expected_crowd=payload.expected_crowd,
        direction=payload.direction.lower(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    event_end = datetime.fromisoformat(f"{payload.event_date}T{payload.event_time}")
    event_planner.schedule_event_plan(row.id, event_end, payload.direction)
    audit_log(db, "event_created", user, f"id={row.id},name={row.name}")
    return {"id": row.id}


@app.get("/api/events")
def list_events(user: str = Depends(get_current_user), db: Session = Depends(get_db)):
    """
    Lists configured events.
    """
    rows = db.query(Event).order_by(Event.created_at.desc()).all()
    return [{"id": e.id, "name": e.name, "event_date": e.event_date, "event_time": e.event_time, "expected_crowd": e.expected_crowd, "direction": e.direction} for e in rows]


@app.post("/api/demo/trigger")
@limiter.limit("10/minute")
def trigger_demo(request: Request, kind: str, user: str = Depends(get_current_user), db: Session = Depends(get_db)):
    """
    Triggers demo-only feature flags.
    """
    if kind == "emergency":
        emergency_service.trigger("lane2", junction_id=1)
    elif kind == "officer":
        STATE.manual_control_mode = True
        STATE.officer_detected = True
    elif kind == "surge":
        STATE.scenario = "surge"
    elif kind == "near_miss":
        STATE.near_miss_count += 1
        db.add(SafetyIncident(incident_type="near_miss_demo", junction_id=1, vehicle_id="demo", pedestrian_count_nearby=2))
        db.commit()
    audit_log(db, "demo_trigger", user, kind)
    return {"ok": True, "kind": kind}

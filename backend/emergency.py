"""
Emergency corridor orchestration: ambulance lane priority, logging, compensation, timing deltas.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Callable, Optional

from sqlalchemy.orm import Session

from models import EmergencyEvent

if TYPE_CHECKING:
    from signals import SignalController

CORRIDOR_CLEAR_SECONDS = 30
FIXED_SYSTEM_AMBULANCE_DELAY = 45.0  # seconds — assumed delay under fixed 30s rotation


class EmergencyService:
    """
    Tracks active emergencies, persists EmergencyEvent rows, applies compensation after clearance.
    """

    def __init__(
        self,
        get_db_session: Callable[[], Session],
        signal_controller: Optional["SignalController"] = None,
    ) -> None:
        self._get_db = get_db_session
        self.signal_controller = signal_controller
        self.active: bool = False
        self.ambulance_lane: Optional[str] = None
        self.clear_countdown: float = 0.0
        self.response_time_saved_total: float = 0.0
        self._event_id: Optional[int] = None

    def attach_signals(self, controller: "SignalController") -> None:
        """
        Injects signal controller for post-emergency compensation updates.
        """
        self.signal_controller = controller

    def trigger(self, ambulance_lane: str, junction_id: int = 1) -> None:
        """
        Starts emergency mode: logs DB row and arms corridor countdown (video-time synced).
        """
        if self.active:
            return

        self.active = True
        self.ambulance_lane = ambulance_lane
        self.clear_countdown = float(CORRIDOR_CLEAR_SECONDS)

        db = self._get_db()
        try:
            ev = EmergencyEvent(
                triggered_at=datetime.utcnow(),
                cleared_at=None,
                ambulance_lane=ambulance_lane,
                junctions_affected=f'[{{"junction_id": {junction_id}}}]',
                response_time_saved=0.0,
                fixed_system_delay=FIXED_SYSTEM_AMBULANCE_DELAY,
            )
            db.add(ev)
            db.commit()
            db.refresh(ev)
            self._event_id = ev.id
        finally:
            db.close()

    def tick_countdown(self, delta_seconds: float) -> None:
        """
        Decrements corridor countdown using elapsed video/simulation time; finalizes at zero.
        """
        if not self.active or self.clear_countdown <= 0:
            return
        self.clear_countdown = max(0.0, self.clear_countdown - max(0.0, delta_seconds))
        if self.clear_countdown <= 0:
            self._finalize()

    def _finalize(self) -> None:
        """
        Clears emergency flags, updates DB, applies compensation to non-priority lanes.
        """
        saved = max(0.0, FIXED_SYSTEM_AMBULANCE_DELAY - CORRIDOR_CLEAR_SECONDS)
        self.response_time_saved_total += saved
        amb_lane = self.ambulance_lane

        db = self._get_db()
        try:
            if self._event_id:
                row = db.get(EmergencyEvent, self._event_id)
                if row:
                    row.cleared_at = datetime.utcnow()
                    row.response_time_saved = saved
                    db.add(row)
                    db.commit()
        finally:
            db.close()

        if self.signal_controller and amb_lane:
            for ln in ["lane1", "lane2", "lane3", "lane4"]:
                if ln != amb_lane:
                    self.signal_controller.state.apply_compensation(ln, 8.0)

        self.active = False
        self.ambulance_lane = None
        self.clear_countdown = 0.0
        self._event_id = None

    def snapshot(self) -> dict:
        """
        Serializable emergency state for WebSocket payloads.
        """
        return {
            "emergency_active": self.active,
            "ambulance_lane": self.ambulance_lane,
            "corridor_clear_countdown": round(self.clear_countdown, 1),
            "response_time_saved_total": round(self.response_time_saved_total, 2),
            "fixed_system_delay": FIXED_SYSTEM_AMBULANCE_DELAY,
        }

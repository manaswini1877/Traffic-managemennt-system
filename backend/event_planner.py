"""
Special-event surge prediction and pre-planned directional signal strategy.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, Optional


DIR_TO_LANE = {"north": "lane1", "east": "lane2", "south": "lane3", "west": "lane4"}


@dataclass
class EventPlanState:
    """
    In-memory event surge planning state.
    """

    active_event_id: Optional[int] = None
    surge_direction: Optional[str] = None
    target_lane: Optional[str] = None
    starts_at: Optional[datetime] = None
    ends_at: Optional[datetime] = None
    active: bool = False
    countdown_minutes: int = 0


class EventPlanner:
    """
    Builds and maintains surge-biased signal plans before known event endings.
    """

    def __init__(self) -> None:
        self.state = EventPlanState()

    def schedule_event_plan(self, event_id: int, event_end: datetime, direction: str) -> None:
        """
        Arms a plan that starts 30 minutes before event end.
        """
        self.state.active_event_id = event_id
        self.state.surge_direction = direction.lower()
        self.state.target_lane = DIR_TO_LANE.get(self.state.surge_direction, "lane1")
        self.state.starts_at = event_end - timedelta(minutes=30)
        self.state.ends_at = event_end + timedelta(minutes=10)
        self.state.active = False

    def tick(self, now: datetime) -> None:
        """
        Advances planner state each second and computes countdown/activity.
        """
        if not self.state.starts_at or not self.state.ends_at:
            self.state.countdown_minutes = 0
            self.state.active = False
            return
        if now < self.state.starts_at:
            self.state.countdown_minutes = int((self.state.starts_at - now).total_seconds() // 60)
            self.state.active = False
            return
        if self.state.starts_at <= now <= self.state.ends_at:
            self.state.countdown_minutes = 0
            self.state.active = True
            return
        self.state.active = False

    def apply_to_signal_timings(self, current: Dict[str, float]) -> Dict[str, float]:
        """
        Returns surge-biased plan giving ~70% green to exit direction when active.
        """
        if not self.state.active or not self.state.target_lane:
            return dict(current)
        total_cycle = max(60.0, float(sum(current.values()) or 120.0))
        surge = total_cycle * 0.7
        others = (total_cycle - surge) / 3.0
        out = {lane: others for lane in ("lane1", "lane2", "lane3", "lane4")}
        out[self.state.target_lane] = surge
        return out

    def snapshot(self) -> dict:
        """
        Serializable payload for dashboard countdown and status indicator.
        """
        return {
            "event_id": self.state.active_event_id,
            "surge_direction": self.state.surge_direction,
            "target_lane": self.state.target_lane,
            "active": self.state.active,
            "countdown_minutes": self.state.countdown_minutes,
        }

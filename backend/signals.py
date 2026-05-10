"""
Adaptive signal control with chaos/two-wheeler/pedestrian/officer-aware behavior.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

from apscheduler.schedulers.asyncio import AsyncIOScheduler

LANES = ["lane1", "lane2", "lane3", "lane4"]
MIN_GREEN = 15.0
MAX_GREEN = 90.0


def calculate_green_time(
    lane_counts: Dict[str, int],
    emergency_active: bool = False,
    ambulance_lane: Optional[str] = None,
    manual_mode: bool = False,
    chaos_score: float = 0.0,
    two_wheeler_ratio: Optional[Dict[str, float]] = None,
    pedestrian_counts: Optional[Dict[str, int]] = None,
    event_plan: Optional[Dict[str, float]] = None,
) -> Dict[str, float]:
    """
    Computes lane green durations while accounting for emergency/manual/chaos/pedestrian factors.
    """
    if manual_mode:
        return {lane: 0.0 for lane in LANES}
    if emergency_active and ambulance_lane in LANES:
        return {lane: (MAX_GREEN if lane == ambulance_lane else 0.0) for lane in LANES}
    if event_plan:
        return dict(event_plan)

    total = sum(max(0, int(lane_counts.get(l, 0))) for l in LANES)
    if total <= 0:
        out = {lane: MIN_GREEN for lane in LANES}
    else:
        out = {}
        for lane in LANES:
            share = max(0, int(lane_counts.get(lane, 0))) / total
            out[lane] = MIN_GREEN + share * (MAX_GREEN - MIN_GREEN)

    if chaos_score > 60:
        out = {k: min(MAX_GREEN, v + 8.0) for k, v in out.items()}
    elif chaos_score > 30:
        out = {k: min(MAX_GREEN, v + 3.0) for k, v in out.items()}

    if two_wheeler_ratio:
        for lane, ratio in two_wheeler_ratio.items():
            if ratio >= 0.6 and lane in out:
                out[lane] = min(MAX_GREEN, out[lane] + 5.0)

    if pedestrian_counts and sum(pedestrian_counts.values()) > 10:
        # Hold minimum effective crossing windows by reducing all cuts.
        out = {k: max(MIN_GREEN + 5.0, v) for k, v in out.items()}

    return {k: float(round(v, 2)) for k, v in out.items()}


def fixed_timing_green() -> Dict[str, float]:
    """
    Baseline fixed plan.
    """
    return {lane: 30.0 for lane in LANES}


@dataclass
class SignalPhaseState:
    """
    Runtime state for signal sequence.
    """

    current_green_lane: str = "lane1"
    seconds_remaining: float = 30.0
    green_durations: Dict[str, float] = field(default_factory=fixed_timing_green)
    phase_index: int = 0
    held_compensation: Dict[str, float] = field(default_factory=lambda: {l: 0.0 for l in LANES})
    manual_mode: bool = False
    flashing_yellow: bool = False
    two_wheeler_advance_countdown: float = 0.0
    two_wheeler_advance_lanes: List[str] = field(default_factory=list)

    def apply_compensation(self, lane: str, seconds: float) -> None:
        """
        Adds compensation time to a lane.
        """
        if lane in self.held_compensation:
            self.held_compensation[lane] += max(0.0, seconds)


class SignalController:
    """
    APScheduler-backed phase controller.
    """

    def __init__(
        self,
        get_lane_counts: Callable[[], Dict[str, int]],
        get_emergency: Callable[[], tuple[bool, Optional[str]]],
        get_context: Optional[Callable[[], Dict[str, object]]] = None,
    ) -> None:
        self._get_lane_counts = get_lane_counts
        self._get_emergency = get_emergency
        self._get_context = get_context or (lambda: {})
        self.state = SignalPhaseState()
        self.scheduler = AsyncIOScheduler()
        self._on_tick_callbacks: List[Callable[[SignalPhaseState], None]] = []

    def on_tick(self, cb: Callable[[SignalPhaseState], None]) -> None:
        """
        Registers callback invoked every tick.
        """
        self._on_tick_callbacks.append(cb)

    def _emit(self) -> None:
        for cb in self._on_tick_callbacks:
            cb(self.state)

    async def _tick(self) -> None:
        """
        Advances signal state by one second.
        """
        emergency, amb_lane = self._get_emergency()
        counts = self._get_lane_counts()
        ctx = self._get_context()
        manual_mode = bool(ctx.get("manual_mode", False))
        chaos_score = float(ctx.get("chaos_score", 0.0))
        two_ratio = ctx.get("two_wheeler_ratio", {}) or {}
        ped_counts = ctx.get("pedestrian_counts", {}) or {}
        event_plan = ctx.get("event_plan")

        self.state.manual_mode = manual_mode
        self.state.flashing_yellow = manual_mode
        self.state.two_wheeler_advance_lanes = [k for k, v in two_ratio.items() if float(v) >= 0.6]
        self.state.two_wheeler_advance_countdown = 5.0 if self.state.two_wheeler_advance_lanes else 0.0
        self.state.green_durations = calculate_green_time(
            counts,
            emergency_active=emergency,
            ambulance_lane=amb_lane,
            manual_mode=manual_mode,
            chaos_score=chaos_score,
            two_wheeler_ratio=two_ratio,
            pedestrian_counts=ped_counts,
            event_plan=event_plan,
        )

        if manual_mode:
            self.state.seconds_remaining = (self.state.seconds_remaining + 1.0) % 2.0
            self._emit()
            return

        self.state.seconds_remaining -= 1.0
        if self.state.seconds_remaining <= 0:
            self.state.phase_index = (self.state.phase_index + 1) % len(LANES)
            self.state.current_green_lane = LANES[self.state.phase_index]
            base = self.state.green_durations.get(self.state.current_green_lane, MIN_GREEN)
            comp = self.state.held_compensation.get(self.state.current_green_lane, 0.0)
            extra = min(comp, 15.0)
            self.state.seconds_remaining = float(base + extra)
            if extra > 0:
                self.state.held_compensation[self.state.current_green_lane] = max(0.0, comp - extra)
        self._emit()

    def start(self) -> None:
        """
        Starts scheduler.
        """
        if not self.scheduler.running:
            self.scheduler.add_job(self._tick, "interval", seconds=1, id="signal_tick")
            self.scheduler.start()

    def shutdown(self) -> None:
        """
        Stops scheduler.
        """
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)


def estimate_average_wait_time(lane_counts: Dict[str, int], green_times: Dict[str, float]) -> float:
    """
    Estimates average wait in seconds.
    """
    total_veh = sum(max(0, int(lane_counts.get(l, 0))) for l in LANES)
    if total_veh <= 0:
        return 0.0
    cycle = sum(max(0.01, green_times.get(l, MIN_GREEN)) for l in LANES)
    waits = []
    for lane in LANES:
        v = max(0, int(lane_counts.get(lane, 0)))
        if v == 0:
            continue
        g = max(0.01, green_times.get(lane, MIN_GREEN))
        waits.append((cycle - g) / 2.0 * (v / max(1, total_veh)))
    return float(round(sum(waits), 2))

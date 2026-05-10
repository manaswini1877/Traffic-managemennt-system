"""
Session-level fuel and emissions estimation for fixed-time vs AI timing.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict

IDLE_LPH = {
    "car": 0.5,
    "truck": 1.2,
    "bus": 1.5,
    "bike": 0.3,
    "motorcycle": 0.3,
}
CO2_PER_LITER = {"petrol": 2.31, "diesel": 2.68}


def _fuel_for_seconds(label: str, seconds: float) -> float:
    """
    Converts idle seconds for one vehicle type into liters consumed.
    """
    liters_per_hour = IDLE_LPH.get(label, 0.5)
    return liters_per_hour * (seconds / 3600.0)


def _co2_for_fuel(label: str, liters: float) -> float:
    """
    Converts liters to CO2 kg using diesel/petrol factor by vehicle type.
    """
    fuel_type = "diesel" if label in {"truck", "bus"} else "petrol"
    return liters * CO2_PER_LITER[fuel_type]


@dataclass
class EmissionsTracker:
    """
    Tracks cumulative AI vs fixed emissions and equivalent savings.
    """

    ai_fuel_liters: float = 0.0
    fixed_fuel_liters: float = 0.0
    ai_co2_kg: float = 0.0
    fixed_co2_kg: float = 0.0
    fuel_price_per_liter: float = 100.0
    history: list = field(default_factory=list)

    def tick(self, vehicle_type_counts: Dict[str, int], ai_wait: float, fixed_wait: float) -> None:
        """
        Updates cumulative counters using one-second style increments.
        """
        ai_factor = max(0.1, ai_wait / 30.0)
        fixed_factor = max(0.1, fixed_wait / 30.0)
        ai_delta_fuel = 0.0
        fixed_delta_fuel = 0.0
        ai_delta_co2 = 0.0
        fixed_delta_co2 = 0.0

        for label, count in vehicle_type_counts.items():
            for _ in range(max(0, int(count))):
                ai_f = _fuel_for_seconds(label, ai_factor)
                fx_f = _fuel_for_seconds(label, fixed_factor)
                ai_delta_fuel += ai_f
                fixed_delta_fuel += fx_f
                ai_delta_co2 += _co2_for_fuel(label, ai_f)
                fixed_delta_co2 += _co2_for_fuel(label, fx_f)

        self.ai_fuel_liters += ai_delta_fuel
        self.fixed_fuel_liters += fixed_delta_fuel
        self.ai_co2_kg += ai_delta_co2
        self.fixed_co2_kg += fixed_delta_co2

        self.history.append(
            {
                "fixed_co2": round(self.fixed_co2_kg, 4),
                "ai_co2": round(self.ai_co2_kg, 4),
                "saved_co2": round(max(0.0, self.fixed_co2_kg - self.ai_co2_kg), 4),
            }
        )
        self.history = self.history[-720:]

    def snapshot(self) -> dict:
        """
        Returns formatted dashboard metrics for emissions widget/analytics.
        """
        co2_saved = max(0.0, self.fixed_co2_kg - self.ai_co2_kg)
        fuel_saved = max(0.0, self.fixed_fuel_liters - self.ai_fuel_liters)
        return {
            "co2_saved_kg": round(co2_saved, 3),
            "fuel_saved_liters": round(fuel_saved, 3),
            "money_saved": round(fuel_saved * self.fuel_price_per_liter, 2),
            "trees_equivalent": round(co2_saved / 21.0, 3),
            "fixed_co2_kg": round(self.fixed_co2_kg, 3),
            "ai_co2_kg": round(self.ai_co2_kg, 3),
            "history": self.history,
        }

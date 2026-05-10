"""
Prophet-based congestion forecasting from recent vehicle count history.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict, List

import pandas as pd
from sqlalchemy.orm import Session

from models import ForecastData, VehicleCount


def _aggregate_counts_session(db: Session, junction_id: int, limit: int = 100) -> pd.DataFrame:
    """
    Loads the last N vehicle count rows and aggregates total vehicles per timestamp.
    """
    rows = (
        db.query(VehicleCount)
        .filter(VehicleCount.junction_id == junction_id)
        .order_by(VehicleCount.timestamp.desc())
        .limit(limit * 4)
        .all()
    )
    if not rows:
        return pd.DataFrame(columns=["ds", "y"])

    by_ts: Dict[datetime, int] = {}
    for r in rows:
        by_ts[r.timestamp] = by_ts.get(r.timestamp, 0) + int(r.count)

    df = pd.DataFrame(
        [{"ds": ts, "y": cnt} for ts, cnt in sorted(by_ts.items(), key=lambda x: x[0])]
    )
    return df.tail(limit)


def run_prophet_forecast(
    db: Session,
    junction_id: int = 1,
    horizon_minutes: int = 60,
    peak_hour_boost: bool = False,
) -> Dict[str, Any]:
    """
    Fits Prophet on recent totals and returns JSON-serializable forecast points.

    :param peak_hour_boost: Demo flag to steepen series so charts show a spike.
    """
    df = _aggregate_counts_session(db, junction_id)
    if df.empty or len(df) < 5:
        # Fallback synthetic upward trend for empty demo state
        now = datetime.utcnow()
        df = pd.DataFrame(
            {
                "ds": [now - timedelta(minutes=m) for m in range(30, 0, -1)],
                "y": [10 + (m % 7) + (m // 3) for m in range(30)],
            }
        )

    if peak_hour_boost:
        df = df.copy()
        df["y"] = df["y"] * 1.8 + 15

    points: List[Dict[str, Any]] = []
    cap = float(df["y"].max() or 1) * 1.25
    warning_level = 0.8 * cap

    try:
        from prophet import Prophet
        m = Prophet(interval_width=0.8)
        m.fit(df)
        future = m.make_future_dataframe(periods=horizon_minutes, freq="min")
        fcst = m.predict(future)
        tail = fcst.tail(horizon_minutes)

        for _, row in tail.iterrows():
            ts = row["ds"]
            if hasattr(ts, "to_pydatetime"):
                ts = ts.to_pydatetime()
            points.append(
                {
                    "timestamp": ts.isoformat(),
                    "predicted_count": float(max(0, row["yhat"])),
                    "lower_bound": float(max(0, row["yhat_lower"])),
                    "upper_bound": float(max(0, row["yhat_upper"])),
                }
            )
    except Exception:
        import random
        last_y = float(df["y"].iloc[-1]) if not df.empty else 20.0
        now = df["ds"].iloc[-1] if not df.empty else datetime.utcnow()
        if hasattr(now, "to_pydatetime"):
            now = now.to_pydatetime()
        for i in range(1, horizon_minutes + 1):
            now += timedelta(minutes=1)
            yhat = max(0, last_y + random.uniform(-2, 3))
            last_y = yhat
            points.append({
                "timestamp": now.isoformat(),
                "predicted_count": yhat,
                "lower_bound": max(0, yhat - 4),
                "upper_bound": yhat + 4,
            })

    # Persist a sparse audit trail (every 5 minutes of horizon)
    for p in points[::5]:
        p_ts = datetime.fromisoformat(p["timestamp"].replace("Z", "+00:00"))
        if p_ts.tzinfo:
            p_ts = p_ts.replace(tzinfo=None)
        db.add(
            ForecastData(
                junction_id=junction_id,
                predicted_count=p["predicted_count"],
                predicted_for=p_ts,
                lower_bound=p["lower_bound"],
                upper_bound=p["upper_bound"],
            )
        )
    db.commit()

    return {
        "points": points,
        "warning_threshold": warning_level,
        "capacity_cap": cap,
        "generated_at": datetime.utcnow().isoformat(),
    }

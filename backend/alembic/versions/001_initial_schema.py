"""initial schema

Revision ID: 001_initial
Revises:
Create Date: 2026-05-10

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "junctions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("location_lat", sa.Float(), nullable=True),
        sa.Column("location_lng", sa.Float(), nullable=True),
        sa.Column("num_lanes", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_junctions_id"), "junctions", ["id"], unique=False)

    op.create_table(
        "vehicle_counts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("junction_id", sa.Integer(), nullable=False),
        sa.Column("lane", sa.String(length=32), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False),
        sa.Column("vehicle_types", sa.Text(), nullable=True),
        sa.Column("frame_number", sa.Integer(), nullable=False),
        sa.Column("timestamp", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(
            ["junction_id"],
            ["junctions.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_vehicle_counts_id"), "vehicle_counts", ["id"], unique=False)

    op.create_table(
        "signal_cycles",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("junction_id", sa.Integer(), nullable=False),
        sa.Column("phase", sa.String(length=32), nullable=False),
        sa.Column("green_duration", sa.Float(), nullable=False),
        sa.Column("vehicle_count", sa.Integer(), nullable=False),
        sa.Column("timestamp", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(
            ["junction_id"],
            ["junctions.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_signal_cycles_id"), "signal_cycles", ["id"], unique=False)

    op.create_table(
        "emergency_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("triggered_at", sa.DateTime(), nullable=False),
        sa.Column("cleared_at", sa.DateTime(), nullable=True),
        sa.Column("ambulance_lane", sa.String(length=32), nullable=False),
        sa.Column("junctions_affected", sa.Text(), nullable=True),
        sa.Column("response_time_saved", sa.Float(), nullable=False),
        sa.Column("fixed_system_delay", sa.Float(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_emergency_events_id"), "emergency_events", ["id"], unique=False)

    op.create_table(
        "forecast_data",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("junction_id", sa.Integer(), nullable=False),
        sa.Column("predicted_count", sa.Float(), nullable=False),
        sa.Column("predicted_for", sa.DateTime(), nullable=False),
        sa.Column("lower_bound", sa.Float(), nullable=True),
        sa.Column("upper_bound", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(
            ["junction_id"],
            ["junctions.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_forecast_data_id"), "forecast_data", ["id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_forecast_data_id"), table_name="forecast_data")
    op.drop_table("forecast_data")
    op.drop_index(op.f("ix_emergency_events_id"), table_name="emergency_events")
    op.drop_table("emergency_events")
    op.drop_index(op.f("ix_signal_cycles_id"), table_name="signal_cycles")
    op.drop_table("signal_cycles")
    op.drop_index(op.f("ix_vehicle_counts_id"), table_name="vehicle_counts")
    op.drop_table("vehicle_counts")
    op.drop_index(op.f("ix_junctions_id"), table_name="junctions")
    op.drop_table("junctions")

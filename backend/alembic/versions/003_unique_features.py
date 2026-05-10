"""unique feature tables

Revision ID: 003_unique_features
Revises: 001_initial
Create Date: 2026-05-10
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "003_unique_features"
down_revision: Union[str, None] = "001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """
    Creates new operational tables for officer events, safety, events, and audit logs.
    """
    op.create_table(
        "officer_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("detected_at", sa.DateTime(), nullable=False),
        sa.Column("handed_back_at", sa.DateTime(), nullable=True),
        sa.Column("duration_minutes", sa.Float(), nullable=False),
        sa.Column("junction_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["junction_id"], ["junctions.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_officer_events_id"), "officer_events", ["id"], unique=False)

    op.create_table(
        "safety_incidents",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("incident_type", sa.String(length=64), nullable=False),
        sa.Column("junction_id", sa.Integer(), nullable=False),
        sa.Column("timestamp", sa.DateTime(), nullable=False),
        sa.Column("vehicle_id", sa.String(length=64), nullable=True),
        sa.Column("pedestrian_count_nearby", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["junction_id"], ["junctions.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_safety_incidents_id"), "safety_incidents", ["id"], unique=False)

    op.create_table(
        "events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("event_date", sa.String(length=32), nullable=False),
        sa.Column("event_time", sa.String(length=32), nullable=False),
        sa.Column("expected_crowd", sa.Integer(), nullable=False),
        sa.Column("direction", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_events_id"), "events", ["id"], unique=False)

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("action", sa.String(length=128), nullable=False),
        sa.Column("user", sa.String(length=128), nullable=False),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column("timestamp", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_audit_logs_id"), "audit_logs", ["id"], unique=False)


def downgrade() -> None:
    """
    Drops unique-feature tables.
    """
    op.drop_index(op.f("ix_audit_logs_id"), table_name="audit_logs")
    op.drop_table("audit_logs")
    op.drop_index(op.f("ix_events_id"), table_name="events")
    op.drop_table("events")
    op.drop_index(op.f("ix_safety_incidents_id"), table_name="safety_incidents")
    op.drop_table("safety_incidents")
    op.drop_index(op.f("ix_officer_events_id"), table_name="officer_events")
    op.drop_table("officer_events")

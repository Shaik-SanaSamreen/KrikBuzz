"""Initial Krikbuzz Live database schema.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-23 06:55:00.000000+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0001_initial_schema"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. users
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=20), server_default="fan", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("role IN ('fan', 'admin')", name=op.f("ck_users_role_valid")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
    )
    op.create_index(op.f("ix_users_email"), "users", ["email"], unique=True)

    # 2. matches (string ID supports 'demo')
    op.create_table(
        "matches",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("team_a", sa.String(length=100), nullable=False),
        sa.Column("team_b", sa.String(length=100), nullable=False),
        sa.Column("status", sa.String(length=32), server_default="upcoming", nullable=False),
        sa.Column("current_innings", sa.Integer(), server_default="1", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('upcoming', 'live', 'innings_break', 'completed', 'delayed')",
            name=op.f("ck_matches_status_valid"),
        ),
        sa.CheckConstraint("current_innings >= 1", name=op.f("ck_matches_current_innings_positive")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_matches")),
    )
    op.create_index(op.f("ix_matches_status"), "matches", ["status"], unique=False)

    # 3. innings
    op.create_table(
        "innings",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("match_id", sa.String(length=64), nullable=False),
        sa.Column("innings_number", sa.Integer(), nullable=False),
        sa.Column("batting_team", sa.String(length=100), nullable=False),
        sa.Column("bowling_team", sa.String(length=100), nullable=False),
        sa.Column("total_runs", sa.Integer(), server_default="0", nullable=False),
        sa.Column("wickets", sa.Integer(), server_default="0", nullable=False),
        sa.Column("legal_balls", sa.Integer(), server_default="0", nullable=False),
        sa.Column("extras", sa.Integer(), server_default="0", nullable=False),
        sa.CheckConstraint("innings_number >= 1", name=op.f("ck_innings_innings_number_positive")),
        sa.CheckConstraint("total_runs >= 0", name=op.f("ck_innings_total_runs_non_negative")),
        sa.CheckConstraint("wickets >= 0 AND wickets <= 10", name=op.f("ck_innings_wickets_range")),
        sa.CheckConstraint("legal_balls >= 0", name=op.f("ck_innings_legal_balls_non_negative")),
        sa.CheckConstraint("extras >= 0", name=op.f("ck_innings_extras_non_negative")),
        sa.ForeignKeyConstraint(
            ["match_id"],
            ["matches.id"],
            name=op.f("fk_innings_match_id_matches"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_innings")),
        sa.UniqueConstraint("match_id", "innings_number", name="uq_innings_match_number"),
    )
    op.create_index(op.f("ix_innings_match_id"), "innings", ["match_id"], unique=False)

    # 4. balls (ordered per-match by seq for reconnect replay)
    op.create_table(
        "balls",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("match_id", sa.String(length=64), nullable=False),
        sa.Column("innings_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("over_number", sa.Integer(), nullable=False),
        sa.Column("ball_number", sa.Integer(), nullable=False),
        sa.Column("batsman_runs", sa.Integer(), server_default="0", nullable=False),
        sa.Column("extra_runs", sa.Integer(), server_default="0", nullable=False),
        sa.Column("total_runs", sa.Integer(), server_default="0", nullable=False),
        sa.Column("wicket", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("wicket_type", sa.String(length=50), nullable=True),
        sa.Column("is_legal", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("commentary", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("seq >= 1", name=op.f("ck_balls_seq_positive")),
        sa.CheckConstraint("over_number >= 1", name=op.f("ck_balls_over_number_positive")),
        sa.CheckConstraint("ball_number >= 1", name=op.f("ck_balls_ball_number_positive")),
        sa.CheckConstraint("batsman_runs >= 0", name=op.f("ck_balls_batsman_runs_non_negative")),
        sa.CheckConstraint("extra_runs >= 0", name=op.f("ck_balls_extra_runs_non_negative")),
        sa.CheckConstraint("total_runs >= 0", name=op.f("ck_balls_total_runs_non_negative")),
        sa.ForeignKeyConstraint(
            ["innings_id"],
            ["innings.id"],
            name=op.f("fk_balls_innings_id_innings"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["match_id"],
            ["matches.id"],
            name=op.f("fk_balls_match_id_matches"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_balls")),
        sa.UniqueConstraint("match_id", "seq", name="uq_balls_match_seq"),
    )
    op.create_index(op.f("ix_balls_innings_id"), "balls", ["innings_id"], unique=False)
    op.create_index("ix_balls_innings_over_ball", "balls", ["innings_id", "over_number", "ball_number"], unique=False)
    op.create_index("ix_balls_match_seq", "balls", ["match_id", "seq"], unique=False)

    # 5. predictions
    op.create_table(
        "predictions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("match_id", sa.String(length=64), nullable=False),
        sa.Column("innings_number", sa.Integer(), nullable=False),
        sa.Column("over_number", sa.Integer(), nullable=False),
        sa.Column("bucket", sa.String(length=10), nullable=False),
        sa.Column("points", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("innings_number >= 1", name=op.f("ck_predictions_innings_number_positive")),
        sa.CheckConstraint("over_number >= 1", name=op.f("ck_predictions_over_number_positive")),
        sa.CheckConstraint("bucket IN ('0-5', '6-10', '11+')", name=op.f("ck_predictions_bucket_valid")),
        sa.CheckConstraint("points IS NULL OR points >= 0", name=op.f("ck_predictions_points_non_negative")),
        sa.ForeignKeyConstraint(
            ["match_id"],
            ["matches.id"],
            name=op.f("fk_predictions_match_id_matches"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_predictions_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_predictions")),
        sa.UniqueConstraint(
            "user_id",
            "match_id",
            "innings_number",
            "over_number",
            name="uq_predictions_user_match_innings_over",
        ),
    )
    op.create_index("ix_predictions_match_innings_over", "predictions", ["match_id", "innings_number", "over_number"], unique=False)
    op.create_index(op.f("ix_predictions_user_id"), "predictions", ["user_id"], unique=False)
    op.create_index("ix_predictions_user_points", "predictions", ["user_id", "points"], unique=False)

    # 6. chat_messages
    op.create_table(
        "chat_messages",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("match_id", sa.String(length=64), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("moderation_status", sa.String(length=20), server_default="approved", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "moderation_status IN ('pending', 'approved', 'flagged', 'removed')",
            name=op.f("ck_chat_messages_moderation_status_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["match_id"],
            ["matches.id"],
            name=op.f("fk_chat_messages_match_id_matches"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_chat_messages_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_chat_messages")),
    )
    op.create_index("ix_chat_messages_match_created", "chat_messages", ["match_id", "created_at"], unique=False)
    op.create_index(op.f("ix_chat_messages_user_id"), "chat_messages", ["user_id"], unique=False)

    # 7. match_events
    op.create_table(
        "match_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("match_id", sa.String(length=64), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column(
            "event_data",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["match_id"],
            ["matches.id"],
            name=op.f("fk_match_events_match_id_matches"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_match_events")),
    )
    op.create_index("ix_match_events_match_created", "match_events", ["match_id", "created_at"], unique=False)
    op.create_index("ix_match_events_type", "match_events", ["event_type"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_match_events_type", table_name="match_events")
    op.drop_index("ix_match_events_match_created", table_name="match_events")
    op.drop_table("match_events")

    op.drop_index(op.f("ix_chat_messages_user_id"), table_name="chat_messages")
    op.drop_index("ix_chat_messages_match_created", table_name="chat_messages")
    op.drop_table("chat_messages")

    op.drop_index("ix_predictions_user_points", table_name="predictions")
    op.drop_index(op.f("ix_predictions_user_id"), table_name="predictions")
    op.drop_index("ix_predictions_match_innings_over", table_name="predictions")
    op.drop_table("predictions")

    op.drop_index("ix_balls_match_seq", table_name="balls")
    op.drop_index("ix_balls_innings_over_ball", table_name="balls")
    op.drop_index(op.f("ix_balls_innings_id"), table_name="balls")
    op.drop_table("balls")

    op.drop_index(op.f("ix_innings_match_id"), table_name="innings")
    op.drop_table("innings")

    op.drop_index(op.f("ix_matches_status"), table_name="matches")
    op.drop_table("matches")

    op.drop_index(op.f("ix_users_email"), table_name="users")
    op.drop_table("users")

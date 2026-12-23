import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, utc_now

if TYPE_CHECKING:
    from app.models.innings import Innings
    from app.models.match import Match


class Ball(Base):
    """Ball-by-ball delivery record ordered by per-match seq for reconnect replay."""

    __tablename__ = "balls"
    __table_args__ = (
        UniqueConstraint("match_id", "seq", name="uq_balls_match_seq"),
        Index("ix_balls_match_seq", "match_id", "seq"),
        Index("ix_balls_innings_over_ball", "innings_id", "over_number", "ball_number"),
        CheckConstraint("seq >= 1", name="seq_positive"),
        CheckConstraint("over_number >= 1", name="over_number_positive"),
        CheckConstraint("ball_number >= 1", name="ball_number_positive"),
        CheckConstraint("batsman_runs >= 0", name="batsman_runs_non_negative"),
        CheckConstraint("extra_runs >= 0", name="extra_runs_non_negative"),
        CheckConstraint("total_runs >= 0", name="total_runs_non_negative"),
        CheckConstraint(
            "commentary_status IN ('pending', 'completed', 'failed', 'skipped')",
            name="commentary_status_valid",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    match_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("matches.id", ondelete="CASCADE"),
        nullable=False,
    )
    innings_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("innings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    over_number: Mapped[int] = mapped_column(Integer, nullable=False)
    ball_number: Mapped[int] = mapped_column(Integer, nullable=False)
    batsman_runs: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    extra_runs: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    total_runs: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    wicket: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    wicket_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    is_legal: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    commentary: Mapped[str] = mapped_column(Text, nullable=False)
    commentary_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending",
        server_default="pending",
    )
    commentary_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
    )

    match: Mapped["Match"] = relationship(back_populates="balls")
    innings: Mapped["Innings"] = relationship(back_populates="balls")

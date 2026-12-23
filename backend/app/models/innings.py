import uuid
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.ball import Ball
    from app.models.match import Match


class Innings(Base):
    """Innings state and aggregate score for a match."""

    __tablename__ = "innings"
    __table_args__ = (
        UniqueConstraint("match_id", "innings_number", name="uq_innings_match_number"),
        CheckConstraint("innings_number >= 1", name="innings_number_positive"),
        CheckConstraint("total_runs >= 0", name="total_runs_non_negative"),
        CheckConstraint("wickets >= 0 AND wickets <= 10", name="wickets_range"),
        CheckConstraint("legal_balls >= 0", name="legal_balls_non_negative"),
        CheckConstraint("extras >= 0", name="extras_non_negative"),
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
        index=True,
    )
    innings_number: Mapped[int] = mapped_column(Integer, nullable=False)
    batting_team: Mapped[str] = mapped_column(String(100), nullable=False)
    bowling_team: Mapped[str] = mapped_column(String(100), nullable=False)
    total_runs: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    wickets: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    legal_balls: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    extras: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")

    match: Mapped["Match"] = relationship(back_populates="innings")
    balls: Mapped[list["Ball"]] = relationship(
        back_populates="innings",
        cascade="all, delete-orphan",
    )

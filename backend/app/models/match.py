from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, utc_now

if TYPE_CHECKING:
    from app.models.ball import Ball
    from app.models.chat_message import ChatMessage
    from app.models.innings import Innings
    from app.models.match_event import MatchEvent
    from app.models.prediction import Prediction


class Match(Base):
    """Cricket match fixture supporting string IDs such as 'demo'."""

    __tablename__ = "matches"
    __table_args__ = (
        CheckConstraint(
            "status IN ('upcoming', 'live', 'innings_break', 'completed', 'delayed')",
            name="status_valid",
        ),
        CheckConstraint("current_innings >= 1", name="current_innings_positive"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    team_a: Mapped[str] = mapped_column(String(100), nullable=False)
    team_b: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="upcoming",
        server_default="upcoming",
        index=True,
    )
    current_innings: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        server_default="1",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
    )

    innings: Mapped[list["Innings"]] = relationship(
        back_populates="match",
        cascade="all, delete-orphan",
    )
    balls: Mapped[list["Ball"]] = relationship(
        back_populates="match",
        cascade="all, delete-orphan",
    )
    predictions: Mapped[list["Prediction"]] = relationship(
        back_populates="match",
        cascade="all, delete-orphan",
    )
    chat_messages: Mapped[list["ChatMessage"]] = relationship(
        back_populates="match",
        cascade="all, delete-orphan",
    )
    events: Mapped[list["MatchEvent"]] = relationship(
        back_populates="match",
        cascade="all, delete-orphan",
    )

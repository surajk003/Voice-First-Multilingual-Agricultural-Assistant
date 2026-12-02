"""Persistence: sessions (hashed phone ids only), message idempotency, interaction log, feedback, eval set.
SQLAlchemy; SQLite by default, PostgreSQL in docker-compose."""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from sqlalchemy import Boolean, Float, Integer, String, Text, create_engine, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker
from sqlalchemy.pool import StaticPool


class Base(DeclarativeBase):
    pass


class SessionRow(Base):
    __tablename__ = "sessions"
    phone_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    language: Mapped[str] = mapped_column(String(4), default="hi")
    state: Mapped[str | None] = mapped_column(String(64), nullable=True)
    consent: Mapped[bool] = mapped_column(Boolean, default=False)
    consent_asked: Mapped[bool] = mapped_column(Boolean, default=False)
    created: Mapped[float] = mapped_column(Float, default=time.time)


class ProcessedMessage(Base):
    __tablename__ = "processed_messages"
    message_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    ts: Mapped[float] = mapped_column(Float, default=time.time)


class Interaction(Base):
    __tablename__ = "interactions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ts: Mapped[float] = mapped_column(Float, default=time.time)
    phone_hash: Mapped[str] = mapped_column(String(64))
    channel: Mapped[str] = mapped_column(String(16), default="whatsapp")
    transcript: Mapped[str] = mapped_column(Text, default="")
    language: Mapped[str] = mapped_column(String(4), default="hi")
    intent: Mapped[str] = mapped_column(String(32), default="")
    action: Mapped[str] = mapped_column(String(16), default="")
    reason: Mapped[str] = mapped_column(String(48), default="")
    answer: Mapped[str] = mapped_column(Text, default="")
    sources: Mapped[str] = mapped_column(Text, default="[]")
    asr_conf: Mapped[float] = mapped_column(Float, default=0.0)
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    feedback: Mapped[int] = mapped_column(Integer, default=0)  # +1 / -1 / 0
    review_status: Mapped[str] = mapped_column(String(16), default="")  # '', 'needs_review', 'reviewed'
    corrected_answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    reply_message_id: Mapped[str | None] = mapped_column(String(128), nullable=True)


class Store:
    def __init__(self, url: str):
        if url.startswith("sqlite:///") and url != "sqlite:///:memory:":
            Path(url.replace("sqlite:///", "")).parent.mkdir(parents=True, exist_ok=True)
        kw: dict[str, Any] = {}
        if url.startswith("sqlite"):
            kw["connect_args"] = {"check_same_thread": False}  # FastAPI runs handlers in a thread pool
            if ":memory:" in url:
                kw["poolclass"] = StaticPool  # one shared in-memory DB across connections
        self.engine = create_engine(url, **kw)
        Base.metadata.create_all(self.engine)
        self._sm = sessionmaker(self.engine, expire_on_commit=False)

    def _s(self) -> Session:
        return self._sm()

    # --- sessions ---
    def get_session(self, phone_hash: str) -> SessionRow:
        with self._s() as s:
            row = s.get(SessionRow, phone_hash)
            if row is None:
                row = SessionRow(phone_hash=phone_hash)
                s.add(row)
                s.commit()
            return row

    def update_session(self, phone_hash: str, **fields: Any) -> None:
        with self._s() as s:
            s.execute(update(SessionRow).where(SessionRow.phone_hash == phone_hash).values(**fields))
            s.commit()

    def delete_user(self, phone_hash: str) -> None:
        """Right-to-erasure: remove the session and all interactions for a user."""
        with self._s() as s:
            s.query(Interaction).filter(Interaction.phone_hash == phone_hash).delete()
            s.query(SessionRow).filter(SessionRow.phone_hash == phone_hash).delete()
            s.commit()

    # --- idempotency ---
    def mark_processed(self, message_id: str) -> bool:
        """True if newly marked; False if this message id was already processed (duplicate webhook)."""
        with self._s() as s:
            s.add(ProcessedMessage(message_id=message_id))
            try:
                s.commit()
                return True
            except IntegrityError:
                s.rollback()
                return False

    # --- interactions ---
    def log_interaction(self, **fields: Any) -> int:
        with self._s() as s:
            row = Interaction(**fields)
            s.add(row)
            s.commit()
            return row.id

    def list_interactions(self, review_status: str | None = None, limit: int = 200) -> list[Interaction]:
        with self._s() as s:
            q = select(Interaction).order_by(Interaction.id.desc()).limit(limit)
            if review_status:
                q = q.where(Interaction.review_status == review_status)
            return list(s.scalars(q))

    def set_feedback(self, interaction_id: int, value: int) -> None:
        with self._s() as s:
            s.execute(update(Interaction).where(Interaction.id == interaction_id).values(feedback=value))
            if value < 0:
                s.execute(update(Interaction).where(Interaction.id == interaction_id, Interaction.review_status == "")
                          .values(review_status="needs_review"))
            s.commit()

    def feedback_for_reply(self, reply_message_id: str, value: int) -> None:
        with self._s() as s:
            row = s.scalars(select(Interaction).where(Interaction.reply_message_id == reply_message_id)).first()
        if row:
            self.set_feedback(row.id, value)

    def update_reply_id(self, interaction_id: int, reply_message_id: str) -> None:
        with self._s() as s:
            s.execute(update(Interaction).where(Interaction.id == interaction_id).values(reply_message_id=reply_message_id))
            s.commit()

    def set_review(self, interaction_id: int, corrected: str | None, status: str = "reviewed") -> None:
        with self._s() as s:
            s.execute(update(Interaction).where(Interaction.id == interaction_id)
                      .values(corrected_answer=corrected, review_status=status))
            s.commit()

    def anonymise_old(self, max_age_days: float) -> int:
        """Retention: blank transcripts/answers older than the window (aggregates stay for metrics)."""
        cutoff = time.time() - max_age_days * 86400
        with self._s() as s:
            res = s.execute(update(Interaction).where(Interaction.ts < cutoff, Interaction.transcript != "")
                            .values(transcript="", answer="", phone_hash="deleted"))
            s.commit()
            return int(getattr(res, "rowcount", 0) or 0)


def sources_json(sources: list[str]) -> str:
    return json.dumps(sources, ensure_ascii=False)

"""Celery worker (Redis broker): async message processing and scheduled retention purge.

    celery -A agri_assistant.worker worker -B -l info

Not exercised in CI (needs Redis). The API defaults to FastAPI BackgroundTasks; set CELERY_BROKER_URL and route
`channel.process` through `process_message.delay(...)` to scale out.
"""
from __future__ import annotations

import os
from typing import Any

from celery import Celery

from agri_assistant.channel.whatsapp import Incoming
from agri_assistant.config import Settings

app = Celery("agri", broker=os.environ.get("CELERY_BROKER_URL", "redis://localhost:6379/0"))
app.conf.beat_schedule = {"retention-purge": {"task": "agri_assistant.worker.purge_retention", "schedule": 3600.0}}

_state: dict[str, Any] = {}


def _channel() -> Any:
    if "channel" not in _state:
        from agri_assistant.api.main import create_app

        _state["channel"] = create_app(Settings()).state.channel
    return _state["channel"]


@app.task(name="agri_assistant.worker.process_message", bind=True, max_retries=3, default_retry_delay=5)
def process_message(self: Any, msg: dict[str, Any]) -> None:
    try:
        _channel().process(Incoming(**msg))
    except Exception as exc:  # retry transient failures; duplicates are harmless (idempotent by message id)
        raise self.retry(exc=exc) from exc


@app.task(name="agri_assistant.worker.purge_retention")
def purge_retention() -> dict[str, int]:
    from agri_assistant.safety.guardrails import purge_old_files

    s = Settings()
    ch = _channel()
    files = purge_old_files(ch.pipe.audio_dir, s.retention_audio_hours)
    rows = ch.store.anonymise_old(float(os.environ.get("RETENTION_TRANSCRIPT_DAYS", "30")))
    return {"audio_files_deleted": files, "interactions_anonymised": rows}

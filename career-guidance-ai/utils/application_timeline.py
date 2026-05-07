from __future__ import annotations

from extensions import db
from models.application_timeline_model import ApplicationTimelineEvent


def add_timeline_event(
    *,
    application_id: int,
    event_type: str,
    from_status: str | None = None,
    to_status: str | None = None,
    note: str | None = None,
    actor_user_id: int | None = None,
    commit: bool = False,
) -> ApplicationTimelineEvent:
    event = ApplicationTimelineEvent(
        application_id=application_id,
        event_type=event_type,
        from_status=from_status,
        to_status=to_status,
        note=note,
        actor_user_id=actor_user_id,
    )
    db.session.add(event)
    if commit:
        db.session.commit()
    return event

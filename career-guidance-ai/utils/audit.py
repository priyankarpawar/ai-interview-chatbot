from __future__ import annotations

import json
from typing import Any

from flask import request
from flask_login import current_user

from extensions import db
from models.audit_log_model import AuditLog


def _safe_ip_address() -> str:
    forwarded = request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
    if forwarded:
        return forwarded
    return request.remote_addr or ""


def log_audit_event(
    *,
    action: str,
    entity_type: str | None = None,
    entity_id: str | int | None = None,
    metadata: dict[str, Any] | None = None,
    actor_user_id: int | None = None,
    actor_role: str | None = None,
    commit: bool = True,
) -> None:
    metadata_json = None
    if metadata is not None:
        try:
            metadata_json = json.dumps(metadata, ensure_ascii=True, sort_keys=True)
        except TypeError:
            metadata_json = json.dumps({"warning": "unserializable metadata"})

    if actor_user_id is None and current_user.is_authenticated:
        actor_user_id = current_user.id
    if actor_role is None and current_user.is_authenticated:
        actor_role = current_user.role

    audit = AuditLog(
        actor_user_id=actor_user_id,
        actor_role=actor_role,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        metadata_json=metadata_json,
        ip_address=_safe_ip_address(),
    )
    db.session.add(audit)
    if commit:
        db.session.commit()

from __future__ import annotations

import threading
import time

from flask import Flask

from utils.email_queue import process_email_queue


def start_email_queue_worker(app: Flask) -> None:
    if app.config.get("TESTING", False):
        return
    if not app.config.get("EMAIL_QUEUE_AUTORUN", False):
        return
    if app.extensions.get("email_queue_worker_started"):
        return

    interval_seconds = max(5, int(app.config.get("EMAIL_QUEUE_POLL_SECONDS", 30)))

    def _worker() -> None:
        while True:
            try:
                with app.app_context():
                    process_email_queue(limit=20)
            except Exception:
                app.logger.exception("Email queue worker iteration failed")
            time.sleep(interval_seconds)

    thread = threading.Thread(target=_worker, name="email-queue-worker", daemon=True)
    thread.start()
    app.extensions["email_queue_worker_started"] = True

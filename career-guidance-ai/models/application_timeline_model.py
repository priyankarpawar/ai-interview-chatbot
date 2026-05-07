from datetime import datetime

from extensions import db


class ApplicationTimelineEvent(db.Model):
    __tablename__ = "application_timeline_events"

    id = db.Column(db.Integer, primary_key=True)
    application_id = db.Column(
        db.Integer,
        db.ForeignKey("job_applications.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    event_type = db.Column(db.String(50), nullable=False, index=True)
    from_status = db.Column(db.String(30), nullable=True)
    to_status = db.Column(db.String(30), nullable=True)
    note = db.Column(db.Text, nullable=True)
    actor_user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    application = db.relationship("JobApplication", back_populates="timeline_events")
    actor = db.relationship("User", foreign_keys=[actor_user_id])

    def __repr__(self) -> str:
        return (
            f"<ApplicationTimelineEvent id={self.id} app_id={self.application_id} "
            f"event={self.event_type}>"
        )

from datetime import datetime

from sqlalchemy import UniqueConstraint

from extensions import db


class JobApplication(db.Model):
    __tablename__ = "job_applications"
    __table_args__ = (
        UniqueConstraint("job_id", "student_id", name="uq_job_applications_job_student"),
    )

    id = db.Column(db.Integer, primary_key=True)
    job_id = db.Column(db.Integer, db.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    status = db.Column(db.String(30), nullable=False, default="applied")
    admin_notes = db.Column(db.Text, nullable=True)
    interview_at = db.Column(db.DateTime, nullable=True)
    rejected_reason = db.Column(db.Text, nullable=True)
    applied_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    job = db.relationship("Job", back_populates="applications")
    student = db.relationship("User", back_populates="job_applications")
    timeline_events = db.relationship(
        "ApplicationTimelineEvent",
        back_populates="application",
        cascade="all, delete-orphan",
        order_by="desc(ApplicationTimelineEvent.created_at)",
    )

    def __repr__(self) -> str:
        return f"<JobApplication id={self.id} job_id={self.job_id} student_id={self.student_id} status={self.status}>"

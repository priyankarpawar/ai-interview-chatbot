from datetime import datetime

from extensions import db


class Job(db.Model):
    __tablename__ = "jobs"

    id = db.Column(db.Integer, primary_key=True)
    job_title = db.Column(db.String(150), nullable=False, index=True)
    required_skills = db.Column(db.Text, nullable=False)
    min_salary = db.Column(db.Numeric(12, 2), nullable=False)
    max_salary = db.Column(db.Numeric(12, 2), nullable=False)
    experience_level = db.Column(db.String(50), nullable=False, default="beginner")
    location = db.Column(db.String(120), nullable=True)
    work_mode = db.Column(db.String(30), nullable=True)
    company_type = db.Column(db.String(50), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    applications = db.relationship(
        "JobApplication",
        back_populates="job",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<Job id={self.id} title={self.job_title}>"

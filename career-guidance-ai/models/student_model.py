from datetime import datetime

from extensions import db


class StudentProfile(db.Model):
    __tablename__ = "student_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, unique=True)

    education = db.Column(db.String(150), nullable=False)
    branch = db.Column(db.String(120), nullable=False)
    skills = db.Column(db.Text, nullable=False)
    interests = db.Column(db.Text, nullable=True)
    experience_level = db.Column(db.String(50), nullable=False, default="beginner")
    preferred_role = db.Column(db.String(120), nullable=True)

    preferred_location = db.Column(db.String(120), nullable=True)
    preferred_work_mode = db.Column(db.String(30), nullable=True)
    preferred_company_type = db.Column(db.String(50), nullable=True)
    preferred_min_salary = db.Column(db.Numeric(12, 2), nullable=True)

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )

    user = db.relationship("User", back_populates="student_profile")

    def __repr__(self) -> str:
        return f"<StudentProfile id={self.id} user_id={self.user_id}>"

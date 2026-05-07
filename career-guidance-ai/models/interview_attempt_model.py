from datetime import datetime

from extensions import db


class InterviewPrepAttempt(db.Model):
    __tablename__ = "interview_prep_attempts"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    target_role = db.Column(db.String(150), nullable=False, index=True)
    total_questions = db.Column(db.Integer, nullable=False)
    correct_answers = db.Column(db.Integer, nullable=False)
    score_percent = db.Column(db.Numeric(5, 2), nullable=False)
    weak_skills_json = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)

    user = db.relationship("User", back_populates="interview_prep_attempts")

    def __repr__(self) -> str:
        return f"<InterviewPrepAttempt user={self.user_id} role={self.target_role} score={self.score_percent}>"

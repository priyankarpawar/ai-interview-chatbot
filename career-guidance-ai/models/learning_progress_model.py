from datetime import datetime

from extensions import db


class LearningPathProgress(db.Model):
    __tablename__ = "learning_path_progress"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    target_role = db.Column(db.String(150), nullable=False, index=True)
    week_number = db.Column(db.Integer, nullable=False, index=True)
    skill = db.Column(db.String(120), nullable=False, index=True)
    activity_text = db.Column(db.Text, nullable=False)
    activity_hash = db.Column(db.String(64), nullable=False, index=True)
    is_completed = db.Column(db.Boolean, nullable=False, default=False, index=True)
    completed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint(
            "user_id",
            "target_role",
            "week_number",
            "skill",
            "activity_hash",
            name="uq_learning_progress_entry",
        ),
    )

    user = db.relationship("User", back_populates="learning_progress_entries")

    def __repr__(self) -> str:
        return f"<LearningPathProgress user={self.user_id} role={self.target_role} week={self.week_number}>"

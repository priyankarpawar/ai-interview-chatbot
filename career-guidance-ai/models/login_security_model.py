from datetime import datetime

from extensions import db


class LoginSecurityState(db.Model):
    __tablename__ = "login_security_states"

    id = db.Column(db.Integer, primary_key=True)
    key_type = db.Column(db.String(20), nullable=False, index=True)
    key_value = db.Column(db.String(255), nullable=False, index=True)

    rate_window_started_at = db.Column(db.DateTime, nullable=True)
    rate_window_count = db.Column(db.Integer, nullable=False, default=0)

    failed_window_started_at = db.Column(db.DateTime, nullable=True)
    failed_count = db.Column(db.Integer, nullable=False, default=0)
    locked_until = db.Column(db.DateTime, nullable=True)

    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint("key_type", "key_value", name="uq_login_security_key"),
    )

    def __repr__(self) -> str:
        return f"<LoginSecurityState {self.key_type}:{self.key_value}>"

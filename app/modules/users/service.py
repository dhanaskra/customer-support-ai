from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, verify_password
from app.infrastructure.database.models import User


class AuthenticationService:
    """Handle user authentication."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def login(self, email: str, password: str) -> str:
        """Verify user credentials and return an access token."""

        statement = select(User).where(
            User.email == email.strip().lower()
        )
        user = self.db.scalar(statement)

        if user is None or user.password_hash is None:
            raise ValueError("Invalid email or password.")

        if not verify_password(password, user.password_hash):
            raise ValueError("Invalid email or password.")

        return create_access_token(user_id=user.id)

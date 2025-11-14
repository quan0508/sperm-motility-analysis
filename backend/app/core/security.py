from datetime import datetime, timedelta
from typing import Optional
from jose import jwt
from passlib.context import CryptContext
from ..core.config import settings

# Prefer Argon2; gracefully fall back to PBKDF2-SHA256 if Argon2 backend is unavailable
pwd_context = CryptContext(
    schemes=["argon2", "pbkdf2_sha256"],
    deprecated="auto",
)

ALGORITHM = "HS256"


def create_access_token(subject: str, expires_minutes: Optional[int] = None) -> str:
    to_encode = {"sub": subject}
    expire = datetime.utcnow() + timedelta(minutes=expires_minutes or settings.JWT_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.JWT_SECRET, algorithm=ALGORITHM)
    return encoded_jwt


def verify_password(plain_password: str, hashed_password: str) -> bool:
    # Auto-detects scheme from stored hash (argon2 or pbkdf2_sha256)
    return pwd_context.verify(plain_password, hashed_password)


def hash_password(password: str) -> str:
    # Try Argon2 first (default), fall back to PBKDF2-SHA256 if Argon2 backend is missing
    try:
        return pwd_context.hash(password)
    except Exception:
        # Explicitly select PBKDF2-SHA256 as a cross-platform fallback
        return pwd_context.hash(password, scheme="pbkdf2_sha256")

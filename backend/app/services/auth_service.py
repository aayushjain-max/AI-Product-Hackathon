import os
from datetime import datetime, timedelta
from typing import Optional
import bcrypt
from jose import JWTError, jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from dotenv import load_dotenv

from app.database import get_db
from app.models.user import User, UserRole
from app.schemas.user import UserCreate, TokenPayload

import logging

logger = logging.getLogger("nexus.auth")

load_dotenv()

DEFAULT_DEV_SECRET_KEY = "crm-super-secret-jwt-signing-key-change-in-production-2026"
KNOWN_PLACEHOLDERS = {
    DEFAULT_DEV_SECRET_KEY,
    "crm-intelligence-production-secret-key-change-in-prod",
    "change-me",
    "default-secret-key",
    "secret"
}


def get_secret_key() -> str:
    """
    Retrieves the JWT signing secret key with strict environment enforcement.
    - In production: Fails immediately if SECRET_KEY is missing or uses a known placeholder.
    - In development: Allows fallback with an explicit warning.
    """
    env = os.getenv("ENVIRONMENT", os.getenv("ENV", "development")).lower()
    is_prod = env in ["production", "prod"] or os.getenv("PRODUCTION", "").lower() in ["1", "true", "yes"]
    key = os.getenv("SECRET_KEY")

    if is_prod:
        if not key or key.strip() in KNOWN_PLACEHOLDERS:
            raise RuntimeError(
                "CRITICAL SECURITY CONFIGURATION ERROR: The 'SECRET_KEY' environment variable MUST be set "
                "to a strong, unpredictable value in production. Running with a missing or default secret key is strictly prohibited."
            )
        return key.strip()

    if not key or key.strip() in KNOWN_PLACEHOLDERS:
        logger.warning(
            "[SECURITY_WARNING] Running in development mode with default SECRET_KEY fallback. Set SECRET_KEY in production."
        )
        return DEFAULT_DEV_SECRET_KEY

    return key.strip()


SECRET_KEY = get_secret_key()
ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    if not plain_password or not hashed_password:
        return False
    try:
        if bcrypt.checkpw(plain_password.encode("utf-8")[:72], hashed_password.encode("utf-8")):
            return True
    except Exception:
        pass

    try:
        from passlib.hash import bcrypt as passlib_bcrypt
        return passlib_bcrypt.verify(plain_password, hashed_password)
    except Exception:
        return False


def get_password_hash(password: str) -> str:
    # bcrypt max password length is 72 bytes
    pwd_bytes = password.encode("utf-8")[:72]
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(pwd_bytes, salt).decode("utf-8")



def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def get_user_by_email(db: Session, email: str) -> Optional[User]:
    return db.query(User).filter(User.email == email).first()


def authenticate_user(db: Session, email: str, password: str) -> Optional[User]:
    user = get_user_by_email(db, email=email)
    if not user:
        return None
    if not verify_password(password, user.hashed_password):
        return None
    return user


def create_user(db: Session, user_in: UserCreate, role: Optional[UserRole] = None) -> User:
    if len(user_in.password) < 8:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must be at least 8 characters long"
        )
    hashed_pwd = get_password_hash(user_in.password)
    assigned_role = role or getattr(user_in, "role", None) or UserRole.SALES_REP
    db_user = User(
        email=user_in.email,
        hashed_password=hashed_pwd,
        full_name=user_in.full_name,
        role=assigned_role,
        is_active=user_in.is_active if user_in.is_active is not None else True
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user



def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    user = get_user_by_email(db, email=email)
    if user is None:
        raise credentials_exception
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Inactive user"
        )
    return user


def get_current_admin(
    current_user: User = Depends(get_current_user)
) -> User:
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The user doesn't have enough privileges"
        )
    return current_user

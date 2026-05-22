import sqlite3
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends, Header, status
from app.database import get_db
from app.auth import hash_password, verify_password, create_session, get_session_user, delete_session
from app.models import UserSignup, UserLogin

router = APIRouter(prefix="/api/auth", tags=["auth"])

def get_current_user(authorization: Optional[str] = Header(None)) -> int:
    """Dependency to validate the session token and retrieve the user ID."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization token is required"
        )
    token = authorization.split(" ")[1]
    user_id = get_session_user(token)
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session token"
        )
    return user_id


@router.post("/signup")
def signup(payload: UserSignup):
    """Registers a new user and hashes their password."""
    username = payload.username.strip()
    pwd_hash, salt = hash_password(payload.password)
    
    with get_db() as conn:
        try:
            conn.execute(
                "INSERT INTO users (username, password_hash, salt) VALUES (?, ?, ?)",
                (username, pwd_hash, salt)
            )
        except sqlite3.IntegrityError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username is already taken"
            )
            
    return {"message": "User registered successfully"}

@router.post("/login")
def login(payload: UserLogin):
    """Authenticates the user and returns a session token."""
    username = payload.username.strip()
    
    with get_db() as conn:
        row = conn.execute(
            "SELECT id, password_hash, salt FROM users WHERE username = ?",
            (username,)
        ).fetchone()
        
    if not row or not verify_password(payload.password, row["password_hash"], row["salt"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password"
        )
        
    user_id = row["id"]
    token = create_session(user_id)
    return {"token": token, "username": username}

@router.post("/logout")
def logout(authorization: Optional[str] = Header(None)):
    """Logs the user out by deleting their session token."""
    if authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ")[1]
        delete_session(token)
    return {"message": "Logged out successfully"}

@router.get("/me")
def me(user_id: int = Depends(get_current_user)):
    """Verifies that the current session is valid and returns user details."""
    with get_db() as conn:
        row = conn.execute("SELECT id, username, created_at FROM users WHERE id = ?", (user_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return {"id": row["id"], "username": row["username"], "created_at": row["created_at"]}

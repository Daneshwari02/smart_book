import hashlib
import secrets
from datetime import datetime, timedelta
from app.database import get_db

SALT_SIZE = 16
HASH_ITERATIONS = 100000

def hash_password(password: str) -> tuple[str, str]:
    """Generates a salt and returns (password_hash, salt) in hex format."""
    salt = secrets.token_hex(SALT_SIZE)
    pwd_hash = hashlib.pbkdf2_hmac(
        'sha256',
        password.encode('utf-8'),
        salt.encode('utf-8'),
        HASH_ITERATIONS
    ).hex()
    return pwd_hash, salt

def verify_password(password: str, password_hash: str, salt: str) -> bool:
    """Verifies a password against its hash and salt."""
    pwd_hash = hashlib.pbkdf2_hmac(
        'sha256',
        password.encode('utf-8'),
        salt.encode('utf-8'),
        HASH_ITERATIONS
    ).hex()
    return pwd_hash == password_hash

def create_session(user_id: int) -> str:
    """Creates a secure session token valid for 7 days and stores it in the database."""
    token = secrets.token_hex(32)
    # Use UTC isoformat
    expires_at = (datetime.utcnow() + timedelta(days=7)).isoformat()
    with get_db() as conn:
        conn.execute(
            "INSERT INTO sessions (token, user_id, expires_at) VALUES (?, ?, ?)",
            (token, user_id, expires_at)
        )
    return token

def get_session_user(token: str) -> int | None:
    """Retrieves user_id if session token is valid and not expired, otherwise returns None."""
    if not token:
        return None
    now = datetime.utcnow().isoformat()
    with get_db() as conn:
        row = conn.execute(
            "SELECT user_id FROM sessions WHERE token = ? AND expires_at > ?",
            (token, now)
        ).fetchone()
        if row:
            return row["user_id"]
    return None

def delete_session(token: str):
    """Invalidates/deletes a session token from the database."""
    if not token:
        return
    with get_db() as conn:
        conn.execute("DELETE FROM sessions WHERE token = ?", (token,))

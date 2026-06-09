# api/middleware/auth.py
import os
import hmac
from fastapi import Security, HTTPException, status
from fastapi.security.api_key import APIKeyHeader

API_KEY_HEADER = APIKeyHeader(name="X-API-Key", auto_error=False)

def verify_api_key(api_key: str = Security(API_KEY_HEADER)):
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, 
            detail="API key missing. Next.js backend must provide X-API-Key header."
        )
    
    # In production, this matches the secret in your Next.js environment variables
    expected_key = os.getenv("SECRET_API_KEY", "mku-dev-secret-key")
    
    # Constant-time comparison prevents timing attacks
    if not hmac.compare_digest(api_key.encode(), expected_key.encode()):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, 
            detail="Invalid API key"
        )
    return api_key


def verify_admin_role(api_key: str = Security(API_KEY_HEADER)) -> str:
    """Verify the API key and return an admin user identifier.

    This is a lightweight role check suitable for small deployments. In
    production replace with a proper RBAC system (OIDC, IAM, or similar).
    """
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API key missing. Admin endpoints require X-API-Key.",
        )

    # Prefer DB-backed admin lookup to allow multiple admin keys and rotation
    try:
        # Import here to avoid module import cycles at package import time
        from mku_agents.tools.shared_tools import _connect_db

        with _connect_db() as conn:
            cursor = conn.execute("SELECT admin_user_id FROM admin_users WHERE api_key = %s", (api_key,))
            row = cursor.fetchone()
            if row:
                return row[0]
    except Exception:
        # If DB not reachable or table missing, fall back to env-configured key
        pass

    expected_key = os.getenv("SECRET_API_KEY", "mku-dev-secret-key")
    if not hmac.compare_digest(api_key.encode(), expected_key.encode()):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid admin API key",
        )

    return os.getenv("ADMIN_USER_ID", "admin")
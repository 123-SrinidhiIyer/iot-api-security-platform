import os
import time
import jwt

# In production this MUST come from an environment variable, not source
# control. Falls back to a dev-only default so the project still runs
# out of the box for coursework/demo purposes.
SECRET_KEY = os.environ.get("GATEWAY_JWT_SECRET", "dev-only-change-me")
ALGORITHM = "HS256"
TOKEN_TTL_SECONDS = 3600  # 1 hour


def issue_token(device_id):
    """
    Called after a device authenticates once with its API key.
    Returns a short-lived JWT the device can use for subsequent requests
    instead of sending its API key on every call.
    """

    payload = {
        "device_id": device_id,
        "iat": int(time.time()),
        "exp": int(time.time()) + TOKEN_TTL_SECONDS,
    }

    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def verify_token(token):
    """
    Returns the device_id encoded in the token if it is valid and not
    expired, otherwise returns None.
    """

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload.get("device_id")
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None

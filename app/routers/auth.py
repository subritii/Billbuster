"""
Authentication routes:
  POST /auth/register
  POST /auth/login
  POST /auth/plaid/link
  POST /auth/plaid/exchange
  GET  /auth/gmail
  GET  /auth/gmail/callback
"""
from __future__ import annotations

from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.middleware.auth import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from db.schema import UserModel
from db.session import get_db_session
from shared.config import get_settings

router = APIRouter(prefix="/auth", tags=["auth"])

# Temporary in-memory store for PKCE code verifiers (keyed by user_id)
_oauth_verifiers: dict[str, str] = {}


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class RegisterRequest(BaseModel):
    email: EmailStr
    password: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class PlaidExchangeRequest(BaseModel):
    public_token: str


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(body: RegisterRequest, db: AsyncSession = Depends(get_db_session)):
    existing = await db.execute(select(UserModel).where(UserModel.email == body.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email already registered")

    user = UserModel(
        id=str(uuid4()),
        email=body.email,
        hashed_password=hash_password(body.password),
    )
    db.add(user)
    await db.commit()
    return TokenResponse(access_token=create_access_token(user.id))


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest, db: AsyncSession = Depends(get_db_session)):
    result = await db.execute(select(UserModel).where(UserModel.email == body.email))
    user = result.scalar_one_or_none()
    if user is None or not verify_password(body.password, user.hashed_password or ""):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    return TokenResponse(access_token=create_access_token(user.id))


@router.get("/status")
async def connection_status(current_user: UserModel = Depends(get_current_user)):
    """Return which third-party accounts the current user has connected."""
    return {
        "plaid_connected": current_user.plaid_access_token is not None,
        "gmail_connected": current_user.gmail_credentials_json is not None,
    }


@router.post("/plaid/link")
async def plaid_link(current_user: UserModel = Depends(get_current_user)):
    """Generate a Plaid Link token for the frontend OAuth flow."""
    from agents.ingestion.plaid_client import create_link_token

    link_token = create_link_token(current_user.id)
    return {"link_token": link_token}


@router.post("/plaid/exchange")
async def plaid_exchange(
    body: PlaidExchangeRequest,
    background_tasks: BackgroundTasks,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Exchange a Plaid public token for a permanent access token and store it."""
    from agents.ingestion.plaid_client import exchange_public_token
    from app.routers.ingestion import _run_ingestion

    access_token = exchange_public_token(body.public_token)
    current_user.plaid_access_token = access_token
    await db.commit()

    # Auto-trigger ingestion in the background
    background_tasks.add_task(
        _run_ingestion,
        user_id=current_user.id,
        plaid_access_token=access_token,
        gmail_credentials_json=current_user.gmail_credentials_json or "{}",
    )

    return {"status": "connected"}


@router.get("/gmail")
async def gmail_auth(
    token: str,  # JWT passed as query param — needed because browser can't send headers on redirect
    db: AsyncSession = Depends(get_db_session),
):
    """Initiate Gmail OAuth2 flow — redirect to Google's consent screen.
    Accepts JWT as ?token= query param since this is a browser redirect."""
    import os
    from google_auth_oauthlib.flow import Flow
    from app.middleware.auth import ALGORITHM
    from jose import JWTError, jwt

    os.environ["OAUTHLIB_INSECURE_TRANSPORT"] = "1"

    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM])
        user_id: str = payload.get("sub")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

    result = await db.execute(select(UserModel).where(UserModel.id == user_id))
    if result.scalar_one_or_none() is None:
        raise HTTPException(status_code=404, detail="User not found")

    flow = Flow.from_client_config(
        client_config={
            "web": {
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "redirect_uris": [settings.google_redirect_uri],
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
            }
        },
        scopes=["https://www.googleapis.com/auth/gmail.readonly"],
    )
    flow.redirect_uri = settings.google_redirect_uri

    # Generate PKCE code verifier + challenge manually
    import hashlib, base64, secrets
    code_verifier = secrets.token_urlsafe(96)
    code_challenge = base64.urlsafe_b64encode(
        hashlib.sha256(code_verifier.encode()).digest()
    ).rstrip(b"=").decode()
    _oauth_verifiers[user_id] = code_verifier

    authorization_url, state = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
        state=user_id,
        code_challenge=code_challenge,
        code_challenge_method="S256",
    )
    return RedirectResponse(authorization_url)


@router.get("/gmail/callback")
async def gmail_callback(
    code: str,
    state: str,  # user_id
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db_session),
):
    """Handle Gmail OAuth2 callback, store credentials."""
    import os
    import json
    from google_auth_oauthlib.flow import Flow

    # Required for localhost HTTP (non-HTTPS) development
    os.environ["OAUTHLIB_INSECURE_TRANSPORT"] = "1"

    settings = get_settings()
    flow = Flow.from_client_config(
        client_config={
            "web": {
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "redirect_uris": [settings.google_redirect_uri],
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
            }
        },
        scopes=["https://www.googleapis.com/auth/gmail.readonly"],
        state=state,
    )
    flow.redirect_uri = settings.google_redirect_uri
    code_verifier = _oauth_verifiers.pop(state, None)
    flow.fetch_token(code=code, code_verifier=code_verifier)

    creds = flow.credentials
    creds_data = {
        "token": creds.token,
        "refresh_token": creds.refresh_token,
        "token_uri": creds.token_uri,
        "client_id": creds.client_id,
        "client_secret": creds.client_secret,
        "scopes": list(creds.scopes) if creds.scopes else [],
    }

    result = await db.execute(select(UserModel).where(UserModel.id == state))
    user = result.scalar_one_or_none()
    if user:
        user.gmail_credentials_json = json.dumps(creds_data)
        await db.commit()

        # Auto-trigger ingestion in the background if Plaid is also connected
        if user.plaid_access_token:
            from app.routers.ingestion import _run_ingestion
            background_tasks.add_task(
                _run_ingestion,
                user_id=user.id,
                plaid_access_token=user.plaid_access_token,
                gmail_credentials_json=json.dumps(creds_data),
            )

    return RedirectResponse(f"{settings.frontend_url}/settings?gmail=connected", status_code=302)

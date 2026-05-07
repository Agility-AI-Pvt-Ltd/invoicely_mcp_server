"""OAuth authorization server backed by invoice-app code verification."""

from __future__ import annotations

from dataclasses import dataclass
from html import escape
import secrets
import time
from urllib.parse import urlencode

import httpx
from mcp.server.auth.provider import (
    AccessToken,
    AuthorizationCode,
    AuthorizationParams,
    OAuthAuthorizationServerProvider,
    RefreshToken,
    TokenError,
    construct_redirect_uri,
)
from mcp.shared.auth import OAuthClientInformationFull, OAuthToken
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, RedirectResponse, Response


@dataclass(frozen=True)
class VerifiedCodeIdentity:
    """Identity returned by the invoice app after code verification."""

    subject: str
    email: str | None


@dataclass(frozen=True)
class PendingAuthorization:
    """Authorization request waiting for a verification code."""

    client_id: str
    params: AuthorizationParams
    expires_at: float


class InvoicelyAuthorizationCode(AuthorizationCode):
    """Authorization code tied to a verified invoice-app identity."""

    user_id: str
    email: str | None


class InvoicelyRefreshToken(RefreshToken):
    """Refresh token tied to a verified invoice-app identity."""

    user_id: str
    email: str | None


class InvoicelyAccessToken(AccessToken):
    """Access token tied to a verified invoice-app identity."""

    user_id: str
    email: str | None


class InvoiceVerificationClient:
    """Small HTTP client for invoice-app code verification."""

    def __init__(self, verify_code_url: str | None) -> None:
        self._verify_code_url = verify_code_url.rstrip("/") if verify_code_url else None

    @property
    def is_configured(self) -> bool:
        return bool(self._verify_code_url)

    async def verify_code(self, code: str) -> VerifiedCodeIdentity | None:
        if not self._verify_code_url:
            return None

        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(self._verify_code_url, json={"code": code})

        if response.status_code == 401:
            return None

        response.raise_for_status()
        payload = response.json()
        if payload.get("valid") is not True:
            return None

        subject = payload.get("subject")
        email = payload.get("email")
        if not isinstance(subject, str) or not subject:
            return None
        if email is not None and not isinstance(email, str):
            return None

        return VerifiedCodeIdentity(subject=subject, email=email)


class InvoicelyOAuthProvider(
    OAuthAuthorizationServerProvider[
        InvoicelyAuthorizationCode,
        InvoicelyRefreshToken,
        InvoicelyAccessToken,
    ]
):
    """OAuth provider that asks the user for a verification code."""

    def __init__(
        self,
        *,
        issuer_url: str,
        resource_url: str,
        verification_client: InvoiceVerificationClient,
        required_scopes: tuple[str, ...],
        invoice_app_url: str | None = None,
        authorization_ttl_seconds: int = 600,
        access_token_ttl_seconds: int = 3600,
        refresh_token_ttl_seconds: int = 60 * 60 * 24 * 30,
    ) -> None:
        self.issuer_url = issuer_url.rstrip("/")
        self.resource_url = resource_url.rstrip("/")
        self.invoice_app_url = invoice_app_url.rstrip("/") if invoice_app_url else None
        self.verification_client = verification_client
        self.required_scopes = required_scopes
        self.authorization_ttl_seconds = authorization_ttl_seconds
        self.access_token_ttl_seconds = access_token_ttl_seconds
        self.refresh_token_ttl_seconds = refresh_token_ttl_seconds
        self._clients: dict[str, OAuthClientInformationFull] = {}
        self._pending_authorizations: dict[str, PendingAuthorization] = {}
        self._authorization_codes: dict[str, InvoicelyAuthorizationCode] = {}
        self._refresh_tokens: dict[str, InvoicelyRefreshToken] = {}
        self._access_tokens: dict[str, InvoicelyAccessToken] = {}

    async def get_client(self, client_id: str) -> OAuthClientInformationFull | None:
        return self._clients.get(client_id)

    async def register_client(self, client_info: OAuthClientInformationFull) -> None:
        if client_info.client_id:
            self._clients[client_info.client_id] = client_info

    async def authorize(
        self,
        client: OAuthClientInformationFull,
        params: AuthorizationParams,
    ) -> str:
        self._cleanup_expired()
        request_id = secrets.token_urlsafe(32)
        self._pending_authorizations[request_id] = PendingAuthorization(
            client_id=str(client.client_id),
            params=params,
            expires_at=time.time() + self.authorization_ttl_seconds,
        )
        return f"{self.issuer_url}/oauth/login?{urlencode({'request_id': request_id})}"

    async def load_authorization_code(
        self,
        client: OAuthClientInformationFull,
        authorization_code: str,
    ) -> InvoicelyAuthorizationCode | None:
        self._cleanup_expired()
        return self._authorization_codes.get(authorization_code)

    async def exchange_authorization_code(
        self,
        client: OAuthClientInformationFull,
        authorization_code: InvoicelyAuthorizationCode,
    ) -> OAuthToken:
        self._authorization_codes.pop(authorization_code.code, None)
        access_token = self._create_access_token(
            client_id=str(client.client_id),
            scopes=authorization_code.scopes,
            user_id=authorization_code.user_id,
            email=authorization_code.email,
            resource=authorization_code.resource,
        )
        refresh_token = self._create_refresh_token(
            client_id=str(client.client_id),
            scopes=authorization_code.scopes,
            user_id=authorization_code.user_id,
            email=authorization_code.email,
        )
        return OAuthToken(
            access_token=access_token.token,
            expires_in=self.access_token_ttl_seconds,
            scope=" ".join(access_token.scopes),
            refresh_token=refresh_token.token,
        )

    async def load_refresh_token(
        self,
        client: OAuthClientInformationFull,
        refresh_token: str,
    ) -> InvoicelyRefreshToken | None:
        self._cleanup_expired()
        return self._refresh_tokens.get(refresh_token)

    async def exchange_refresh_token(
        self,
        client: OAuthClientInformationFull,
        refresh_token: InvoicelyRefreshToken,
        scopes: list[str],
    ) -> OAuthToken:
        if any(scope not in refresh_token.scopes for scope in scopes):
            raise TokenError("invalid_scope", "Requested scope was not granted")

        self._refresh_tokens.pop(refresh_token.token, None)
        access_token = self._create_access_token(
            client_id=str(client.client_id),
            scopes=scopes,
            user_id=refresh_token.user_id,
            email=refresh_token.email,
            resource=self.resource_url,
        )
        new_refresh_token = self._create_refresh_token(
            client_id=str(client.client_id),
            scopes=scopes,
            user_id=refresh_token.user_id,
            email=refresh_token.email,
        )
        return OAuthToken(
            access_token=access_token.token,
            expires_in=self.access_token_ttl_seconds,
            scope=" ".join(access_token.scopes),
            refresh_token=new_refresh_token.token,
        )

    async def load_access_token(self, token: str) -> InvoicelyAccessToken | None:
        self._cleanup_expired()
        return self._access_tokens.get(token)

    async def revoke_token(
        self,
        token: InvoicelyAccessToken | InvoicelyRefreshToken,
    ) -> None:
        self._access_tokens.pop(token.token, None)
        self._refresh_tokens.pop(token.token, None)

    async def login_page(self, request: Request) -> Response:
        request_id = request.query_params.get("request_id", "")
        error = request.query_params.get("error")
        return self._render_code_page(request_id=request_id, error=error)

    async def complete_login(self, request: Request) -> Response:
        form = await request.form()
        request_id = str(form.get("request_id") or "")
        code = str(form.get("code") or "").strip()
        pending = self._pending_authorizations.get(request_id)

        if pending is None or pending.expires_at < time.time():
            return self._render_code_page(
                request_id=request_id,
                error="This Claude connection request expired. Please start Connect again.",
            )

        if not self.verification_client.is_configured:
            return self._render_code_page(
                request_id=request_id,
                error="Invoice code verification is not configured on the MCP server.",
            )

        try:
            identity = await self.verification_client.verify_code(code)
        except Exception:
            return self._render_code_page(
                request_id=request_id,
                error="Could not verify the code with the invoice backend. Please try again.",
            )

        if identity is None:
            return self._render_code_page(
                request_id=request_id,
                error="That code was not accepted by the invoice backend.",
            )

        self._pending_authorizations.pop(request_id, None)
        auth_code = secrets.token_urlsafe(32)
        scopes = pending.params.scopes or list(self.required_scopes)
        resource = (pending.params.resource or self.resource_url).rstrip("/")
        self._authorization_codes[auth_code] = InvoicelyAuthorizationCode(
            code=auth_code,
            scopes=scopes,
            expires_at=time.time() + self.authorization_ttl_seconds,
            client_id=pending.client_id,
            code_challenge=pending.params.code_challenge,
            redirect_uri=pending.params.redirect_uri,
            redirect_uri_provided_explicitly=pending.params.redirect_uri_provided_explicitly,
            resource=resource,
            user_id=identity.subject,
            email=identity.email,
        )
        redirect_url = construct_redirect_uri(
            str(pending.params.redirect_uri),
            code=auth_code,
            state=pending.params.state,
        )
        return RedirectResponse(redirect_url, status_code=302)

    async def introspect(self, request: Request) -> Response:
        form = await request.form()
        token = str(form.get("token") or "")
        access_token = await self.load_access_token(token)
        if access_token is None:
            return JSONResponse({"active": False})

        return JSONResponse(
            {
                "active": True,
                "aud": access_token.resource or self.resource_url,
                "scope": " ".join(access_token.scopes),
                "client_id": access_token.client_id,
                "sub": access_token.user_id,
                "email": access_token.email,
                "exp": access_token.expires_at,
            }
        )

    def _create_access_token(
        self,
        *,
        client_id: str,
        scopes: list[str],
        user_id: str,
        email: str | None,
        resource: str | None,
    ) -> InvoicelyAccessToken:
        token = secrets.token_urlsafe(48)
        access_token = InvoicelyAccessToken(
            token=token,
            client_id=client_id,
            scopes=scopes,
            expires_at=int(time.time() + self.access_token_ttl_seconds),
            resource=(resource or self.resource_url).rstrip("/"),
            user_id=user_id,
            email=email,
        )
        self._access_tokens[token] = access_token
        return access_token

    def _create_refresh_token(
        self,
        *,
        client_id: str,
        scopes: list[str],
        user_id: str,
        email: str | None,
    ) -> InvoicelyRefreshToken:
        token = secrets.token_urlsafe(48)
        refresh_token = InvoicelyRefreshToken(
            token=token,
            client_id=client_id,
            scopes=scopes,
            expires_at=int(time.time() + self.refresh_token_ttl_seconds),
            user_id=user_id,
            email=email,
        )
        self._refresh_tokens[token] = refresh_token
        return refresh_token

    def _cleanup_expired(self) -> None:
        now = time.time()
        self._pending_authorizations = {
            key: value
            for key, value in self._pending_authorizations.items()
            if value.expires_at > now
        }
        self._authorization_codes = {
            key: value
            for key, value in self._authorization_codes.items()
            if value.expires_at > now
        }
        self._access_tokens = {
            key: value
            for key, value in self._access_tokens.items()
            if value.expires_at is None or value.expires_at > now
        }
        self._refresh_tokens = {
            key: value
            for key, value in self._refresh_tokens.items()
            if value.expires_at is None or value.expires_at > now
        }

    def _render_code_page(self, *, request_id: str, error: str | None = None) -> HTMLResponse:
        escaped_request_id = escape(request_id, quote=True)
        escaped_error = escape(error) if error else ""
        invoice_link = (
            f'<a href="{escape(self.invoice_app_url)}" target="_blank" rel="noreferrer">'
            "Open Invoicely"
            "</a>"
            if self.invoice_app_url
            else ""
        )
        error_html = f'<div class="error">{escaped_error}</div>' if escaped_error else ""
        return HTMLResponse(
            f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Connect Invoicely to Claude</title>
  <style>
    :root {{
      color-scheme: light;
      --ink: #171717;
      --muted: #6b665f;
      --line: #ded8ce;
      --panel: #fffdf8;
      --accent: #0f766e;
      --accent-dark: #115e59;
      --danger: #b42318;
      --wash: #f5efe3;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      min-height: 100vh;
      display: grid;
      place-items: center;
      background:
        linear-gradient(120deg, rgba(15, 118, 110, 0.16), transparent 42%),
        linear-gradient(220deg, rgba(212, 175, 55, 0.18), transparent 38%),
        var(--wash);
      color: var(--ink);
      font-family:
        ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      padding: 24px;
    }}
    main {{
      width: min(100%, 440px);
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      box-shadow: 0 22px 60px rgba(23, 23, 23, 0.12);
      padding: 32px;
    }}
    h1 {{
      font-size: 28px;
      line-height: 1.1;
      margin: 0 0 8px;
    }}
    p {{
      color: var(--muted);
      margin: 0 0 24px;
      line-height: 1.5;
    }}
    label {{
      display: block;
      font-size: 12px;
      font-weight: 700;
      letter-spacing: 0.12em;
      text-transform: uppercase;
      color: var(--muted);
      margin: 18px 0 8px;
    }}
    input {{
      width: 100%;
      border: 1px solid var(--line);
      border-radius: 6px;
      background: white;
      color: var(--ink);
      font: inherit;
      padding: 12px 14px;
    }}
    input:focus {{
      outline: 3px solid rgba(15, 118, 110, 0.18);
      border-color: var(--accent);
    }}
    button {{
      width: 100%;
      margin-top: 22px;
      border: 0;
      border-radius: 6px;
      background: var(--accent);
      color: white;
      font: inherit;
      font-weight: 700;
      padding: 13px 16px;
      cursor: pointer;
    }}
    button:hover {{ background: var(--accent-dark); }}
    .error {{
      border: 1px solid rgba(180, 35, 24, 0.28);
      background: rgba(180, 35, 24, 0.08);
      color: var(--danger);
      border-radius: 6px;
      padding: 11px 12px;
      margin-bottom: 18px;
      line-height: 1.4;
    }}
    .footer {{
      margin-top: 18px;
      font-size: 14px;
    }}
    a {{ color: var(--accent-dark); font-weight: 700; }}
  </style>
</head>
<body>
  <main>
    <h1>Connect Invoicely to Claude</h1>
    <p>Generate a code from the Invoicely website, then paste it here.</p>
    {error_html}
    <form method="post" action="/oauth/login">
      <input type="hidden" name="request_id" value="{escaped_request_id}">
      <label for="code">Verification Code</label>
      <input id="code" name="code" type="text" placeholder="12345" required autofocus>
      <button type="submit">Verify and continue</button>
    </form>
    <div class="footer">{invoice_link}</div>
  </main>
</body>
</html>"""
        )

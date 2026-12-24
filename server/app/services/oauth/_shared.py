"""Provider-agnostic OAuth helpers shared by Google and GitHub integrations."""

import hashlib
from urllib.parse import urlencode

import httpx
from fastapi.responses import HTMLResponse
from itsdangerous import URLSafeTimedSerializer

from app.core.script_json import script_json


def create_oauth_state_serializer(secret: str, salt: str) -> URLSafeTimedSerializer:
    """Build a timed serializer for OAuth ``state`` tokens using the given salt."""
    return URLSafeTimedSerializer(secret, salt=salt)


def format_oauth_error(error: Exception, provider: str = "Google") -> str:
    if isinstance(error, httpx.HTTPStatusError):
        try:
            data = error.response.json()
            desc = data.get("error_description") or data.get("error") or str(error)
            return f"{provider} HTTP {error.response.status_code}: {desc}"
        except Exception:
            return f"{provider} HTTP {error.response.status_code}: {error.response.text[:100]}"
    elif isinstance(error, httpx.HTTPError):
        return f"Network error connecting to {provider}: {error}"
    return str(error) or error.__class__.__name__


def integration_account_id(identifier: str) -> str:
    """Stable id for a connected integration account."""
    return hashlib.sha256(identifier.lower().strip().encode()).hexdigest()


def oauth_callback_html(frontend_url: str, feature: str, error_reason: str | None = None) -> HTMLResponse:
    """HTML close-and-redirect snippet used by OAuth callback routes. ``error_reason`` is plain text."""
    result = urlencode({feature: "error", "reason": error_reason} if error_reason else {feature: "connected"})
    payload = {
        "type": "STRIDE_OAUTH_CALLBACK",
        "feature": feature,
        "status": "error" if error_reason else "success",
        "error": error_reason or "",
    }
    html = f"""<!DOCTYPE html>
<html>
<head><title>Stride Authentication</title></head>
<body>
<script>
  try {{
    var payload = {script_json(payload)};
    var targetOrigin = {script_json(frontend_url)};
    if (window.opener) {{
      try {{
        window.opener.postMessage(payload, targetOrigin);
      }} catch (err) {{}}
    }}
    if (window.BroadcastChannel) {{
      try {{
        var bc = new BroadcastChannel("stride_oauth");
        bc.postMessage(payload);
        bc.close();
      }} catch (err) {{}}
    }}
    try {{
      localStorage.setItem("stride_oauth_event", JSON.stringify({{ payload: payload, t: Date.now() }}));
    }} catch (err) {{}}
  }} catch (e) {{}}
  window.close();
  setTimeout(function() {{
    window.location.href = {script_json(f"{frontend_url}/app/setting?{result}")};
  }}, 800);
</script>
</body>
</html>"""
    return HTMLResponse(html)


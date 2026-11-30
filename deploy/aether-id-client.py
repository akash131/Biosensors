#!/usr/bin/env python3
"""Register this product's Aether ID client (idempotent, never deletes) and write .aether-id.env (mode 600).
Usage: deploy/aether-id-client.py <client-id> <ui-port>. Reads the Aether ID admin login from the console runtime.
Secrets are written only to .aether-id.env and never printed."""
import json, os, secrets, sys, urllib.error, urllib.parse, urllib.request
from pathlib import Path

BASE = os.environ.get("AETHER_ID_BASE", "http://127.0.0.1:8998")
ADMIN = Path(os.environ.get("AETHER_ID_ADMIN_ENV", "/mnt/nvme4t6/aether/console/runtime/aether-id/admin.env"))
ROOT = Path(__file__).resolve().parents[1]
cid, port = sys.argv[1], int(sys.argv[2])
out = Path(os.environ.get("AETHER_ID_ENV_OUT", str(ROOT / ".aether-id.env")))

def call(method, path, body=None, token=None, form=False):
    data, headers = None, {}
    if body is not None:
        data = urllib.parse.urlencode(body).encode() if form else json.dumps(body).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded" if form else "application/json"
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(BASE + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        return e.code, None

env = dict(l.strip().split("=", 1) for l in ADMIN.read_text().splitlines() if "=" in l)
st, tok = call("POST", "/realms/master/protocol/openid-connect/token", {"grant_type": "password", "client_id": "admin-cli",
               "username": env["KC_BOOTSTRAP_ADMIN_USERNAME"], "password": env["KC_BOOTSTRAP_ADMIN_PASSWORD"]}, form=True)
assert st == 200, f"Aether ID admin sign-in failed: HTTP {st}"
T = tok["access_token"]
saved = dict(l.strip().split("=", 1) for l in out.read_text().splitlines() if "=" in l) if out.exists() else {}
uris = [f"http://localhost:{port}/*", f"http://127.0.0.1:{port}/*"]
st, found = call("GET", "/admin/realms/aether/clients?clientId=" + urllib.parse.quote(cid), token=T)
if not found:
    secret = saved.get("AETHER_ID_CLIENT_SECRET") or secrets.token_urlsafe(32)
    st, _ = call("POST", "/admin/realms/aether/clients", {"clientId": cid, "enabled": True, "protocol": "openid-connect",
                 "publicClient": False, "secret": secret, "standardFlowEnabled": True, "directAccessGrantsEnabled": False,
                 "redirectUris": uris, "webOrigins": ["+"], "attributes": {"pkce.code.challenge.method": "S256",
                 "post.logout.redirect.uris": "+"}}, token=T)
    assert st in (201, 204), f"client create failed: HTTP {st}"
    print("client created:", cid)
else:
    internal = found[0]["id"]
    st, sec = call("GET", f"/admin/realms/aether/clients/{internal}/client-secret", token=T)
    secret = sec["value"]
    print("client exists:", cid)
    # additive: make sure the current gate port is an allowed redirect (ports can be reassigned); never removes one
    st, full = call("GET", f"/admin/realms/aether/clients/{internal}", token=T)
    missing = [u for u in uris if u not in (full.get("redirectUris") or [])]
    if missing:
        full["redirectUris"] = (full.get("redirectUris") or []) + missing
        st, _ = call("PUT", f"/admin/realms/aether/clients/{internal}", full, token=T)
        assert st in (200, 204), f"client update failed: HTTP {st}"
        print("redirect URIs added:", missing)
out.write_text(f"AETHER_ID_ISSUER={BASE}/realms/aether\nAETHER_ID_CLIENT_ID={cid}\nAETHER_ID_CLIENT_SECRET={secret}\n")
os.chmod(out, 0o600)
print("wrote", out)

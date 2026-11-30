# Aether gate adapter for owner APIs that use server-configured bearer credentials (no OIDC yet):
# the verified Aether identity's organization selects that organization's credential from a mode-600 JSON file
# {"<org uuid>": "<token>", "*": "<token for other orgs, optional>"}. Config: BEARER_MAP_FILE.
import json as _json, os as _os
_MAP = _json.load(open(_os.environ['BEARER_MAP_FILE']))


async def upstream_headers(ident, http):
    tok = _MAP.get(ident.get('o')) or _MAP.get('*')
    h = {'Authorization': 'Bearer ' + tok} if tok else {}
    if _os.environ.get('TENANT_HEADER'):  # owner demo APIs that take the tenant from a header: the gate sets it, never the browser
        h[_os.environ['TENANT_HEADER']] = ident.get('o', '')
    return h

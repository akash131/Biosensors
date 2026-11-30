# Aether gate adapter: turns the verified console / Aether ID identity into the bearer token the owner's API
# already verifies (RS256, issuer + audience + exp). The private key stays in the product runtime (mode 600).
# Config (env): JWT_KEY_FILE, JWT_ISS, JWT_AUD, JWT_TENANT_CLAIM (default tenant_id), JWT_SUB (user|email),
# JWT_ADMIN_EMAILS (comma list), JWT_ADMIN_ROLES / JWT_DEFAULT_ROLES (comma lists), JWT_EXTRA (json claims).
import json as _json, os as _os, time as _time
import jwt as _jwt

_KEY = open(_os.environ['JWT_KEY_FILE']).read()
_ADMINS = {x.strip().lower() for x in _os.environ.get('JWT_ADMIN_EMAILS', '').split(',') if x.strip()}
_cache = {}


async def upstream_headers(ident, http):
    k = (ident.get('u'), ident.get('o'))
    hit = _cache.get(k)
    if hit and hit[1] > _time.time() + 60:
        return {'Authorization': 'Bearer ' + hit[0]}
    admin = (ident.get('e') or '').lower() in _ADMINS
    roles = [r for r in _os.environ.get('JWT_ADMIN_ROLES' if admin else 'JWT_DEFAULT_ROLES', 'admin' if admin else 'viewer').split(',') if r]
    now = int(_time.time())
    claims = {'iss': _os.environ['JWT_ISS'], 'aud': _os.environ['JWT_AUD'], 'iat': now, 'nbf': now - 5, 'exp': now + 3600,
              'sub': ident.get('e') if _os.environ.get('JWT_SUB') == 'email' and ident.get('e') else ident.get('u'),
              _os.environ.get('JWT_TENANT_CLAIM', 'tenant_id'): ident.get('o'), 'roles': roles,
              'email': ident.get('e', ''), 'name': ident.get('n', '')}
    claims.update(_json.loads(_os.environ.get('JWT_EXTRA', '{}')))
    tok = _jwt.encode(claims, _KEY, algorithm='RS256')
    _cache[k] = (tok, now + 3600)
    return {'Authorization': 'Bearer ' + tok}

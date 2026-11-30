#!/usr/bin/env python3
"""Aether gate: runs in front of an owner application so it opens from Aether Console with one sign-in.

The owner's own pages and services stay as they are. The gate only adds:
  * console hand-off (X-Aether-* headers, HMAC-SHA256, 300 s window) and Aether ID OIDC (code + PKCE S256 + state + nonce)
  * prefix awareness (/apps/<slug>/...): HTML links, fetch/XHR/WebSocket calls and redirects stay under the prefix
  * /healthz, /readyz, an audit trail of every change, usage metering to the console
  * the AI layer: local model drafts answers from the product's live data, a person approves or rejects each draft
Config comes from environment variables (see README.md). Secrets are read from files outside git.
"""
import asyncio, base64, hashlib, hmac, json, mimetypes, os, re, secrets, sqlite3, time, uuid
import urllib.parse
from pathlib import Path

from aiohttp import web, ClientSession, ClientTimeout, WSMsgType, ClientError
import jwt

E = os.environ.get
SLUG = E('GATE_SLUG', 'product')
NAME = E('GATE_NAME', SLUG)
# catalog slugs served by this instance (modules open the same product): GATE_SLUGS=a,b
SLUGS = {SLUG} | {x.strip() for x in E('GATE_SLUGS', '').split(',') if x.strip()}
PORT = int(E('GATE_PORT', '20100'))
HOST = E('GATE_HOST', '127.0.0.1')
API_UP = E('GATE_API_UPSTREAM', '').rstrip('/')
API_PREFIXES = [p for p in E('GATE_API_PREFIXES', '/api').split(',') if p]
UI_UP = E('GATE_UI_UPSTREAM', '').rstrip('/')
STATIC_DIR = E('GATE_STATIC_DIR', '')
READY_URLS = [u for u in E('GATE_READY_URLS', '').split(',') if u]
AI_CONTEXT_URLS = [u for u in E('GATE_AI_CONTEXT_URLS', '').split(',') if u]
RUNTIME = Path(E('GATE_RUNTIME', '/tmp/aether-gate-' + SLUG))
CONSOLE_URL = E('AETHER_CONSOLE_URL', 'http://localhost:8995/console')
METER_BASE = E('CONSOLE_METER_BASE', 'http://127.0.0.1:8995')
OLLAMA = E('OLLAMA_URL', 'http://127.0.0.1:11434').rstrip('/')
MODEL = E('OLLAMA_MODEL', 'qwen2.5:14b')
SESSION_HOURS = int(E('GATE_SESSION_HOURS', '12'))
UPSTREAM_HEADERS = json.loads(E('GATE_UPSTREAM_HEADERS', '{}'))  # static extra headers for the owner backend
API_STRIP = E('GATE_API_STRIP', '').rstrip('/')  # e.g. /api: /api/x -> upstream /x (owner APIs without a prefix)
WORKSPACE_DIR = E('GATE_WORKSPACE_DIR', str(Path(__file__).resolve().parent / 'workspace'))
WORKSPACE_CONFIG = E('GATE_WORKSPACE_CONFIG', '')  # product JSON for the Aether workspace screens
HOME_PATH = E('GATE_HOME', '')  # where '/' goes; '/workspace/' when the owner ships no web UI
TOPBAR = E('GATE_TOPBAR', '1') == '1'
ADAPTER = E('GATE_ADAPTER', '')  # optional python file with async def upstream_headers(ident, session) -> dict


def _read(path):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return ''


def _envfile(path):
    out = {}
    for line in _read(path).splitlines():
        if '=' in line and not line.lstrip().startswith('#'):
            k, v = line.split('=', 1)
            out[k.strip()] = v.strip()
    return out


CONSOLE_KEY = E('AETHER_CONSOLE_KEY') or _read(E('AETHER_CONSOLE_KEY_FILE', '/mnt/nvme4t6/aether/console/runtime/signing-key'))
IDENV = _envfile(E('GATE_ID_ENV', str(RUNTIME / '.aether-id.env')))
METER_KEY = E('AETHER_METER_KEY') or _read(E('AETHER_METER_KEY_FILE', str(RUNTIME / 'meter.key')))
RUNTIME.mkdir(parents=True, exist_ok=True)
_secret_file = RUNTIME / 'gate.secret'
if not _secret_file.exists():
    _secret_file.write_text(secrets.token_hex(32))
    os.chmod(_secret_file, 0o600)
SECRET = _secret_file.read_text().strip().encode()
COOKIE = 'ag_' + re.sub(r'[^a-z0-9]', '_', SLUG)
UUID_RE = re.compile(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$')
HOP = {'connection', 'keep-alive', 'proxy-authenticate', 'proxy-authorization', 'te', 'trailers', 'transfer-encoding',
       'upgrade', 'host', 'content-length', 'content-encoding'}

# ---------------------------------------------------------------- storage
DB = sqlite3.connect(str(RUNTIME / 'gate.db'), check_same_thread=False, isolation_level=None)
DB.execute('PRAGMA journal_mode=WAL')
DB.executescript('''
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, at TEXT, org TEXT, usr TEXT, email TEXT, via TEXT,
  method TEXT, path TEXT, status INTEGER);
CREATE TABLE IF NOT EXISTS ai_drafts(id TEXT PRIMARY KEY, at TEXT, org TEXT, usr TEXT, question TEXT, context TEXT,
  draft TEXT, model TEXT, status TEXT, decided_by TEXT, decided_at TEXT, note TEXT);
CREATE TABLE IF NOT EXISTS meter_events(event_id TEXT PRIMARY KEY, org TEXT, body TEXT, sent INTEGER DEFAULT 0,
  result TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS users(usr TEXT PRIMARY KEY, org TEXT, email TEXT, name TEXT, first_seen TEXT, last_seen TEXT);
''')


def now_iso():
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())


def audit(ident, method, path, status):
    DB.execute('INSERT INTO audit(at,org,usr,email,via,method,path,status) VALUES (?,?,?,?,?,?,?,?)',
               (now_iso(), ident.get('o'), ident.get('u'), ident.get('e'), ident.get('via'), method, path[:500], status))


# ---------------------------------------------------------------- sessions
def b64(b):
    return base64.urlsafe_b64encode(b).decode().rstrip('=')


def unb64(s):
    return base64.urlsafe_b64decode(s + '=' * (-len(s) % 4))


def sign(obj):
    body = b64(json.dumps(obj, separators=(',', ':')).encode())
    return body + '.' + b64(hmac.new(SECRET, body.encode(), hashlib.sha256).digest())


def unsign(tok):
    try:
        body, sig = tok.split('.', 1)
        if not hmac.compare_digest(sig, b64(hmac.new(SECRET, body.encode(), hashlib.sha256).digest())):
            return None
        obj = json.loads(unb64(body))
        return obj if obj.get('exp', 0) > time.time() else None
    except Exception:
        return None


def prefix_of(req):
    p = req.headers.get('X-Aether-Prefix') or req.headers.get('X-Forwarded-Prefix') or ''
    p = p.rstrip('/')
    return p if re.fullmatch(r'(/[A-Za-z0-9._~-]+)*', p) else ''


def console_ident(req):
    sig = req.headers.get('X-Aether-Sig', '').lower()
    if not sig or not CONSOLE_KEY:
        return None
    org, usr = req.headers.get('X-Aether-Org', ''), req.headers.get('X-Aether-User', '')
    prod, ts = req.headers.get('X-Aether-Product', ''), req.headers.get('X-Aether-Timestamp', '')
    if not (UUID_RE.match(org) and UUID_RE.match(usr) and re.fullmatch(r'\d{9,11}', ts)):
        return None
    if abs(time.time() - int(ts)) > 300 or (prod and prod not in SLUGS):
        return None
    msg = '\n'.join(['v1', prod or SLUG, req.method, req.path_qs, ts, org, usr])
    want = hmac.new(CONSOLE_KEY.encode(), msg.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(want, sig):
        return None

    def dec(h):
        v = req.headers.get(h, '')
        try:
            return re.sub(r'[\x00-\x1f\x7f]', '', urllib.parse.unquote(v)).strip()[:200]
        except Exception:
            return ''
    return {'u': usr, 'o': org, 'e': dec('X-Aether-User-Email'), 'n': dec('X-Aether-User-Name'),
            'on': dec('X-Aether-Org-Name'), 'via': 'console'}


def remember(ident):
    t = now_iso()
    DB.execute('INSERT INTO users(usr,org,email,name,first_seen,last_seen) VALUES (?,?,?,?,?,?) '
               'ON CONFLICT(usr) DO UPDATE SET last_seen=excluded.last_seen, email=coalesce(nullif(excluded.email,\'\'),users.email), '
               'name=coalesce(nullif(excluded.name,\'\'),users.name)',
               (ident['u'], ident['o'], ident.get('e', ''), ident.get('n', ''), t, t))


def identify(req):
    ci = console_ident(req)
    if ci:
        return ci, True
    tok = req.cookies.get(COOKIE)
    s = unsign(tok) if tok else None
    if s:
        s['via'] = s.get('via', 'session')
        return s, False
    return None, False


def session_cookie(resp, ident):
    obj = {k: ident.get(k, '') for k in ('u', 'o', 'e', 'n', 'on')}
    obj['via'] = 'session'
    obj['exp'] = int(time.time()) + SESSION_HOURS * 3600
    resp.set_cookie(COOKIE, sign(obj), httponly=True, samesite='Lax', path='/', max_age=SESSION_HOURS * 3600)


# ---------------------------------------------------------------- OIDC (Aether ID)
_oidc_conf = {}


async def oidc_conf(http):
    if not _oidc_conf and IDENV.get('AETHER_ID_ISSUER'):
        async with http.get(IDENV['AETHER_ID_ISSUER'] + '/.well-known/openid-configuration') as r:
            _oidc_conf.update(await r.json())
    return _oidc_conf


async def oidc_start(req):
    if not IDENV.get('AETHER_ID_CLIENT_ID'):
        return web.Response(status=503, content_type='text/html', text=page(
            'Sign-in', '<p>Open this product from <a href="%s">Aether Console</a>.</p>' % CONSOLE_URL))
    conf = await oidc_conf(req.app['http'])
    verifier = b64(secrets.token_bytes(48))
    challenge = b64(hashlib.sha256(verifier.encode()).digest())
    state, nonce = b64(secrets.token_bytes(18)), b64(secrets.token_bytes(18))
    nxt = req.query.get('next', '/')
    if not nxt.startswith('/') or nxt.startswith('//'):
        nxt = '/'
    redirect_uri = '%s://%s/auth/oidc/callback' % (req.scheme, req.host)
    q = urllib.parse.urlencode({'response_type': 'code', 'client_id': IDENV['AETHER_ID_CLIENT_ID'], 'redirect_uri': redirect_uri,
                                'scope': 'openid email profile', 'state': state, 'nonce': nonce,
                                'code_challenge': challenge, 'code_challenge_method': 'S256'})
    resp = web.HTTPFound(conf['authorization_endpoint'] + '?' + q)
    resp.set_cookie(COOKIE + '_oidc', sign({'s': state, 'n': nonce, 'v': verifier, 'r': redirect_uri, 'x': nxt,
                                            'exp': int(time.time()) + 600}), httponly=True, samesite='Lax', path='/', max_age=600)
    return resp


async def oidc_callback(req):
    pend = unsign(req.cookies.get(COOKIE + '_oidc', ''))
    if not pend or req.query.get('state') != pend['s'] or not req.query.get('code'):
        return web.Response(status=400, text='sign-in state mismatch; start again at /auth/oidc/start')
    http = req.app['http']
    conf = await oidc_conf(http)
    form = {'grant_type': 'authorization_code', 'code': req.query['code'], 'redirect_uri': pend['r'],
            'client_id': IDENV['AETHER_ID_CLIENT_ID'], 'client_secret': IDENV.get('AETHER_ID_CLIENT_SECRET', ''),
            'code_verifier': pend['v']}
    async with http.post(conf['token_endpoint'], data=form) as r:
        if r.status != 200:
            return web.Response(status=502, text='token exchange failed: HTTP %d' % r.status)
        tok = await r.json()
    idt = tok.get('id_token', '')
    try:
        loop = asyncio.get_running_loop()
        key = await loop.run_in_executor(None, lambda: jwt.PyJWKClient(conf['jwks_uri']).get_signing_key_from_jwt(idt).key)
        claims = jwt.decode(idt, key, algorithms=['RS256'], audience=IDENV['AETHER_ID_CLIENT_ID'],
                            issuer=IDENV['AETHER_ID_ISSUER'])
    except Exception as ex:
        return web.Response(status=401, text='id token rejected: %s' % type(ex).__name__)
    if claims.get('nonce') != pend['n'] or not claims.get('email_verified', True):
        return web.Response(status=401, text='id token nonce or email not verified')
    email = claims.get('email', '')
    ident = {'u': str(uuid.uuid5(uuid.NAMESPACE_URL, 'aether-id:' + claims['sub'])),
             'o': str(uuid.uuid5(uuid.NAMESPACE_URL, 'aether-id-org:' + (email.split('@')[-1] if email else 'direct'))),
             'e': email, 'n': claims.get('name', ''), 'on': '', 'via': 'aether-id'}
    # Same person, same workspace: a verified email already seen through the console keeps its console org and user.
    known = DB.execute('SELECT usr, org FROM users WHERE lower(email)=lower(?) ORDER BY last_seen DESC LIMIT 1', (email,)).fetchone() if email else None
    if not known and email:
        try:
            m = json.loads(Path(E('GATE_EMAIL_ORGS', '/mnt/nvme4t5/aether/planned-runtime/_n3/email_orgs.json')).read_text()).get(email.lower())
            known = (m['u'], m['o']) if m else None
        except Exception:
            known = None
    if known and UUID_RE.match(known[0]) and UUID_RE.match(known[1]):
        ident['u'], ident['o'] = known[0], known[1]
    remember(ident)
    audit(ident, 'SIGNIN', '/auth/oidc/callback', 200)
    resp = web.HTTPFound(pend['x'])
    session_cookie(resp, ident)
    resp.del_cookie(COOKIE + '_oidc', path='/')
    return resp


async def sign_out(req):
    resp = web.HTTPFound(CONSOLE_URL)
    resp.del_cookie(COOKIE, path='/')
    return resp


# ---------------------------------------------------------------- health
async def healthz(req):
    return web.json_response({'status': 'ok', 'product': SLUG})


async def readyz(req):
    http, checks, ok = req.app['http'], {}, True
    for u in READY_URLS:
        try:
            async with http.get(u, timeout=ClientTimeout(total=4)) as r:
                checks[u] = r.status
                ok = ok and r.status < 400
        except Exception as ex:
            checks[u] = type(ex).__name__
            ok = False
    return web.json_response({'status': 'ready' if ok else 'not_ready', 'checks': checks}, status=200 if ok else 503)


# ---------------------------------------------------------------- AI layer (drafts, human approval)
async def ai_status(http):
    try:
        async with http.get(OLLAMA + '/api/tags', timeout=ClientTimeout(total=3)) as r:
            return r.status == 200 and any(m.get('name') == MODEL for m in (await r.json()).get('models', []))
    except Exception:
        return False


async def ai_draft(req):
    ident = req['ident']
    body = await req.json()
    question = str(body.get('question', '')).strip()[:4000]
    if not question:
        return web.json_response({'error': 'question_required'}, status=422)
    http = req.app['http']
    if not await ai_status(http):
        return web.json_response({'error': 'ai_unavailable'}, status=503)
    ctx = []
    hdrs = await upstream_headers(req, ident)
    for u in AI_CONTEXT_URLS:  # live product data computed by the owner's engines
        try:
            async with http.get(API_UP + u, headers=hdrs, timeout=ClientTimeout(total=10)) as r:
                if r.status == 200:
                    ctx.append('GET %s ->\n%s' % (u, (await r.text())[:6000]))
        except Exception:
            pass
    if body.get('context'):
        ctx.append('User-selected context:\n' + json.dumps(body['context'])[:6000])
    prompt = ('You are the assistant inside %s. Answer using ONLY the product data below; say so when the data does not '
              'contain the answer. Your answer is a draft that a person will review before anything is acted on.\n\n'
              'PRODUCT DATA:\n%s\n\nQUESTION: %s') % (NAME, '\n\n'.join(ctx) or '(no data returned)', question)
    try:
        async with http.post(OLLAMA + '/api/generate', json={'model': MODEL, 'prompt': prompt, 'stream': False,
                                                              'options': {'temperature': 0.2, 'num_predict': 400}},
                             timeout=ClientTimeout(total=int(E('GATE_AI_TIMEOUT', '400')))) as r:
            if r.status != 200:
                return web.json_response({'error': 'ai_unavailable'}, status=503)
            text = (await r.json()).get('response', '').strip()
    except Exception:
        return web.json_response({'error': 'ai_unavailable'}, status=503)
    did = str(uuid.uuid4())
    DB.execute('INSERT INTO ai_drafts(id,at,org,usr,question,context,draft,model,status) VALUES (?,?,?,?,?,?,?,?,?)',
               (did, now_iso(), ident['o'], ident['u'], question, json.dumps(AI_CONTEXT_URLS), text, MODEL, 'pending_review'))
    return web.json_response({'id': did, 'status': 'pending_review', 'draft': text, 'model': MODEL,
                              'sources': AI_CONTEXT_URLS}, status=201)


async def ai_list(req):
    rows = DB.execute('SELECT id,at,usr,question,draft,model,status,decided_by,decided_at,note FROM ai_drafts '
                      'WHERE org=? ORDER BY at DESC LIMIT 100', (req['ident']['o'],)).fetchall()
    keys = ['id', 'at', 'user', 'question', 'draft', 'model', 'status', 'decided_by', 'decided_at', 'note']
    return web.json_response({'drafts': [dict(zip(keys, r)) for r in rows]})


async def ai_decide(req):
    ident, did = req['ident'], req.match_info['id']
    decision = req.match_info['decision']
    if decision not in ('approve', 'reject'):
        raise web.HTTPNotFound()
    body = await req.json() if req.can_read_body else {}
    cur = DB.execute("UPDATE ai_drafts SET status=?, decided_by=?, decided_at=?, note=? WHERE id=? AND org=? AND status='pending_review'",
                     ('approved' if decision == 'approve' else 'rejected', ident.get('e') or ident['u'], now_iso(),
                      str(body.get('note', ''))[:1000], did, ident['o']))
    if cur.rowcount != 1:
        return web.json_response({'error': 'not_pending'}, status=409)
    return web.json_response({'id': did, 'status': 'approved' if decision == 'approve' else 'rejected'})


async def audit_list(req):
    rows = DB.execute('SELECT at,usr,email,via,method,path,status FROM audit WHERE org=? ORDER BY id DESC LIMIT 200',
                      (req['ident']['o'],)).fetchall()
    keys = ['at', 'user', 'email', 'via', 'method', 'path', 'status']
    return web.json_response({'events': [dict(zip(keys, r)) for r in rows]})


async def whoami(req):
    i = req['ident']
    return web.json_response({'user': i['u'], 'org': i['o'], 'email': i.get('e'), 'name': i.get('n'), 'via': i.get('via'),
                              'product': SLUG, 'ai': await ai_status(req.app['http'])})


# ---------------------------------------------------------------- metering
_usage = {}


def count_usage(ident):
    if UUID_RE.match(ident.get('o', '')) and ident.get('via') in ('console', 'session'):
        _usage[ident['o']] = _usage.get(ident['o'], 0) + 1


async def meter_loop(app):
    while True:
        await asyncio.sleep(60)
        for org, n in list(_usage.items()):
            _usage.pop(org, None)
            body = json.dumps({'org_id': org, 'product': SLUG, 'event_id': str(uuid.uuid4()), 'meter': 'api_call_1k',
                               'occurred_at': now_iso(), 'quantity': '%.3f' % (n / 1000.0)}, separators=(',', ':'))
            DB.execute('INSERT INTO meter_events(event_id,org,body,at) VALUES (?,?,?,?)',
                       (json.loads(body)['event_id'], org, body, now_iso()))
        if not METER_KEY:
            continue
        for eid, body in DB.execute('SELECT event_id, body FROM meter_events WHERE sent=0 LIMIT 50').fetchall():
            sig = hmac.new(METER_KEY.encode(), body.encode(), hashlib.sha256).hexdigest()
            try:
                async with app['http'].post(METER_BASE + '/api/metering/events', data=body.encode(),
                                            headers={'Content-Type': 'application/json', 'X-Aether-Meter-Signature': sig},
                                            timeout=ClientTimeout(total=10)) as r:
                    if r.status < 500:
                        DB.execute('UPDATE meter_events SET sent=1, result=? WHERE event_id=?', (str(r.status), eid))
            except Exception:
                pass


# ---------------------------------------------------------------- HTML shell + prefix shim
SHIM = r'''<script>(function(){var P=__PREFIX__;window.__AETHER_PREFIX__=P;window.__AETHER_PRODUCT__=__NAME__;
function fx(u){if(typeof u!=="string"||!P)return u;if(u.charAt(0)==="/"&&u.charAt(1)!=="/"&&u.indexOf(P+"/")!==0&&u!==P)return P+u;
var o=location.origin;if(u.indexOf(o+"/")===0&&u.indexOf(o+P+"/")!==0)return o+P+u.slice(o.length);return u}
window.__aetherUrl=fx;var F=window.fetch;window.fetch=function(i,o){try{if(typeof i==="string")i=fx(i);else if(i&&i.url&&typeof Request!=="undefined"){var n=fx(i.url);if(n!==i.url)i=new Request(n,i)}}catch(e){}return F.call(this,i,o)};
var X=XMLHttpRequest.prototype.open;XMLHttpRequest.prototype.open=function(m,u){arguments[1]=fx(u);return X.apply(this,arguments)};
var W=window.WebSocket;if(W){var NW=function(u,p){if(typeof u==="string"&&u.charAt(0)==="/")u=(location.protocol==="https:"?"wss://":"ws://")+location.host+fx(u);
else if(typeof u==="string"){try{var x=new URL(u);if(x.host===location.host)u=x.protocol+"//"+x.host+fx(x.pathname)+x.search}catch(e){}}return p===undefined?new W(u):new W(u,p)};NW.prototype=W.prototype;
NW.OPEN=W.OPEN;NW.CLOSED=W.CLOSED;NW.CONNECTING=W.CONNECTING;NW.CLOSING=W.CLOSING;window.WebSocket=NW}
if(P&&history.pushState){var hp=history.pushState,hr=history.replaceState;history.pushState=function(s,t,u){return hp.call(this,s,t,u==null?u:fx(String(u)))};
history.replaceState=function(s,t,u){return hr.call(this,s,t,u==null?u:fx(String(u)))}}})();</script>'''

BAR = r'''<script>(function(){function go(){if(document.getElementById("aether-bar"))return;var P=window.__AETHER_PREFIX__||"";
var h=document.createElement("div");h.id="aether-bar";var s=h.attachShadow({mode:"open"});
s.innerHTML='<style>:host{all:initial}.b{position:fixed;z-index:2147483000;right:12px;bottom:12px;font:13px Inter,system-ui,sans-serif;color:#141413}'
+'.t{background:#141413;color:#f5f4ee;border:0;border-radius:18px;padding:8px 14px;cursor:pointer;box-shadow:0 2px 8px #0003}'
+'.p{display:none;position:fixed;right:12px;bottom:56px;width:380px;max-height:70vh;overflow:auto;background:#f5f4ee;border:1px solid #d9d4c4;border-radius:10px;padding:12px;box-shadow:0 6px 24px #0003}'
+'.p.o{display:block}h3{font:600 15px Fraunces,Georgia,serif;margin:0 0 8px}textarea{width:100%;box-sizing:border-box;height:70px;border:1px solid #d9d4c4;border-radius:6px;padding:6px;font:inherit}'
+'button.a{background:#cc785c;color:#fff;border:0;border-radius:6px;padding:6px 10px;margin:6px 6px 0 0;cursor:pointer}button.g{background:#fff;border:1px solid #d9d4c4;border-radius:6px;padding:5px 9px;margin:6px 6px 0 0;cursor:pointer}'
+'.d{white-space:pre-wrap;border-top:1px solid #d9d4c4;margin-top:8px;padding-top:8px}.m{color:#6b6a63;font-size:12px}a{color:#cc785c}</style>'
+'<div class="b"><div class="p" id="p"><h3>'+(window.__AETHER_PRODUCT__||"")+' assistant</h3><div class="m">Answers are drafts from your live product data. Approve or reject each one.</div>'
+'<textarea id="q" placeholder="Ask about the data in this product"></textarea><button class="a" id="ask">Draft answer</button>'
+'<a class="m" href="'+__CONSOLE__+'">Back to Aether Console</a><div id="out"></div></div><button class="t" id="t">Assistant</button></div>';
document.body.appendChild(h);var $=function(i){return s.getElementById(i)};$("t").onclick=function(){$("p").classList.toggle("o")};
function card(d){var c=document.createElement("div");c.className="d";c.textContent=d.draft||d.error;var m=document.createElement("div");m.className="m";m.textContent="Status: "+(d.status||"");c.appendChild(m);
if(d.status==="pending_review"){["approve","reject"].forEach(function(k){var b=document.createElement("button");b.className="g";b.textContent=k==="approve"?"Approve":"Reject";
b.onclick=function(){fetch(P+"/aether/ai/drafts/"+d.id+"/"+k,{method:"POST",headers:{"Content-Type":"application/json"},body:"{}",credentials:"same-origin"}).then(function(r){return r.json()}).then(function(x){m.textContent="Status: "+x.status})};c.appendChild(b)})}
$("out").prepend(c)}
$("ask").onclick=function(){var q=$("q").value.trim();if(!q)return;$("ask").disabled=true;$("ask").textContent="Drafting...";
fetch(P+"/aether/ai/draft",{method:"POST",headers:{"Content-Type":"application/json"},credentials:"same-origin",body:JSON.stringify({question:q,context:{page:location.pathname}})})
.then(function(r){return r.json().then(function(j){if(r.status===503)j={error:"The assistant is unavailable right now.",status:"unavailable"};return j})}).then(card)
.catch(function(){card({error:"The assistant is unavailable right now.",status:"unavailable"})}).finally(function(){$("ask").disabled=false;$("ask").textContent="Draft answer"})}}
if(document.body)go();else document.addEventListener("DOMContentLoaded",go)})();</script>'''


TOP = r'''<style>#aether-top{position:fixed;top:0;left:0;right:0;height:40px;z-index:2147482000;display:flex;align-items:center;gap:16px;padding:0 16px;background:#141413;color:#f5f4ee;font:13px Inter,system-ui,sans-serif;box-sizing:border-box}
#aether-top b{font:600 15px Fraunces,Georgia,serif;letter-spacing:.2px}#aether-top a{color:#f5f4ee;text-decoration:none;opacity:.85}#aether-top a:hover{opacity:1;color:#cc785c}
#aether-top .sp{flex:1}html body{padding-top:40px!important}</style>
<script>(function(){function go(){if(document.getElementById("aether-top"))return;var P=window.__AETHER_PREFIX__||"";var t=document.createElement("div");t.id="aether-top";
t.innerHTML='<b></b><a data-k="home">Home</a><a data-k="ws">Workspace</a><span class="sp"></span><a data-k="c">Aether Console</a><a data-k="o">Sign out</a>';
t.querySelector("b").textContent=window.__AETHER_PRODUCT__||"";var L={home:P+"/",ws:P+"/workspace/",c:__CONSOLE__,o:P+"/auth/signout"};
t.querySelectorAll("a").forEach(function(a){a.href=L[a.dataset.k]});document.body.insertBefore(t,document.body.firstChild)}
if(document.body)go();else document.addEventListener("DOMContentLoaded",go)})();</script>'''


def page(title, body):
    return ('<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>%s · %s</title><style>body{background:#f5f4ee;color:#141413;font:15px Inter,system-ui,sans-serif;margin:0;padding:48px}'
            'h1{font:600 24px Fraunces,Georgia,serif}a{color:#cc785c}</style></head><body><h1>%s</h1>%s</body></html>') % (
        title, NAME, NAME, body)


# UXG2 Aether Standard shell (2026-11-28): kit + the product's shell (aether/ux/shell.js) replace the old top bar
UX_KIT_DIR = Path(E('GATE_UX_KIT_DIR', '/mnt/nvme2t2/aether/products/_uxf1/kit/web'))
UX_DIR = Path(E('GATE_UX_DIR', str(Path(__file__).resolve().parent.parent / 'ux')))
UX_ON = (UX_DIR / 'shell.js').is_file() and E('GATE_UX', '1') == '1'
UX_FILES = {'aether-standard.css', 'aether-standard.js', 'aether-keeper.js', 'aether-rail.js', 'aether-rail.css',
            'fonts/inter-var.woff2', 'fonts/jbmono-var.woff2'}
UX_TAGS = ('<script>(function(){var b=(window.__AETHER_PREFIX__||"")+"/aether/ux/";'
           '["aether-standard.css","aether-rail.css","shell.css"].forEach(function(f){var l=document.createElement("link");l.rel="stylesheet";l.href=b+f;document.head.appendChild(l)});'
           '["aether-standard.js","shell.js"].forEach(function(f){var s=document.createElement("script");s.src=b+f;s.async=false;document.head.appendChild(s)})})();</script>')


async def ux_file(req):
    name = req.match_info['name']
    if name in UX_FILES:
        f = UX_KIT_DIR / name
    else:
        f = (UX_DIR / name).resolve()
        if not str(f).startswith(str(UX_DIR.resolve()) + '/'):
            raise web.HTTPNotFound()
    if not f.is_file():
        if name == 'shell.css':
            return web.Response(text='', content_type='text/css')
        raise web.HTTPNotFound()
    return web.FileResponse(f, headers={'Cache-Control': 'no-cache'})



def inject(html, prefix):
    if prefix:
        html = re.sub(r'''((?:src|href|action)=["'])/(?!/)''', lambda m: m.group(1) + prefix + '/', html)
    tag = (SHIM.replace('__PREFIX__', json.dumps(prefix)).replace('__NAME__', json.dumps(NAME))
           + (UX_TAGS if UX_ON else BAR.replace('__CONSOLE__', json.dumps(CONSOLE_URL)))
           + (TOP.replace('__CONSOLE__', json.dumps(CONSOLE_URL)) if TOPBAR and not UX_ON else ''))
    m = re.search(r'<head[^>]*>', html, re.I)
    return html[:m.end()] + tag + html[m.end():] if m else tag + html


# ---------------------------------------------------------------- proxy
_adapter = None


async def upstream_headers(req, ident):
    global _adapter
    h = dict(UPSTREAM_HEADERS)
    h.update({'X-Aether-Verified-User': ident['u'], 'X-Aether-Verified-Org': ident['o'],
              'X-Aether-Verified-Email': ident.get('e', ''), 'X-Forwarded-Prefix': prefix_of(req)})
    if E('AETHER_GATE_KEY'):
        h['X-Aether-Gate-Key'] = E('AETHER_GATE_KEY')
    for hname, key in ((E('GATE_ORG_HEADER', ''), 'o'), (E('GATE_USER_HEADER', ''), 'u'), (E('GATE_EMAIL_HEADER', ''), 'e')):
        if hname:
            h[hname] = ident.get(key, '')
    if ADAPTER:
        if _adapter is None:
            ns = {}
            exec(compile(Path(ADAPTER).read_text(), ADAPTER, 'exec'), ns)
            _adapter = ns
        fn = _adapter.get('upstream_headers')
        if fn:
            h.update(await fn(ident, req.app['http']))
    return h


def is_api(path):
    return any(path == p or path.startswith(p.rstrip('/') + '/') or path.startswith(p + '?') for p in API_PREFIXES)


async def proxy(req, base, ident, html_ok, strip=''):
    http = req.app['http']
    url = base + (req.path_qs[len(strip):] or '/') if strip else base + req.path_qs
    if strip and url == base + '':
        url = base + '/'
    hdrs = {k: v for k, v in req.headers.items() if k.lower() not in HOP and not k.lower().startswith('x-aether-')
            and k.lower() != 'cookie'}
    ck = '; '.join('%s=%s' % (k, v) for k, v in req.cookies.items() if not k.startswith(COOKIE))
    if ck:
        hdrs['Cookie'] = ck
    # Only ask for encodings the proxy can decode (a browser's `br` made some upstreams answer in brotli -> 502).
    for k in [k for k in hdrs if k.lower() == 'accept-encoding']:
        del hdrs[k]
    hdrs['Accept-Encoding'] = 'gzip, deflate'
    hdrs.update(await upstream_headers(req, ident))
    if req.headers.get('Upgrade', '').lower() == 'websocket':
        return await proxy_ws(req, url, hdrs)
    data = await req.read() if req.can_read_body else None
    try:
        async with http.request(req.method, url, headers=hdrs, data=data, allow_redirects=False,
                                timeout=ClientTimeout(total=600)) as r:
            prefix = prefix_of(req)
            out_h = {k: v for k, v in r.headers.items() if k.lower() not in HOP and k.lower() != 'set-cookie'}
            loc = out_h.get('Location')
            if loc and prefix and loc.startswith('/') and not loc.startswith('//') and not loc.startswith(prefix + '/'):
                out_h['Location'] = prefix + loc
            ctype = r.headers.get('Content-Type', '')
            if html_ok and 'text/html' in ctype:
                text = inject(await r.text(errors='replace'), prefix)
                resp = web.Response(status=r.status, text=text, headers={k: v for k, v in out_h.items() if k.lower() != 'content-type'},
                                    content_type='text/html')
            else:
                resp = web.StreamResponse(status=r.status, headers=out_h)
                await resp.prepare(req)
                async for chunk in r.content.iter_chunked(65536):
                    await resp.write(chunk)
                await resp.write_eof()
            for c in r.headers.getall('Set-Cookie', []):
                resp.headers.add('Set-Cookie', c)
            return resp
    except (ClientError, asyncio.TimeoutError) as ex:
        return web.json_response({'error': 'upstream_unavailable', 'detail': type(ex).__name__}, status=502)


async def proxy_ws(req, url, hdrs):
    ws_s = web.WebSocketResponse()
    await ws_s.prepare(req)
    async with req.app['http'].ws_connect(url.replace('http', 'ws', 1), headers=hdrs) as ws_c:
        async def a2b(src, dst):
            async for m in src:
                if m.type == WSMsgType.TEXT:
                    await dst.send_str(m.data)
                elif m.type == WSMsgType.BINARY:
                    await dst.send_bytes(m.data)
                else:
                    break
        await asyncio.gather(a2b(ws_s, ws_c), a2b(ws_c, ws_s), return_exceptions=True)
    return ws_s


async def static(req, prefix):
    root = Path(STATIC_DIR)
    rel = urllib.parse.unquote(req.path).lstrip('/')
    f = (root / rel).resolve()
    if rel and str(f).startswith(str(root.resolve())) and f.is_file():
        ctype = mimetypes.guess_type(str(f))[0] or 'application/octet-stream'
        if ctype == 'text/html':
            return web.Response(text=inject(f.read_text(errors='replace'), prefix), content_type='text/html')
        return web.FileResponse(f, headers={'Cache-Control': 'public, max-age=3600' if '/assets/' in str(f) else 'no-cache'})
    if re.search(r'\.[a-z0-9]{1,5}$', rel):
        raise web.HTTPNotFound()
    return web.Response(text=inject((root / 'index.html').read_text(errors='replace'), prefix), content_type='text/html',
                        headers={'Cache-Control': 'no-cache'})


PUBLIC = ('/healthz', '/readyz', '/auth/oidc/start', '/auth/oidc/callback', '/favicon.ico')


@web.middleware
async def main_mw(req, handler):
    path = req.path
    if path in PUBLIC:
        return await handler(req)
    ident, from_console = identify(req)
    prefix = prefix_of(req)
    if not ident:
        wants_html = req.method == 'GET' and 'text/html' in req.headers.get('Accept', '')
        if wants_html:
            raise web.HTTPFound(prefix + '/auth/oidc/start?next=' + urllib.parse.quote(prefix + req.path_qs))
        return web.json_response({'error': 'unauthenticated'}, status=401)
    if req.method not in ('GET', 'HEAD', 'OPTIONS') and not from_console:
        origin = req.headers.get('Origin') or req.headers.get('Referer') or ''
        if origin and urllib.parse.urlsplit(origin).netloc not in (req.host, req.headers.get('X-Forwarded-Host', '')):
            return web.json_response({'error': 'csrf_origin_mismatch'}, status=403)
    req['ident'] = ident
    if from_console:
        remember(ident)
    count_usage(ident)
    try:
        resp = await handler(req)
    except web.HTTPException as ex:
        resp = ex
    if req.method not in ('GET', 'HEAD', 'OPTIONS'):
        audit(ident, req.method, req.path_qs, resp.status)
    if from_console and isinstance(resp, web.StreamResponse) and not resp.prepared:
        session_cookie(resp, ident)
    if isinstance(resp, web.HTTPException):
        raise resp
    return resp


async def workspace(req, prefix):
    root = Path(WORKSPACE_DIR)
    rel = urllib.parse.unquote(req.path)[len('/workspace/'):] or 'index.html'
    f = (root / rel).resolve()
    if not (str(f).startswith(str(root.resolve())) and f.is_file()):
        f = root / 'index.html'
    if f.suffix == '.html':
        return web.Response(text=inject(f.read_text(), prefix), content_type='text/html', headers={'Cache-Control': 'no-cache'})
    return web.FileResponse(f, headers={'Cache-Control': 'no-cache'})


async def ws_config(req):
    cfg = {}
    if WORKSPACE_CONFIG:
        try:
            cfg = json.loads(Path(WORKSPACE_CONFIG).read_text())
        except Exception:
            cfg = {}
    cfg.setdefault('name', NAME)
    cfg.setdefault('slug', SLUG)
    cfg.setdefault('api', API_STRIP or '')
    return web.json_response(cfg)


async def dispatch(req):
    ident, prefix = req['ident'], prefix_of(req)
    if req.path == '/workspace' :
        raise web.HTTPFound(prefix + '/workspace/')
    if req.path.startswith('/workspace/'):
        return await workspace(req, prefix)
    if HOME_PATH and req.path == '/':
        raise web.HTTPFound(prefix + HOME_PATH)
    if API_STRIP and API_UP and (req.path == API_STRIP or req.path.startswith(API_STRIP + '/')):
        return await proxy(req, API_UP, ident, html_ok=False, strip=API_STRIP)
    if is_api(req.path) and API_UP:
        return await proxy(req, API_UP, ident, html_ok=False)
    if STATIC_DIR:
        return await static(req, prefix)
    if UI_UP:
        return await proxy(req, UI_UP, ident, html_ok=True)
    if API_UP:
        return await proxy(req, API_UP, ident, html_ok=True)
    raise web.HTTPNotFound()


async def on_start(app):
    app['http'] = ClientSession(auto_decompress=True)
    app['meter'] = asyncio.create_task(meter_loop(app))


async def on_stop(app):
    app['meter'].cancel()
    await app['http'].close()


def make_app():
    app = web.Application(middlewares=[main_mw], client_max_size=64 * 1024 * 1024)
    app.router.add_get('/healthz', healthz)
    app.router.add_get('/readyz', readyz)
    app.router.add_get('/auth/oidc/start', oidc_start)
    app.router.add_get('/auth/oidc/callback', oidc_callback)
    app.router.add_get('/auth/signout', sign_out)
    app.router.add_get('/aether/whoami', whoami)
    app.router.add_get('/aether/workspace-config', ws_config)
    app.router.add_post('/aether/ai/draft', ai_draft)
    app.router.add_get('/aether/ai/drafts', ai_list)
    app.router.add_post('/aether/ai/drafts/{id}/{decision}', ai_decide)
    app.router.add_get('/aether/audit', audit_list)
    app.router.add_get('/aether/ux/{name:.+}', ux_file)  # UXG2
    app.router.add_route('*', '/{tail:.*}', dispatch)
    app.on_startup.append(on_start)
    app.on_cleanup.append(on_stop)
    return app


if __name__ == '__main__':
    web.run_app(make_app(), host=HOST, port=PORT, access_log=None)

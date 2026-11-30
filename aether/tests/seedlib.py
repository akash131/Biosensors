"""Seed helper: calls the product through its Aether gate with the console's signed hand-off, as the owner's org
(the same org the owner lands in from Aether Console or Aether ID), so the main screens show this data."""
import json, os, subprocess, sys, urllib.error, urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(sys.argv[0]))))
ENV = {}
for line in open(os.path.join(HERE, 'deploy/aether.env')):
    if '=' in line and not line.lstrip().startswith('#'):
        k, v = line.rstrip('\n').split('=', 1)
        ENV[k] = v.strip("'")
SLUG, BASE = ENV['GATE_SLUG'], os.environ.get('SEED_BASE', 'http://127.0.0.1:' + ENV['GATE_PORT'])
SIGN = os.path.join(HERE, 'aether/gate/console_sign.py')
DIRECT = 'SEED_BASE' in os.environ
if DIRECT:
    os.environ.setdefault('SEED_ORG', 'solar-design-example')
else:
    OWNER = json.load(open('/mnt/nvme4t5/aether/planned-runtime/_n3/email_orgs.json'))
    _o = next(iter(OWNER.values()))
    os.environ.setdefault('SEED_ORG', _o['o'])
    os.environ.setdefault('SEED_USER', _o['u'])
    os.environ.setdefault('SEED_EMAIL', next(iter(OWNER)).replace('@', '%40'))


def call(method, path, body=None, ok=(200, 201, 202, 204), quiet=False):
    if DIRECT:
        hdr = {'X-Org-Id': os.environ['SEED_ORG']}
        if path.startswith('/api/'):
            path = path[4:]
    else:
        out = subprocess.run([sys.executable, SIGN, SLUG, method, path], capture_output=True, text=True, check=True).stdout.split('\n')
        hdr = {}
        for i in range(0, len(out) - 1, 2):
            if out[i] == '-H':
                k, v = out[i + 1].split(': ', 1)
                hdr[k] = v
    hdr['Accept'] = 'application/json'
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        hdr['Content-Type'] = 'application/json'
    req = urllib.request.Request(BASE + path, data=data, headers=hdr, method=method)
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            raw = r.read()
            st = r.status
    except urllib.error.HTTPError as e:
        raw, st = e.read(), e.code
    try:
        j = json.loads(raw or b'null')
    except ValueError:
        j = raw.decode(errors='replace')
    if st not in ok:
        msg = '%s %s -> %s %s' % (method, path, st, str(j)[:400])
        if quiet:
            print('  skip:', msg)
            return None
        raise SystemExit(msg)
    return j

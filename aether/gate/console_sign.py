#!/usr/bin/env python3
"""Print curl -H arguments that reproduce the console's signed /apps hand-off for METHOD PATH (test helper).
Usage: console_sign.py <slug> <METHOD> <path?query> [org-uuid] [user-uuid]. Reads the console signing key file."""
import hashlib, hmac, os, sys, time
slug, method, path = sys.argv[1:4]
org = sys.argv[4] if len(sys.argv) > 4 else os.environ.get("SEED_ORG", "11111111-2222-4333-8444-555555555555")
usr = sys.argv[5] if len(sys.argv) > 5 else os.environ.get("SEED_USER", "66666666-7777-4888-9999-aaaaaaaaaaaa")
key = os.environ.get('AETHER_CONSOLE_KEY') or open(os.environ.get('AETHER_CONSOLE_KEY_FILE', '/mnt/nvme4t6/aether/console/runtime/signing-key')).read().strip()
ts = str(int(time.time()))
sig = hmac.new(key.encode(), '\n'.join(['v1', slug, method, path, ts, org, usr]).encode(), hashlib.sha256).hexdigest()
for k, v in (('X-Aether-Org', org), ('X-Aether-User', usr), ('X-Aether-Product', slug), ('X-Aether-Timestamp', ts),
             ('X-Aether-Sig', sig), ('X-Aether-User-Email', os.environ.get('SEED_EMAIL', 'e2e%40aether.local')), ('X-Aether-Prefix', '/apps/' + slug)):
    print('-H\n%s: %s' % (k, v))

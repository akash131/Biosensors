# Aether gate adapter for owner APIs that take a server API key + tenant header: the key comes from a mode-600 file
# in the product runtime, the tenant is the verified Aether organization (never the browser's value).
# Config: APIKEY_FILE, APIKEY_HEADER (default X-API-Key), TENANT_HEADER (default X-Tenant-ID)
import os as _os
_KEY = open(_os.environ['APIKEY_FILE']).read().strip()


async def upstream_headers(ident, http):
    return {_os.environ.get('APIKEY_HEADER', 'X-API-Key'): _KEY, _os.environ.get('TENANT_HEADER', 'X-Tenant-ID'): ident.get('o', '')}

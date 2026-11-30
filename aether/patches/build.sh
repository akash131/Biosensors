#!/usr/bin/env bash
# Copies the owner library (src/biosensors) to $RUNTIME/build/src and appends two fixes there; the owner tree is not
# changed. 1) biosensors.export does not export get_exporter, which the owner REST server imports for /export.
# 2) AnalyticsEngine compares reading timestamps with naive datetimes; a reading stored with a UTC offset makes every
# analytics call fail, so timestamps are converted to local naive time on read.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"; set -a; . "$HERE/deploy/aether.env"; set +a
mkdir -p $RUNTIME/build; cp -a $HERE/src $RUNTIME/build/
cat >> $RUNTIME/build/src/biosensors/export/__init__.py <<'PY'

from biosensors.export.base import get_exporter  # Aether build fix: used by biosensors.api.server
PY
cat >> $RUNTIME/build/src/biosensors/analytics/engine.py <<'PY'


# Aether build fix: compare readings with an offset as local naive times
_aether_orig_get_timestamp = AnalyticsEngine._get_timestamp


def _aether_get_timestamp(self, reading):
    ts = _aether_orig_get_timestamp(self, reading)
    return ts.astimezone().replace(tzinfo=None) if ts is not None and ts.tzinfo is not None else ts


AnalyticsEngine._get_timestamp = _aether_get_timestamp
PY
echo "build ready: $RUNTIME/build/src"

#!/usr/bin/env bash
# deploy/run.sh start|stop|status — starts Postgres (own cluster), the owner's backend, and the Aether gate.
# Builds nothing. Config: deploy/aether.env (no secrets). Secrets: $RUNTIME/secrets.env (mode 600, outside git).
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; export HERE
set -a; . "$HERE/deploy/aether.env"; [ -r "$RUNTIME/secrets.env" ] && . "$RUNTIME/secrets.env"; [ -r "$HERE/aether/.meter.env" ] && . "$HERE/aether/.meter.env"; set +a
PG_SOCK=${PG_SOCK:-$RUNTIME/sock}; mkdir -p "$PG_SOCK"
PGBIN=${PGBIN:-/usr/lib/postgresql/14/bin}
mkdir -p "$RUNTIME/run" "$RUNTIME/logs"
export TMPDIR="$RUNTIME/tmp"; mkdir -p "$TMPDIR"

alive() { [ -s "$RUNTIME/run/$1.pid" ] && kill -0 "$(cat "$RUNTIME/run/$1.pid")" 2>/dev/null; }
wait_port() { for _ in $(seq 1 ${2:-90}); do (exec 3<>/dev/tcp/127.0.0.1/$1) 2>/dev/null && return 0; sleep 1; done; return 1; }
launch() { # name dir cmd...
  local n=$1 d=$2; shift 2
  if alive "$n"; then echo "$n already running"; return; fi
  : >"$RUNTIME/run/$n.pid"
  (cd "$d" && PIDF="$RUNTIME/run/$n.pid" setsid nohup bash -c 'echo $$ >"$PIDF"; exec "$@"' _ "$@" >>"$RUNTIME/logs/$n.log" 2>&1 &) </dev/null >/dev/null 2>&1
  for _ in $(seq 1 20); do [ -s "$RUNTIME/run/$n.pid" ] && break; sleep 0.2; done
}

# Port pre-check: our ports sit in the ephemeral range (32768-60999). Report any port held by a socket
# that is not one of our own listeners, so a steal is visible before the retry loops start.
port_check() {
  local p bad=0
  for p in ${PG_PORT:-} $GATE_PORT ${BACKEND_PORT:-} ${BACKEND2_PORT:-} ${BACKEND3_PORT:-} ${BACKEND4_PORT:-} ${BACKEND5_PORT:-} ${BACKEND6_PORT:-}; do
    [ -n "$p" ] || continue
    if ss -tan "( sport = :$p )" 2>/dev/null | grep -v LISTEN | grep -q ESTAB && ! ss -ltn "( sport = :$p )" | grep -q LISTEN; then
      echo "[run.sh] WARNING :$p is held by an outgoing ephemeral socket (not a listener); will retry until it is freed"; bad=1
    fi
  done
  return 0
}

start() {
  port_check
  if [ -n "${PG_DATA:-}" ]; then
    if ! "$PGBIN/pg_ctl" -D "$PG_DATA" status >/dev/null 2>&1; then
      # retry: the port can be briefly held by an ephemeral client socket (range 32768-60999 overlaps ours)
      for i in $(seq 20); do "$PGBIN/pg_ctl" -D "$PG_DATA" -o "-p $PG_PORT -k $PG_SOCK -c listen_addresses=127.0.0.1" -l "$RUNTIME/logs/pg.log" -w start >/dev/null && break; sleep 3; done
    fi
  fi
  for n in backend backend2 backend3 backend4 backend5 backend6; do
    v=$(echo "$n" | tr a-z A-Z); cmd_var="${v}_CMD"; dir_var="${v}_DIR"; port_var="${v}_PORT"
    [ -n "${!cmd_var:-}" ] || continue
    # retry loop: ports in this range can be briefly held by ephemeral client sockets (EADDRINUSE)
    launch "$n" "$HERE/${!dir_var:-.}" bash -c 'for i in $(seq 40); do bash -c "$0"; echo "[run.sh] exited $?, restarting in 3s"; sleep 3; done' "${!cmd_var}"
    wait_port "${!port_var}" 240 || { echo "$n did not open :${!port_var}"; tail -20 "$RUNTIME/logs/$n.log"; exit 1; }
  done
  launch gate "$HERE" bash -c 'for i in $(seq 40); do "$0" "$1"; echo "[run.sh] gate exited $?, restarting in 3s"; sleep 3; done' "${GATE_PYTHON:-python3}" "$HERE/aether/gate/aether_gate.py"
  wait_port "$GATE_PORT" 30 || { echo "gate did not open :$GATE_PORT"; tail -20 "$RUNTIME/logs/gate.log"; exit 1; }
  echo "started $GATE_SLUG: http://127.0.0.1:$GATE_PORT/"
}

stop() {
  for n in gate backend6 backend5 backend4 backend3 backend2 backend; do
    if alive "$n"; then
      pid=$(cat "$RUNTIME/run/$n.pid"); kill -- "-$pid" 2>/dev/null || kill "$pid"
      for _ in $(seq 1 50); do kill -0 "$pid" 2>/dev/null || break; sleep 0.2; done
      : >"$RUNTIME/run/$n.pid"; echo "stopped $n"
    fi
  done
  if [ -n "${PG_DATA:-}" ] && "$PGBIN/pg_ctl" -D "$PG_DATA" status >/dev/null 2>&1; then "$PGBIN/pg_ctl" -D "$PG_DATA" -m fast stop >/dev/null; echo "stopped postgres"; fi
}

status() {
  for n in backend backend2 backend3 backend4 backend5 backend6 gate; do alive "$n" && echo "$n: running (pid $(cat "$RUNTIME/run/$n.pid"))" || echo "$n: stopped"; done
  [ -n "${PG_DATA:-}" ] && { "$PGBIN/pg_ctl" -D "$PG_DATA" status >/dev/null 2>&1 && echo "postgres: running :$PG_PORT" || echo "postgres: stopped"; }
  curl -s -m 5 "http://127.0.0.1:$GATE_PORT/readyz" || true; echo
}

case "${1:-status}" in start) start ;; stop) stop ;; restart) stop; start ;; status) status ;; *) echo "usage: $0 start|stop|status"; exit 2 ;; esac

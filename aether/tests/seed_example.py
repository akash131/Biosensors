#!/usr/bin/env python3
"""Seed seven days of one person's remote-monitoring data through the owner REST API (via the Aether gate):
CGM glucose every 30 minutes with meal peaks, pulse oximetry, twice-daily blood pressure, daily single-lead ECG
rhythm strips and spirometry. Idempotent: skips when glucose readings already exist."""
import sys, os, math, random, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from seedlib import call

have = call('GET', '/readings/glucose?limit=1', quiet=True) or {}
if have.get('count'):
    print('already seeded'); sys.exit(0)
rnd = random.Random(20261129)
now = dt.datetime.now().replace(second=0, microsecond=0)
start = now - dt.timedelta(days=7)
t = start; n = 0
while t <= now:
    h = t.hour + t.minute / 60
    meal = sum(55 * math.exp(-((h - m) ** 2) / 1.2) for m in (8, 13, 19.5))
    g = 105 + meal + 12 * math.sin(h / 24 * 2 * math.pi) + rnd.gauss(0, 8) - (28 if 3 <= h < 4 and t.day % 3 == 0 else 0)
    trend = 'rising' if 7.5 < h % 24 < 8.5 or 12.5 < h < 13.5 else 'flat'
    call('POST', '/readings/glucose', {'value': round(g), 'unit': 'mg/dL', 'trend': trend, 'timestamp': t.isoformat(), 'device': 'CGM sensor (14-day)'}, quiet=True); n += 1
    if t.minute == 0 and t.hour % 2 == 0:
        call('POST', '/readings/oximeter', {'spo2': round(96 + rnd.gauss(0, 1.1) - (3 if 2 <= t.hour <= 4 else 0)), 'pulse_rate': round(68 + rnd.gauss(0, 4) + (14 if 17 <= t.hour <= 18 else 0)),
             'perfusion_index': round(2.5 + rnd.gauss(0, 0.4), 2), 'timestamp': t.isoformat()}, quiet=True); n += 1
    if t.minute == 0 and t.hour in (7, 21):
        call('POST', '/readings/blood_pressure', {'systolic': round(132 + rnd.gauss(0, 6) + (6 if t.hour == 7 else 0)), 'diastolic': round(84 + rnd.gauss(0, 4)),
             'pulse': round(70 + rnd.gauss(0, 4)), 'position': 'seated', 'arm': 'left', 'timestamp': t.isoformat()}, quiet=True); n += 1
    if t.minute == 0 and t.hour == 9:
        call('POST', '/readings/ecg', {'heart_rate': round(66 + rnd.gauss(0, 3)), 'rhythm': 'normal_sinus_rhythm', 'classification': 'normal', 'duration_seconds': 30,
             'pr_interval_ms': 162, 'qrs_duration_ms': 92, 'qt_interval_ms': 398, 'timestamp': t.isoformat()}, quiet=True); n += 1
        call('POST', '/readings/spirometer', {'fev1': round(2.9 + rnd.gauss(0, 0.08), 2), 'fvc': round(3.8 + rnd.gauss(0, 0.08), 2), 'pef': round(7.1 + rnd.gauss(0, 0.3), 2),
             'fev1_percent_predicted': round(86 + rnd.gauss(0, 2), 1), 'timestamp': t.isoformat()}, quiet=True); n += 1
    t += dt.timedelta(minutes=30)
print('readings posted:', n)

"""Main CLI entry point for biosensors."""

import argparse
import asyncio
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        prog='biosensors',
        description='Biosensors - Unified biosensor device management'
    )
    parser.add_argument('--version', action='version', version='biosensors 0.1.0')

    subparsers = parser.add_subparsers(dest='command', help='Commands')

    # Discover command
    discover_parser = subparsers.add_parser('discover', help='Discover biosensor devices')
    discover_parser.add_argument('--timeout', type=float, default=10.0, help='Scan timeout')
    discover_parser.add_argument('--type', choices=['glucose', 'oximeter', 'ecg', 'blood_pressure', 'spirometer'],
                                 help='Filter by sensor type')

    # Connect command
    connect_parser = subparsers.add_parser('connect', help='Connect to a device')
    connect_parser.add_argument('device_id', help='Device ID or address')
    connect_parser.add_argument('--type', required=True, choices=['glucose', 'oximeter', 'ecg', 'blood_pressure', 'spirometer'])

    # Read command
    read_parser = subparsers.add_parser('read', help='Read from connected device')
    read_parser.add_argument('--type', required=True, choices=['glucose', 'oximeter', 'ecg', 'blood_pressure', 'spirometer'])
    read_parser.add_argument('--output', '-o', help='Output file')
    read_parser.add_argument('--format', choices=['json', 'csv'], default='json')

    # Monitor command
    monitor_parser = subparsers.add_parser('monitor', help='Continuous monitoring')
    monitor_parser.add_argument('--type', required=True, choices=['glucose', 'oximeter', 'ecg', 'blood_pressure', 'spirometer'])
    monitor_parser.add_argument('--duration', type=int, default=60, help='Duration in seconds')
    monitor_parser.add_argument('--interval', type=float, default=1.0, help='Reading interval')

    # Export command
    export_parser = subparsers.add_parser('export', help='Export stored data')
    export_parser.add_argument('--format', choices=['csv', 'json', 'fhir', 'hl7'], default='json')
    export_parser.add_argument('--type', choices=['glucose', 'oximeter', 'ecg', 'blood_pressure', 'spirometer'])
    export_parser.add_argument('--output', '-o', required=True, help='Output file')
    export_parser.add_argument('--days', type=int, default=7, help='Days of data to export')

    # Analyze command
    analyze_parser = subparsers.add_parser('analyze', help='Analyze stored data')
    analyze_parser.add_argument('--type', choices=['glucose', 'oximeter', 'ecg', 'blood_pressure', 'spirometer'])
    analyze_parser.add_argument('--days', type=int, default=14, help='Days to analyze')

    # Server command
    server_parser = subparsers.add_parser('server', help='Start REST API server')
    server_parser.add_argument('--host', default='127.0.0.1', help='Host to bind')
    server_parser.add_argument('--port', type=int, default=8000, help='Port to bind')

    args = parser.parse_args()

    if args.command is None:
        parser.print_help()
        return

    try:
        asyncio.run(run_command(args))
    except KeyboardInterrupt:
        print("\nInterrupted")
        sys.exit(1)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


async def run_command(args):
    """Run the appropriate command."""
    if args.command == 'discover':
        await cmd_discover(args)
    elif args.command == 'connect':
        await cmd_connect(args)
    elif args.command == 'read':
        await cmd_read(args)
    elif args.command == 'monitor':
        await cmd_monitor(args)
    elif args.command == 'export':
        await cmd_export(args)
    elif args.command == 'analyze':
        await cmd_analyze(args)
    elif args.command == 'server':
        await cmd_server(args)


async def cmd_discover(args):
    """Discover devices."""
    from biosensors.transport.discovery import DeviceDiscovery

    print("Scanning for biosensor devices...")
    discovery = DeviceDiscovery()

    def on_device(device):
        print(f"  Found: {device.name} ({device.address}) - {device.sensor_type or 'unknown'}")

    discovery.on_device_discovered(on_device)

    devices = await discovery.start_discovery(
        duration=args.timeout,
        sensor_types=[args.type] if args.type else None
    )

    print(f"\nDiscovered {len(devices)} device(s)")
    for device in devices:
        print(f"  {device.device_id}: {device.name}")
        print(f"    Type: {device.sensor_type or 'Unknown'}")
        print(f"    Manufacturer: {device.manufacturer or 'Unknown'}")
        if device.rssi:
            print(f"    Signal: {device.signal_quality} ({device.rssi} dBm)")


async def cmd_connect(args):
    """Connect to a device."""
    from biosensors import (
        ContinuousGlucoseMonitor, PulseOximeter, ECGMonitor,
        BloodPressureMonitor, Spirometer
    )

    sensor_classes = {
        'glucose': ContinuousGlucoseMonitor,
        'oximeter': PulseOximeter,
        'ecg': ECGMonitor,
        'blood_pressure': BloodPressureMonitor,
        'spirometer': Spirometer,
    }

    SensorClass = sensor_classes[args.type]
    sensor = SensorClass()

    print(f"Connecting to {args.device_id}...")
    if sensor.connect():
        print(f"Connected to {sensor.name}")
        print(f"  Device ID: {sensor.device_id}")
        print(f"  Status: {sensor.status.value}")
    else:
        print("Connection failed")


async def cmd_read(args):
    """Read from a sensor."""
    from biosensors import (
        ContinuousGlucoseMonitor, PulseOximeter, ECGMonitor,
        BloodPressureMonitor, Spirometer
    )

    sensor_classes = {
        'glucose': ContinuousGlucoseMonitor,
        'oximeter': PulseOximeter,
        'ecg': ECGMonitor,
        'blood_pressure': BloodPressureMonitor,
        'spirometer': Spirometer,
    }

    SensorClass = sensor_classes[args.type]
    sensor = SensorClass()

    sensor.connect()
    reading = sensor.read()
    sensor.disconnect()

    if reading:
        data = reading.to_dict()
        output = json.dumps(data, indent=2, default=str)

        if args.output:
            Path(args.output).write_text(output)
            print(f"Reading saved to {args.output}")
        else:
            print(output)
    else:
        print("No reading available")


async def cmd_monitor(args):
    """Continuous monitoring."""
    from biosensors import (
        ContinuousGlucoseMonitor, PulseOximeter, ECGMonitor,
        BloodPressureMonitor, Spirometer
    )

    sensor_classes = {
        'glucose': ContinuousGlucoseMonitor,
        'oximeter': PulseOximeter,
        'ecg': ECGMonitor,
        'blood_pressure': BloodPressureMonitor,
        'spirometer': Spirometer,
    }

    SensorClass = sensor_classes[args.type]
    sensor = SensorClass()

    print(f"Starting {args.duration}s monitoring...")
    sensor.connect()

    readings = []
    start_time = datetime.now()

    while (datetime.now() - start_time).total_seconds() < args.duration:
        reading = sensor.read()
        if reading:
            readings.append(reading)
            data = reading.to_dict()
            print(f"[{datetime.now().strftime('%H:%M:%S')}] {_format_reading(args.type, data)}")
        await asyncio.sleep(args.interval)

    sensor.disconnect()
    print(f"\nCollected {len(readings)} readings")


def _format_reading(sensor_type: str, data: dict) -> str:
    """Format reading for display."""
    if sensor_type == 'glucose':
        return f"Glucose: {data.get('value', 'N/A')} {data.get('unit', '')}"
    elif sensor_type == 'oximeter':
        return f"SpO2: {data.get('spo2', 'N/A')}%, Pulse: {data.get('pulse_rate', 'N/A')} bpm"
    elif sensor_type == 'blood_pressure':
        return f"BP: {data.get('systolic', 'N/A')}/{data.get('diastolic', 'N/A')} mmHg"
    elif sensor_type == 'ecg':
        return f"HR: {data.get('heart_rate', 'N/A')} bpm, Rhythm: {data.get('rhythm', 'N/A')}"
    elif sensor_type == 'spirometer':
        return f"FVC: {data.get('fvc', 'N/A')}L, FEV1: {data.get('fev1', 'N/A')}L"
    return json.dumps(data)


async def cmd_export(args):
    """Export data."""
    from biosensors.storage import SQLiteStorage, ReadingStore
    from biosensors.export import get_exporter, ExportFormat

    format_map = {
        'csv': ExportFormat.CSV,
        'json': ExportFormat.JSON,
        'fhir': ExportFormat.FHIR_JSON,
        'hl7': ExportFormat.HL7_V2,
    }

    storage = SQLiteStorage()
    store = ReadingStore(storage)
    await store.initialize()

    end_time = datetime.now()
    start_time = end_time - timedelta(days=args.days)

    readings = await store.get_all_readings(
        start_time=start_time,
        end_time=end_time
    )

    exporter = get_exporter(format_map[args.format])
    output_path = exporter.export_to_file(readings, args.output, args.type)

    await store.close()
    print(f"Exported {len(readings)} readings to {output_path}")


async def cmd_analyze(args):
    """Analyze data."""
    from biosensors.storage import SQLiteStorage, ReadingStore
    from biosensors.analytics import AnalyticsEngine, InsightEngine
    from biosensors.analytics.engine import AnalyticsPeriod

    storage = SQLiteStorage()
    store = ReadingStore(storage)
    await store.initialize()

    end_time = datetime.now()
    start_time = end_time - timedelta(days=args.days)
    period = AnalyticsPeriod(start=start_time, end=end_time, name=f"Last {args.days} days")

    engine = AnalyticsEngine()

    # Load readings
    for reading_type in ['glucose', 'oximeter', 'ecg', 'blood_pressure', 'spirometer']:
        if args.type and args.type != reading_type:
            continue
        query_method = getattr(store, f'get_{reading_type}_readings')
        readings = await query_method(start_time=start_time, end_time=end_time)
        if readings:
            engine.add_readings(reading_type, readings)

    summary = engine.get_summary(period)

    print(f"Analytics Summary ({args.days} days)")
    print("=" * 50)
    print(json.dumps(summary, indent=2, default=str))

    # Generate insights
    insight_engine = InsightEngine()

    if 'glucose' in summary:
        insight_engine.analyze_glucose(summary['glucose'])
    if 'cardiovascular' in summary:
        insight_engine.analyze_cardiovascular(summary['cardiovascular'])
    if 'respiratory' in summary:
        insight_engine.analyze_respiratory(summary['respiratory'])

    if insight_engine.insights:
        print("\nHealth Insights")
        print("-" * 50)
        for insight in insight_engine.insights:
            print(f"\n[{insight.severity.value.upper()}] {insight.title}")
            print(f"  {insight.description}")
            if insight.recommendations:
                print("  Recommendations:")
                for rec in insight.recommendations[:3]:
                    print(f"    • {rec}")

    await store.close()


async def cmd_server(args):
    """Start REST API server."""
    print(f"Starting biosensors API server on {args.host}:{args.port}")
    print("Use Ctrl+C to stop")

    # Would use uvicorn or similar to run the FastAPI app
    # from biosensors.api import app
    # import uvicorn
    # uvicorn.run(app, host=args.host, port=args.port)

    print("\nNote: API server requires additional dependencies (fastapi, uvicorn)")
    print("Install with: pip install biosensors[api]")


def cli():
    """CLI entry point for console_scripts."""
    main()


if __name__ == '__main__':
    main()

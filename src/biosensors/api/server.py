"""FastAPI REST API server for biosensors."""

from datetime import datetime, timedelta
from typing import Any, Optional

# FastAPI would be imported in production
# from fastapi import FastAPI, HTTPException, Query
# from pydantic import BaseModel


def create_app():
    """Create FastAPI application."""
    try:
        from fastapi import FastAPI, HTTPException, Query
        from fastapi.middleware.cors import CORSMiddleware
    except ImportError:
        raise ImportError(
            "FastAPI is required for the API server. "
            "Install with: pip install biosensors[api]"
        )

    app = FastAPI(
        title="Biosensors API",
        description="REST API for biosensor data management",
        version="0.1.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Storage instance
    from biosensors.storage import SQLiteStorage, ReadingStore
    storage = SQLiteStorage()
    store = ReadingStore(storage)

    @app.on_event("startup")
    async def startup():
        await store.initialize()

    @app.on_event("shutdown")
    async def shutdown():
        await store.close()

    # Health check
    @app.get("/health")
    async def health():
        return {"status": "healthy", "timestamp": datetime.now().isoformat()}

    # Readings endpoints
    @app.get("/readings/{reading_type}")
    async def get_readings(
        reading_type: str,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        limit: int = Query(100, le=1000),
        device_id: Optional[str] = None
    ):
        query_methods = {
            'glucose': store.get_glucose_readings,
            'oximeter': store.get_oximeter_readings,
            'ecg': store.get_ecg_readings,
            'blood_pressure': store.get_blood_pressure_readings,
            'spirometer': store.get_spirometer_readings,
        }

        if reading_type not in query_methods:
            raise HTTPException(status_code=400, detail="Invalid reading type")

        readings = await query_methods[reading_type](
            start_time=start_time,
            end_time=end_time,
            device_id=device_id,
            limit=limit
        )

        return {"readings": readings, "count": len(readings)}

    @app.get("/readings/{reading_type}/latest")
    async def get_latest_reading(reading_type: str, device_id: Optional[str] = None):
        from biosensors.storage.base import ReadingType

        type_map = {
            'glucose': ReadingType.GLUCOSE,
            'oximeter': ReadingType.OXIMETER,
            'ecg': ReadingType.ECG,
            'blood_pressure': ReadingType.BLOOD_PRESSURE,
            'spirometer': ReadingType.SPIROMETER,
        }

        if reading_type not in type_map:
            raise HTTPException(status_code=400, detail="Invalid reading type")

        reading = await store.get_latest(type_map[reading_type], device_id)

        if reading is None:
            raise HTTPException(status_code=404, detail="No reading found")

        return reading

    @app.post("/readings/{reading_type}")
    async def save_reading(reading_type: str, reading: dict):
        save_methods = {
            'glucose': store.save_glucose,
            'oximeter': store.save_oximeter,
            'ecg': store.save_ecg,
            'blood_pressure': store.save_blood_pressure,
            'spirometer': store.save_spirometer,
        }

        if reading_type not in save_methods:
            raise HTTPException(status_code=400, detail="Invalid reading type")

        reading_id = await save_methods[reading_type](reading)
        return {"reading_id": reading_id}

    # Analytics endpoints
    @app.get("/analytics/summary")
    async def get_analytics_summary(days: int = Query(14, le=90)):
        from biosensors.analytics import AnalyticsEngine
        from biosensors.analytics.engine import AnalyticsPeriod

        end_time = datetime.now()
        start_time = end_time - timedelta(days=days)
        period = AnalyticsPeriod(start=start_time, end=end_time)

        engine = AnalyticsEngine()

        for reading_type in ['glucose', 'oximeter', 'ecg', 'blood_pressure', 'spirometer']:
            query_method = getattr(store, f'get_{reading_type}_readings')
            readings = await query_method(start_time=start_time, end_time=end_time)
            if readings:
                engine.add_readings(reading_type, readings)

        return engine.get_summary(period)

    @app.get("/analytics/insights")
    async def get_insights(days: int = Query(14, le=90)):
        from biosensors.analytics import InsightEngine, AnalyticsEngine
        from biosensors.analytics.engine import AnalyticsPeriod

        end_time = datetime.now()
        start_time = end_time - timedelta(days=days)
        period = AnalyticsPeriod(start=start_time, end=end_time)

        engine = AnalyticsEngine()

        for reading_type in ['glucose', 'oximeter', 'ecg', 'blood_pressure', 'spirometer']:
            query_method = getattr(store, f'get_{reading_type}_readings')
            readings = await query_method(start_time=start_time, end_time=end_time)
            if readings:
                engine.add_readings(reading_type, readings)

        summary = engine.get_summary(period)
        insight_engine = InsightEngine()

        if 'glucose' in summary:
            insight_engine.analyze_glucose(summary['glucose'])
        if 'cardiovascular' in summary:
            insight_engine.analyze_cardiovascular(summary['cardiovascular'])
        if 'respiratory' in summary:
            insight_engine.analyze_respiratory(summary['respiratory'])

        return {
            "insights": [i.to_dict() for i in insight_engine.insights],
            "summary": insight_engine.get_summary(),
        }

    # Alerts endpoints
    @app.get("/alerts")
    async def get_alerts(severity: Optional[str] = None, unresolved: bool = True):
        # Would return active alerts
        return {"alerts": [], "count": 0}

    # Devices endpoints
    @app.get("/devices")
    async def get_devices():
        if hasattr(storage, 'get_devices'):
            devices = await storage.get_devices()
            return {"devices": devices}
        return {"devices": []}

    @app.get("/devices/discover")
    async def discover_devices(timeout: float = Query(10.0, le=60)):
        from biosensors.transport.discovery import DeviceDiscovery

        discovery = DeviceDiscovery()
        devices = await discovery.start_discovery(duration=timeout)

        return {
            "devices": [
                {
                    "device_id": d.device_id,
                    "name": d.name,
                    "sensor_type": d.sensor_type,
                    "manufacturer": d.manufacturer,
                    "signal_quality": d.signal_quality,
                }
                for d in devices
            ]
        }

    # Export endpoints
    @app.get("/export/{reading_type}")
    async def export_readings(
        reading_type: str,
        format: str = Query("json", regex="^(json|csv|fhir|hl7)$"),
        days: int = Query(7, le=90)
    ):
        from biosensors.export import get_exporter, ExportFormat

        format_map = {
            'csv': ExportFormat.CSV,
            'json': ExportFormat.JSON,
            'fhir': ExportFormat.FHIR_JSON,
            'hl7': ExportFormat.HL7_V2,
        }

        end_time = datetime.now()
        start_time = end_time - timedelta(days=days)

        query_method = getattr(store, f'get_{reading_type}_readings', None)
        if not query_method:
            raise HTTPException(status_code=400, detail="Invalid reading type")

        readings = await query_method(start_time=start_time, end_time=end_time)
        exporter = get_exporter(format_map[format])
        data = exporter.export(readings, reading_type)

        from fastapi.responses import Response
        return Response(
            content=data,
            media_type=exporter.mime_type,
            headers={
                "Content-Disposition": f"attachment; filename=biosensors_{reading_type}{exporter.file_extension}"
            }
        )

    # Stats endpoint
    @app.get("/stats")
    async def get_stats():
        stats = await store.get_stats()
        return {
            "total_readings": stats.total_readings,
            "readings_by_type": stats.readings_by_type,
            "oldest_reading": stats.oldest_reading.isoformat() if stats.oldest_reading else None,
            "newest_reading": stats.newest_reading.isoformat() if stats.newest_reading else None,
            "storage_size_bytes": stats.storage_size_bytes,
        }

    return app


# Create default app instance
try:
    app = create_app()
except ImportError:
    app = None

"""SQLite storage backend for biosensor data."""

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Optional
import asyncio

from biosensors.storage.base import StorageBackend, StorageQuery, StorageStats, ReadingType


class SQLiteStorage(StorageBackend):
    """
    SQLite-based storage backend.

    Provides persistent storage for biosensor readings with full query support.
    """

    def __init__(self, db_path: str = "biosensors.db"):
        self._db_path = Path(db_path)
        self._conn: Optional[sqlite3.Connection] = None

    async def initialize(self) -> None:
        """Initialize database and create tables."""
        self._conn = sqlite3.connect(str(self._db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row

        cursor = self._conn.cursor()

        # Create readings table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS readings (
                id TEXT PRIMARY KEY,
                reading_type TEXT NOT NULL,
                device_id TEXT,
                timestamp DATETIME NOT NULL,
                data JSON NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Create indexes
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_readings_type
            ON readings(reading_type)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_readings_timestamp
            ON readings(timestamp)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_readings_device
            ON readings(device_id)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_readings_type_timestamp
            ON readings(reading_type, timestamp)
        """)

        # Create devices table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS devices (
                device_id TEXT PRIMARY KEY,
                name TEXT,
                device_type TEXT,
                manufacturer TEXT,
                model TEXT,
                last_seen DATETIME,
                metadata JSON
            )
        """)

        self._conn.commit()

    async def close(self) -> None:
        """Close database connection."""
        if self._conn:
            self._conn.close()
            self._conn = None

    async def save(
        self,
        reading_type: ReadingType,
        reading: Any,
        device_id: Optional[str] = None
    ) -> str:
        """Save a reading to the database."""
        if not self._conn:
            raise RuntimeError("Storage not initialized")

        # Get reading data
        if hasattr(reading, 'to_dict'):
            data = reading.to_dict()
        elif hasattr(reading, '__dict__'):
            data = {k: v for k, v in reading.__dict__.items() if not k.startswith('_')}
        else:
            data = dict(reading)

        reading_id = data.get('reading_id') or self._generate_id()
        timestamp = data.get('timestamp')
        if isinstance(timestamp, str):
            timestamp = datetime.fromisoformat(timestamp)
        elif timestamp is None:
            timestamp = datetime.now()

        # Use device_id from reading if not provided
        if device_id is None:
            device_id = data.get('device_id')

        cursor = self._conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO readings (id, reading_type, device_id, timestamp, data)
            VALUES (?, ?, ?, ?, ?)
        """, (
            reading_id,
            reading_type.value,
            device_id,
            timestamp.isoformat(),
            json.dumps(data, default=str)
        ))
        self._conn.commit()

        return reading_id

    async def save_batch(
        self,
        reading_type: ReadingType,
        readings: list[Any],
        device_id: Optional[str] = None
    ) -> list[str]:
        """Save multiple readings in a batch."""
        if not self._conn:
            raise RuntimeError("Storage not initialized")

        ids = []
        cursor = self._conn.cursor()

        for reading in readings:
            if hasattr(reading, 'to_dict'):
                data = reading.to_dict()
            elif hasattr(reading, '__dict__'):
                data = {k: v for k, v in reading.__dict__.items() if not k.startswith('_')}
            else:
                data = dict(reading)

            reading_id = data.get('reading_id') or self._generate_id()
            timestamp = data.get('timestamp')
            if isinstance(timestamp, str):
                timestamp = datetime.fromisoformat(timestamp)
            elif timestamp is None:
                timestamp = datetime.now()

            dev_id = device_id or data.get('device_id')

            cursor.execute("""
                INSERT OR REPLACE INTO readings (id, reading_type, device_id, timestamp, data)
                VALUES (?, ?, ?, ?, ?)
            """, (
                reading_id,
                reading_type.value,
                dev_id,
                timestamp.isoformat(),
                json.dumps(data, default=str)
            ))
            ids.append(reading_id)

        self._conn.commit()
        return ids

    async def get(self, reading_id: str) -> Optional[dict]:
        """Get a reading by ID."""
        if not self._conn:
            raise RuntimeError("Storage not initialized")

        cursor = self._conn.cursor()
        cursor.execute("""
            SELECT * FROM readings WHERE id = ?
        """, (reading_id,))

        row = cursor.fetchone()
        if row:
            return self._row_to_dict(row)
        return None

    async def query(self, query: StorageQuery) -> list[dict]:
        """Query readings based on criteria."""
        if not self._conn:
            raise RuntimeError("Storage not initialized")

        sql = "SELECT * FROM readings WHERE 1=1"
        params = []

        if query.reading_type:
            sql += " AND reading_type = ?"
            params.append(query.reading_type.value)

        if query.device_id:
            sql += " AND device_id = ?"
            params.append(query.device_id)

        if query.start_time:
            sql += " AND timestamp >= ?"
            params.append(query.start_time.isoformat())

        if query.end_time:
            sql += " AND timestamp <= ?"
            params.append(query.end_time.isoformat())

        # Order
        order_dir = "ASC" if query.ascending else "DESC"
        sql += f" ORDER BY {query.order_by} {order_dir}"

        # Pagination
        if query.limit:
            sql += f" LIMIT {query.limit}"
        if query.offset:
            sql += f" OFFSET {query.offset}"

        cursor = self._conn.cursor()
        cursor.execute(sql, params)

        return [self._row_to_dict(row) for row in cursor.fetchall()]

    async def delete(self, reading_id: str) -> bool:
        """Delete a reading."""
        if not self._conn:
            raise RuntimeError("Storage not initialized")

        cursor = self._conn.cursor()
        cursor.execute("DELETE FROM readings WHERE id = ?", (reading_id,))
        self._conn.commit()

        return cursor.rowcount > 0

    async def delete_by_query(self, query: StorageQuery) -> int:
        """Delete readings matching query."""
        if not self._conn:
            raise RuntimeError("Storage not initialized")

        sql = "DELETE FROM readings WHERE 1=1"
        params = []

        if query.reading_type:
            sql += " AND reading_type = ?"
            params.append(query.reading_type.value)

        if query.device_id:
            sql += " AND device_id = ?"
            params.append(query.device_id)

        if query.start_time:
            sql += " AND timestamp >= ?"
            params.append(query.start_time.isoformat())

        if query.end_time:
            sql += " AND timestamp <= ?"
            params.append(query.end_time.isoformat())

        cursor = self._conn.cursor()
        cursor.execute(sql, params)
        self._conn.commit()

        return cursor.rowcount

    async def get_stats(self) -> StorageStats:
        """Get storage statistics."""
        if not self._conn:
            raise RuntimeError("Storage not initialized")

        cursor = self._conn.cursor()

        # Total readings
        cursor.execute("SELECT COUNT(*) FROM readings")
        total = cursor.fetchone()[0]

        # Readings by type
        cursor.execute("""
            SELECT reading_type, COUNT(*) as count
            FROM readings
            GROUP BY reading_type
        """)
        by_type = {row[0]: row[1] for row in cursor.fetchall()}

        # Oldest and newest
        cursor.execute("SELECT MIN(timestamp), MAX(timestamp) FROM readings")
        row = cursor.fetchone()
        oldest = datetime.fromisoformat(row[0]) if row[0] else None
        newest = datetime.fromisoformat(row[1]) if row[1] else None

        # Storage size
        size = self._db_path.stat().st_size if self._db_path.exists() else 0

        return StorageStats(
            total_readings=total,
            readings_by_type=by_type,
            oldest_reading=oldest,
            newest_reading=newest,
            storage_size_bytes=size
        )

    def _row_to_dict(self, row: sqlite3.Row) -> dict:
        """Convert database row to dictionary."""
        data = json.loads(row['data'])
        data['_id'] = row['id']
        data['_reading_type'] = row['reading_type']
        data['_device_id'] = row['device_id']
        data['_stored_at'] = row['created_at']
        return data

    def _generate_id(self) -> str:
        """Generate a unique ID."""
        import uuid
        return str(uuid.uuid4())

    # Device management
    async def save_device(
        self,
        device_id: str,
        name: str,
        device_type: str,
        manufacturer: Optional[str] = None,
        model: Optional[str] = None,
        metadata: Optional[dict] = None
    ) -> None:
        """Save or update device information."""
        if not self._conn:
            raise RuntimeError("Storage not initialized")

        cursor = self._conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO devices
            (device_id, name, device_type, manufacturer, model, last_seen, metadata)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            device_id,
            name,
            device_type,
            manufacturer,
            model,
            datetime.now().isoformat(),
            json.dumps(metadata or {})
        ))
        self._conn.commit()

    async def get_devices(self) -> list[dict]:
        """Get all registered devices."""
        if not self._conn:
            raise RuntimeError("Storage not initialized")

        cursor = self._conn.cursor()
        cursor.execute("SELECT * FROM devices ORDER BY last_seen DESC")

        devices = []
        for row in cursor.fetchall():
            devices.append({
                'device_id': row['device_id'],
                'name': row['name'],
                'device_type': row['device_type'],
                'manufacturer': row['manufacturer'],
                'model': row['model'],
                'last_seen': row['last_seen'],
                'metadata': json.loads(row['metadata'] or '{}')
            })
        return devices

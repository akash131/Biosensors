"""File-based storage backend for biosensor data."""

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Optional
import uuid

from biosensors.storage.base import StorageBackend, StorageQuery, StorageStats, ReadingType


class FileStorage(StorageBackend):
    """
    File-based storage backend using JSON files.

    Organizes readings into directories by type and date.
    Good for simple deployments and data portability.
    """

    def __init__(self, base_path: str = "./biosensor_data"):
        self._base_path = Path(base_path)
        self._index: dict[str, dict] = {}  # In-memory index for fast lookups

    async def initialize(self) -> None:
        """Initialize storage directories."""
        self._base_path.mkdir(parents=True, exist_ok=True)

        # Create type directories
        for reading_type in ReadingType:
            (self._base_path / reading_type.value).mkdir(exist_ok=True)

        # Load index
        await self._load_index()

    async def close(self) -> None:
        """Close storage and save index."""
        await self._save_index()

    async def save(
        self,
        reading_type: ReadingType,
        reading: Any,
        device_id: Optional[str] = None
    ) -> str:
        """Save a reading to file storage."""
        if hasattr(reading, 'to_dict'):
            data = reading.to_dict()
        elif hasattr(reading, '__dict__'):
            data = {k: v for k, v in reading.__dict__.items() if not k.startswith('_')}
        else:
            data = dict(reading)

        reading_id = data.get('reading_id') or str(uuid.uuid4())

        timestamp = data.get('timestamp')
        if isinstance(timestamp, str):
            timestamp = datetime.fromisoformat(timestamp)
        elif timestamp is None:
            timestamp = datetime.now()

        # Organize by date
        date_str = timestamp.strftime("%Y-%m-%d")
        type_dir = self._base_path / reading_type.value / date_str
        type_dir.mkdir(exist_ok=True)

        # Save reading file
        file_path = type_dir / f"{reading_id}.json"
        entry = {
            'id': reading_id,
            'reading_type': reading_type.value,
            'device_id': device_id or data.get('device_id'),
            'timestamp': timestamp.isoformat(),
            'data': data,
            'created_at': datetime.now().isoformat()
        }

        with open(file_path, 'w') as f:
            json.dump(entry, f, indent=2, default=str)

        # Update index
        self._index[reading_id] = {
            'path': str(file_path),
            'reading_type': reading_type.value,
            'device_id': entry['device_id'],
            'timestamp': timestamp.isoformat()
        }

        return reading_id

    async def save_batch(
        self,
        reading_type: ReadingType,
        readings: list[Any],
        device_id: Optional[str] = None
    ) -> list[str]:
        """Save multiple readings."""
        ids = []
        for reading in readings:
            reading_id = await self.save(reading_type, reading, device_id)
            ids.append(reading_id)
        return ids

    async def get(self, reading_id: str) -> Optional[dict]:
        """Get a reading by ID."""
        if reading_id not in self._index:
            return None

        file_path = Path(self._index[reading_id]['path'])
        if not file_path.exists():
            return None

        with open(file_path) as f:
            entry = json.load(f)

        result = entry['data']
        result['_id'] = entry['id']
        result['_reading_type'] = entry['reading_type']
        result['_device_id'] = entry['device_id']
        return result

    async def query(self, query: StorageQuery) -> list[dict]:
        """Query readings based on criteria."""
        results = []

        for reading_id, meta in self._index.items():
            # Filter by type
            if query.reading_type and meta['reading_type'] != query.reading_type.value:
                continue

            # Filter by device
            if query.device_id and meta['device_id'] != query.device_id:
                continue

            # Filter by time range
            ts = datetime.fromisoformat(meta['timestamp'])
            if query.start_time and ts < query.start_time:
                continue
            if query.end_time and ts > query.end_time:
                continue

            # Load full reading
            reading = await self.get(reading_id)
            if reading:
                results.append(reading)

        # Sort
        reverse = not query.ascending
        results.sort(
            key=lambda x: x.get('timestamp', ''),
            reverse=reverse
        )

        # Pagination
        if query.offset:
            results = results[query.offset:]
        if query.limit:
            results = results[:query.limit]

        return results

    async def delete(self, reading_id: str) -> bool:
        """Delete a reading."""
        if reading_id not in self._index:
            return False

        file_path = Path(self._index[reading_id]['path'])
        if file_path.exists():
            file_path.unlink()

        del self._index[reading_id]
        return True

    async def delete_by_query(self, query: StorageQuery) -> int:
        """Delete readings matching query."""
        to_delete = []

        for reading_id, meta in self._index.items():
            if query.reading_type and meta['reading_type'] != query.reading_type.value:
                continue
            if query.device_id and meta['device_id'] != query.device_id:
                continue

            ts = datetime.fromisoformat(meta['timestamp'])
            if query.start_time and ts < query.start_time:
                continue
            if query.end_time and ts > query.end_time:
                continue

            to_delete.append(reading_id)

        for reading_id in to_delete:
            await self.delete(reading_id)

        return len(to_delete)

    async def get_stats(self) -> StorageStats:
        """Get storage statistics."""
        by_type: dict[str, int] = {}
        oldest = None
        newest = None

        for meta in self._index.values():
            reading_type = meta['reading_type']
            by_type[reading_type] = by_type.get(reading_type, 0) + 1

            ts = datetime.fromisoformat(meta['timestamp'])
            if oldest is None or ts < oldest:
                oldest = ts
            if newest is None or ts > newest:
                newest = ts

        # Calculate storage size
        size = 0
        for path in self._base_path.rglob("*.json"):
            size += path.stat().st_size

        return StorageStats(
            total_readings=len(self._index),
            readings_by_type=by_type,
            oldest_reading=oldest,
            newest_reading=newest,
            storage_size_bytes=size
        )

    async def _load_index(self) -> None:
        """Load or rebuild the index."""
        index_path = self._base_path / ".index.json"

        if index_path.exists():
            with open(index_path) as f:
                self._index = json.load(f)
        else:
            await self._rebuild_index()

    async def _save_index(self) -> None:
        """Save the index to disk."""
        index_path = self._base_path / ".index.json"
        with open(index_path, 'w') as f:
            json.dump(self._index, f)

    async def _rebuild_index(self) -> None:
        """Rebuild index from files."""
        self._index = {}

        for json_file in self._base_path.rglob("*.json"):
            if json_file.name.startswith('.'):
                continue

            try:
                with open(json_file) as f:
                    entry = json.load(f)

                self._index[entry['id']] = {
                    'path': str(json_file),
                    'reading_type': entry['reading_type'],
                    'device_id': entry.get('device_id'),
                    'timestamp': entry['timestamp']
                }
            except (json.JSONDecodeError, KeyError):
                continue

        await self._save_index()

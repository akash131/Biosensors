"""In-memory storage backend for biosensor data."""

from datetime import datetime
from typing import Any, Optional
import uuid

from biosensors.storage.base import StorageBackend, StorageQuery, StorageStats, ReadingType


class InMemoryStorage(StorageBackend):
    """
    In-memory storage backend.

    Useful for testing and temporary data storage.
    Data is lost when the process ends.
    """

    def __init__(self, max_readings: Optional[int] = None):
        self._readings: dict[str, dict] = {}
        self._max_readings = max_readings

    async def initialize(self) -> None:
        """Initialize storage."""
        self._readings = {}

    async def close(self) -> None:
        """Close storage."""
        self._readings.clear()

    async def save(
        self,
        reading_type: ReadingType,
        reading: Any,
        device_id: Optional[str] = None
    ) -> str:
        """Save a reading to memory."""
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

        entry = {
            'id': reading_id,
            'reading_type': reading_type.value,
            'device_id': device_id or data.get('device_id'),
            'timestamp': timestamp,
            'data': data,
            'created_at': datetime.now()
        }

        self._readings[reading_id] = entry

        # Enforce max readings if set
        if self._max_readings and len(self._readings) > self._max_readings:
            # Remove oldest
            oldest_id = min(
                self._readings.keys(),
                key=lambda k: self._readings[k]['timestamp']
            )
            del self._readings[oldest_id]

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
        entry = self._readings.get(reading_id)
        if entry:
            result = entry['data'].copy()
            result['_id'] = entry['id']
            result['_reading_type'] = entry['reading_type']
            result['_device_id'] = entry['device_id']
            return result
        return None

    async def query(self, query: StorageQuery) -> list[dict]:
        """Query readings based on criteria."""
        results = []

        for entry in self._readings.values():
            # Filter by type
            if query.reading_type and entry['reading_type'] != query.reading_type.value:
                continue

            # Filter by device
            if query.device_id and entry['device_id'] != query.device_id:
                continue

            # Filter by time range
            ts = entry['timestamp']
            if query.start_time and ts < query.start_time:
                continue
            if query.end_time and ts > query.end_time:
                continue

            result = entry['data'].copy()
            result['_id'] = entry['id']
            result['_reading_type'] = entry['reading_type']
            result['_device_id'] = entry['device_id']
            results.append(result)

        # Sort
        reverse = not query.ascending
        if query.order_by == 'timestamp':
            results.sort(key=lambda x: x.get('timestamp', ''), reverse=reverse)

        # Pagination
        if query.offset:
            results = results[query.offset:]
        if query.limit:
            results = results[:query.limit]

        return results

    async def delete(self, reading_id: str) -> bool:
        """Delete a reading."""
        if reading_id in self._readings:
            del self._readings[reading_id]
            return True
        return False

    async def delete_by_query(self, query: StorageQuery) -> int:
        """Delete readings matching query."""
        to_delete = []

        for reading_id, entry in self._readings.items():
            if query.reading_type and entry['reading_type'] != query.reading_type.value:
                continue
            if query.device_id and entry['device_id'] != query.device_id:
                continue

            ts = entry['timestamp']
            if query.start_time and ts < query.start_time:
                continue
            if query.end_time and ts > query.end_time:
                continue

            to_delete.append(reading_id)

        for reading_id in to_delete:
            del self._readings[reading_id]

        return len(to_delete)

    async def get_stats(self) -> StorageStats:
        """Get storage statistics."""
        by_type: dict[str, int] = {}
        oldest = None
        newest = None

        for entry in self._readings.values():
            reading_type = entry['reading_type']
            by_type[reading_type] = by_type.get(reading_type, 0) + 1

            ts = entry['timestamp']
            if oldest is None or ts < oldest:
                oldest = ts
            if newest is None or ts > newest:
                newest = ts

        return StorageStats(
            total_readings=len(self._readings),
            readings_by_type=by_type,
            oldest_reading=oldest,
            newest_reading=newest,
            storage_size_bytes=None  # Not applicable for memory
        )

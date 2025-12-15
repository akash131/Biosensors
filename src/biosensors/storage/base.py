"""Base storage interface for biosensor data."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Generic, Optional, TypeVar
from enum import Enum


class ReadingType(Enum):
    """Types of biosensor readings."""
    GLUCOSE = "glucose"
    OXIMETER = "oximeter"
    ECG = "ecg"
    BLOOD_PRESSURE = "blood_pressure"
    SPIROMETER = "spirometer"


@dataclass
class StorageQuery:
    """Query parameters for reading retrieval."""
    reading_type: Optional[ReadingType] = None
    device_id: Optional[str] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    limit: Optional[int] = None
    offset: int = 0
    order_by: str = "timestamp"
    ascending: bool = False


@dataclass
class StorageStats:
    """Storage statistics."""
    total_readings: int = 0
    readings_by_type: dict[str, int] = None
    oldest_reading: Optional[datetime] = None
    newest_reading: Optional[datetime] = None
    storage_size_bytes: Optional[int] = None

    def __post_init__(self):
        if self.readings_by_type is None:
            self.readings_by_type = {}


T = TypeVar("T")


class StorageBackend(ABC):
    """
    Abstract base class for storage backends.

    Implementations handle the actual persistence of biosensor readings.
    """

    @abstractmethod
    async def initialize(self) -> None:
        """Initialize storage (create tables, files, etc.)."""
        pass

    @abstractmethod
    async def close(self) -> None:
        """Close storage connections."""
        pass

    @abstractmethod
    async def save(
        self,
        reading_type: ReadingType,
        reading: Any,
        device_id: Optional[str] = None
    ) -> str:
        """
        Save a reading to storage.

        Args:
            reading_type: Type of reading.
            reading: The reading object.
            device_id: Optional device identifier.

        Returns:
            ID of the saved reading.
        """
        pass

    @abstractmethod
    async def save_batch(
        self,
        reading_type: ReadingType,
        readings: list[Any],
        device_id: Optional[str] = None
    ) -> list[str]:
        """
        Save multiple readings in a batch.

        Args:
            reading_type: Type of readings.
            readings: List of reading objects.
            device_id: Optional device identifier.

        Returns:
            List of IDs for saved readings.
        """
        pass

    @abstractmethod
    async def get(self, reading_id: str) -> Optional[dict]:
        """
        Get a reading by ID.

        Args:
            reading_id: Reading identifier.

        Returns:
            Reading data or None if not found.
        """
        pass

    @abstractmethod
    async def query(self, query: StorageQuery) -> list[dict]:
        """
        Query readings based on criteria.

        Args:
            query: Query parameters.

        Returns:
            List of matching readings.
        """
        pass

    @abstractmethod
    async def delete(self, reading_id: str) -> bool:
        """
        Delete a reading.

        Args:
            reading_id: Reading identifier.

        Returns:
            True if deleted, False if not found.
        """
        pass

    @abstractmethod
    async def delete_by_query(self, query: StorageQuery) -> int:
        """
        Delete readings matching query.

        Args:
            query: Query parameters.

        Returns:
            Number of deleted readings.
        """
        pass

    @abstractmethod
    async def get_stats(self) -> StorageStats:
        """
        Get storage statistics.

        Returns:
            Storage statistics.
        """
        pass


class ReadingStore:
    """
    High-level interface for storing and retrieving biosensor readings.

    Provides convenience methods and handles reading serialization.
    """

    def __init__(self, backend: StorageBackend):
        self._backend = backend
        self._is_initialized = False

    @property
    def backend(self) -> StorageBackend:
        """The underlying storage backend."""
        return self._backend

    async def initialize(self) -> None:
        """Initialize the store."""
        if not self._is_initialized:
            await self._backend.initialize()
            self._is_initialized = True

    async def close(self) -> None:
        """Close the store."""
        await self._backend.close()
        self._is_initialized = False

    async def save_glucose(self, reading, device_id: Optional[str] = None) -> str:
        """Save a glucose reading."""
        return await self._backend.save(ReadingType.GLUCOSE, reading, device_id)

    async def save_oximeter(self, reading, device_id: Optional[str] = None) -> str:
        """Save an oximeter reading."""
        return await self._backend.save(ReadingType.OXIMETER, reading, device_id)

    async def save_ecg(self, reading, device_id: Optional[str] = None) -> str:
        """Save an ECG reading."""
        return await self._backend.save(ReadingType.ECG, reading, device_id)

    async def save_blood_pressure(self, reading, device_id: Optional[str] = None) -> str:
        """Save a blood pressure reading."""
        return await self._backend.save(ReadingType.BLOOD_PRESSURE, reading, device_id)

    async def save_spirometer(self, reading, device_id: Optional[str] = None) -> str:
        """Save a spirometer reading."""
        return await self._backend.save(ReadingType.SPIROMETER, reading, device_id)

    async def get_glucose_readings(
        self,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        device_id: Optional[str] = None,
        limit: Optional[int] = None
    ) -> list[dict]:
        """Get glucose readings."""
        query = StorageQuery(
            reading_type=ReadingType.GLUCOSE,
            start_time=start_time,
            end_time=end_time,
            device_id=device_id,
            limit=limit
        )
        return await self._backend.query(query)

    async def get_oximeter_readings(
        self,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        device_id: Optional[str] = None,
        limit: Optional[int] = None
    ) -> list[dict]:
        """Get oximeter readings."""
        query = StorageQuery(
            reading_type=ReadingType.OXIMETER,
            start_time=start_time,
            end_time=end_time,
            device_id=device_id,
            limit=limit
        )
        return await self._backend.query(query)

    async def get_ecg_readings(
        self,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        device_id: Optional[str] = None,
        limit: Optional[int] = None
    ) -> list[dict]:
        """Get ECG readings."""
        query = StorageQuery(
            reading_type=ReadingType.ECG,
            start_time=start_time,
            end_time=end_time,
            device_id=device_id,
            limit=limit
        )
        return await self._backend.query(query)

    async def get_blood_pressure_readings(
        self,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        device_id: Optional[str] = None,
        limit: Optional[int] = None
    ) -> list[dict]:
        """Get blood pressure readings."""
        query = StorageQuery(
            reading_type=ReadingType.BLOOD_PRESSURE,
            start_time=start_time,
            end_time=end_time,
            device_id=device_id,
            limit=limit
        )
        return await self._backend.query(query)

    async def get_spirometer_readings(
        self,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        device_id: Optional[str] = None,
        limit: Optional[int] = None
    ) -> list[dict]:
        """Get spirometer readings."""
        query = StorageQuery(
            reading_type=ReadingType.SPIROMETER,
            start_time=start_time,
            end_time=end_time,
            device_id=device_id,
            limit=limit
        )
        return await self._backend.query(query)

    async def get_all_readings(
        self,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        limit: Optional[int] = None
    ) -> list[dict]:
        """Get all readings across all types."""
        query = StorageQuery(
            start_time=start_time,
            end_time=end_time,
            limit=limit
        )
        return await self._backend.query(query)

    async def get_latest(
        self,
        reading_type: ReadingType,
        device_id: Optional[str] = None
    ) -> Optional[dict]:
        """Get the most recent reading of a type."""
        query = StorageQuery(
            reading_type=reading_type,
            device_id=device_id,
            limit=1,
            ascending=False
        )
        results = await self._backend.query(query)
        return results[0] if results else None

    async def get_stats(self) -> StorageStats:
        """Get storage statistics."""
        return await self._backend.get_stats()

    async def __aenter__(self):
        """Async context manager entry."""
        await self.initialize()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.close()

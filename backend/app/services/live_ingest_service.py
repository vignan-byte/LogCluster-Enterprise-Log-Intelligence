import os
import time
import json
import uuid
import asyncio
import logging
import threading
from collections import deque
from datetime import datetime
from typing import List, Dict, Any, Optional, Set

from app.db.session import SessionLocal
from app.models.dataset import Dataset
from app.models.log_record import LogRecord
from app.ml.preprocessing.cleaner import LogCleaner

logger = logging.getLogger("app.services.live_ingest_service")

LIVE_DATASET_ID = "nexus-live-stream"
BUFFER_CAPACITY = 2000

class LiveIngestService:
    """
    High-performance real-time log ingestion and streaming service.
    Maintains an in-memory lock-protected circular buffer, distributes events to SSE subscribers,
    computes real-time streaming telemetry, and batches persistence into SQLite database.
    """
    _buffer: deque = deque(maxlen=BUFFER_CAPACITY)
    _lock = threading.Lock()
    _subscribers: Set[asyncio.Queue] = set()
    _subscribers_lock = threading.Lock()

    # Telemetry
    _total_ingested: int = 0
    _error_count: int = 0
    _warn_count: int = 0
    _is_paused: bool = False
    _recent_timestamps: deque = deque(maxlen=200)  # For rolling events/sec calculation

    # Background DB persistence buffer
    _db_batch: List[Dict[str, Any]] = []
    _last_flush_time: float = time.time()
    _db_lock = threading.Lock()

    @classmethod
    def get_stats(cls) -> Dict[str, Any]:
        """Calculates real-time ingestion velocity, error proportions, and buffer state."""
        with cls._lock:
            now = time.time()
            # Calculate rolling events per second over last 5 seconds
            recent = [t for t in cls._recent_timestamps if now - t <= 5.0]
            eps = round(len(recent) / 5.0, 1) if recent else 0.0

            # Compute service and level distributions from active buffer
            levels: Dict[str, int] = {}
            services: Dict[str, int] = {}
            for ev in cls._buffer:
                lvl = ev.get("level", "INFO")
                svc = ev.get("service", "unknown")
                levels[lvl] = levels.get(lvl, 0) + 1
                services[svc] = services.get(svc, 0) + 1

            return {
                "total_ingested": cls._total_ingested,
                "buffer_size": len(cls._buffer),
                "buffer_capacity": BUFFER_CAPACITY,
                "events_per_sec": eps,
                "error_count": cls._error_count,
                "warn_count": cls._warn_count,
                "is_paused": cls._is_paused,
                "active_subscribers": len(cls._subscribers),
                "level_distribution": levels,
                "service_distribution": services
            }

    @classmethod
    def set_paused(cls, paused: bool) -> bool:
        with cls._lock:
            cls._is_paused = paused
            return cls._is_paused

    @classmethod
    def clear_buffer(cls) -> int:
        with cls._lock:
            count = len(cls._buffer)
            cls._buffer.clear()
            cls._error_count = 0
            cls._warn_count = 0
            return count

    @classmethod
    def get_recent_events(cls, limit: int = 100) -> List[Dict[str, Any]]:
        with cls._lock:
            lim = min(limit, len(cls._buffer))
            # Return newest events first or chronological
            items = list(cls._buffer)
            return items[-lim:]

    @classmethod
    def ingest_live_event(cls, event: Dict[str, Any], dataset_id: Optional[str] = None) -> Dict[str, Any]:
        """Ingests a single live event, pushes to in-memory buffer and subscribers, queues for DB flush."""
        with cls._lock:
            if cls._is_paused:
                return event

            # Normalization
            if "event_id" not in event:
                event["event_id"] = str(uuid.uuid4())
            if "timestamp" not in event:
                event["timestamp"] = datetime.utcnow().isoformat() + "Z"
            if "level" not in event:
                event["level"] = "INFO"
            if "service" not in event:
                event["service"] = "unknown"
            if "outcome" not in event:
                event["outcome"] = "SUCCESS"

            # Telemetry
            cls._total_ingested += 1
            lvl = event["level"].upper()
            if lvl in ("ERROR", "CRITICAL"):
                cls._error_count += 1
            elif lvl == "WARN":
                cls._warn_count += 1

            cls._recent_timestamps.append(time.time())
            cls._buffer.append(event)

        # Distribute to SSE subscribers asynchronously
        cls._broadcast_to_subscribers(event)

        # Queue for batch database persistence
        cls._queue_db_write(event, target_dataset_id=dataset_id or LIVE_DATASET_ID)

        return event

    @classmethod
    def push_raw_event(cls, event: Dict[str, Any], dataset_id: Optional[str] = None) -> Dict[str, Any]:
        """Convenience alias for ingest_live_event."""
        return cls.ingest_live_event(event, dataset_id=dataset_id)

    @classmethod
    def ingest_batch(cls, events: List[Dict[str, Any]], dataset_id: Optional[str] = None) -> int:
        """Ingests multiple events in one call."""
        count = 0
        for ev in events:
            cls.ingest_live_event(ev, dataset_id=dataset_id)
            count += 1
        return count

    @classmethod
    def _broadcast_to_subscribers(cls, event: Dict[str, Any]):
        """Pushes event into all active asyncio queues for SSE clients."""
        payload_str = json.dumps(event)
        with cls._subscribers_lock:
            dead_queues = []
            for q in list(cls._subscribers):
                try:
                    q.put_nowait(payload_str)
                except asyncio.QueueFull:
                    dead_queues.append(q)
                except Exception:
                    dead_queues.append(q)

            for dq in dead_queues:
                cls._subscribers.discard(dq)

    @classmethod
    def register_subscriber(cls) -> asyncio.Queue:
        """Registers a new SSE listener queue."""
        q = asyncio.Queue(maxsize=500)
        with cls._subscribers_lock:
            cls._subscribers.add(q)
        return q

    @classmethod
    def unregister_subscriber(cls, q: asyncio.Queue):
        with cls._subscribers_lock:
            cls._subscribers.discard(q)

    @classmethod
    def _queue_db_write(cls, event: Dict[str, Any], target_dataset_id: str):
        with cls._db_lock:
            cls._db_batch.append((event, target_dataset_id))
            now = time.time()
            if len(cls._db_batch) >= 50 or (now - cls._last_flush_time >= 3.0 and cls._db_batch):
                batch_to_flush = list(cls._db_batch)
                cls._db_batch.clear()
                cls._last_flush_time = now
                threading.Thread(target=cls._flush_batch_to_db, args=(batch_to_flush,), daemon=True).start()

    @classmethod
    def _flush_batch_to_db(cls, batch: List[tuple]):
        """Persists a batch of events to SQLite log_records table."""
        if not batch:
            return

        db = SessionLocal()
        try:
            # Ensure target datasets exist
            ds_ids = {ds_id for _, ds_id in batch}
            for ds_id in ds_ids:
                ds = db.query(Dataset).filter(Dataset.id == ds_id).first()
                if not ds:
                    ds = Dataset(
                        id=ds_id,
                        name="NEXUS Live Stream",
                        original_filename="nexus_live.log",
                        file_path="live://stream",
                        file_size_bytes=0,
                        total_lines=0,
                        parsed_count=0,
                        status="READY"
                    )
                    db.add(ds)
            db.commit()

            records = []
            for ev, ds_id in batch:
                msg = ev.get("message", "")
                cleaned = LogCleaner.clean(msg)
                template = LogCleaner.extract_template(msg)

                ts = None
                raw_ts = ev.get("timestamp")
                if raw_ts:
                    try:
                        clean_ts = raw_ts.replace("Z", "")
                        ts = datetime.fromisoformat(clean_ts)
                    except Exception:
                        ts = datetime.utcnow()

                rec = LogRecord(
                    id=str(uuid.uuid4()),
                    dataset_id=ds_id,
                    line_number=0,
                    raw_text=json.dumps(ev),
                    cleaned_text=cleaned,
                    template=template,
                    timestamp=ts,
                    timestamp_str=raw_ts,
                    level=ev.get("level", "INFO"),
                    source="nexus-live",
                    service=ev.get("service", "unknown"),
                    message=msg
                )
                records.append(rec)

            db.bulk_save_objects(records)
            db.commit()

            # Increment dataset total_lines
            for ds_id in ds_ids:
                count = sum(1 for _, d in batch if d == ds_id)
                ds = db.query(Dataset).filter(Dataset.id == ds_id).first()
                if ds:
                    ds.total_lines = (ds.total_lines or 0) + count
                    ds.parsed_count = (ds.parsed_count or 0) + count
            db.commit()

        except Exception as e:
            logger.warning(f"Error persisting live log batch to database: {e}")
            db.rollback()
        finally:
            db.close()

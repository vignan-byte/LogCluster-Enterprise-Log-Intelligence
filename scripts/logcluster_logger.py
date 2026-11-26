"""
LogCluster HTTP Logging Handler for Python Standard Library
Phase 10 Compliance: Allows any Python application to send its standard logging
output directly to LogCluster with zero extra dependencies beyond requests / urllib.
"""
import logging
import json
import urllib.request
import urllib.error
from datetime import datetime, timezone


class LogClusterHTTPHandler(logging.Handler):
    """
    Standard library logging.Handler that dispatches structured log events
    to LogCluster's /api/v1/ingest/logs HTTP endpoint.
    """
    def __init__(self, endpoint_url: str = "http://localhost:8000/api/v1/ingest/logs", service: str = "python-app", api_key: str = None):
        super().__init__()
        self.endpoint_url = endpoint_url
        self.service = service
        self.api_key = api_key

    def emit(self, record: logging.LogRecord):
        try:
            msg = self.format(record)
            now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
            payload = {
                "timestamp": now_iso,
                "service": self.service,
                "level": record.levelname,
                "message": msg,
                "source": getattr(record, "name", "root"),
                "metadata": {
                    "module": record.module,
                    "funcName": record.funcName,
                    "lineno": record.lineno,
                    "process": record.process
                }
            }
            data = json.dumps(payload).encode("utf-8")
            headers = {"Content-Type": "application/json"}
            if self.api_key:
                headers["X-API-Key"] = self.api_key

            req = urllib.request.Request(self.endpoint_url, data=data, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=2.0) as resp:
                pass
        except Exception:
            self.handleError(record)

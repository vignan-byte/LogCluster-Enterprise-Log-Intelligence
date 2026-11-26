import re
import json
import csv
import io
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, List, Tuple, Dict, Any

@dataclass
class ParsedLogRecord:
    raw_text: str
    cleaned_text: str
    template: str
    timestamp: Optional[datetime]
    timestamp_str: Optional[str]
    level: str
    service: str
    source: str
    message: str
    line_number: int
    is_malformed: bool = False
    error_reason: Optional[str] = None

class BaseLogParser(ABC):
    @abstractmethod
    def parse_line(self, line: str, line_number: int) -> ParsedLogRecord:
        pass

    @abstractmethod
    def can_parse(self, sample_lines: List[str]) -> float:
        """Returns confidence score between 0.0 and 1.0"""
        pass

def strip_bom_and_clean(s: str) -> str:
    if not s:
        return ""
    if s.startswith("\ufeff"):
        s = s[1:]
    return s.strip()

def normalize_severity(level_str: Optional[str]) -> str:
    if not level_str:
        return "INFO"
    lvl = strip_bom_and_clean(level_str).upper()
    if lvl in ["DEBUG", "TRACE", "FINE"]:
        return "DEBUG"
    elif lvl in ["INFO", "NOTICE", "NOTE"]:
        return "INFO"
    elif lvl in ["WARN", "WARNING"]:
        return "WARN"
    elif lvl in ["ERROR", "ERR", "FAIL", "FAILED", "FAILURE"]:
        return "ERROR"
    elif lvl in ["CRITICAL", "FATAL", "EMERGENCY", "ALERT", "CRIT"]:
        return "CRITICAL"
    return "INFO"

def extract_service(text: str, structured_data: Optional[Dict[str, Any]] = None) -> str:
    """
    Robust service extractor supporting microservice tokens, bracketed prefixes,
    structured JSON fields, Java/Python namespaces, and Apache/Nginx.
    If no service is identifiable, returns 'Unknown Service' (never defaults to 'app').
    """
    if structured_data and isinstance(structured_data, dict):
        for k in ["service", "service_name", "serviceName", "app", "appName", "component", "logger", "module"]:
            val = structured_data.get(k)
            if val and str(val).strip().lower() not in ["app", "service", "json", "table", "unknown"]:
                return str(val).strip()

    clean = strip_bom_and_clean(text)
    if not clean:
        return "Unknown Service"

    # 1. Known enterprise microservice tokens
    known_services = [
        "auth-service", "order-service", "payment-service", "db-service", "api-gateway",
        "inventory-service", "user-service", "notification-service", "email-service",
        "shipping-service", "analytics-service", "catalog-service", "cart-service",
        "search-service", "billing-service", "auth_service", "order_service", "payment_service"
    ]
    for ks in known_services:
        if re.search(r'\b' + re.escape(ks) + r'\b', clean, re.IGNORECASE):
            return ks.lower()

    # 2. Colon prefix pattern: auth-service: or order-service:
    m_colon = re.search(r'(?:^|\s)([a-zA-Z0-9_\-]+(?:-service|-gateway|-worker|-server|-api|-db)):', clean)
    if m_colon:
        return m_colon.group(1).strip()

    # 3. Bracketed microservice pattern: [auth-service] or [db-service-01]
    m_bracket = re.search(r'\[([a-zA-Z0-9_\-]+(?:-service|-gateway|-worker|-server|-api|-db|[a-zA-Z0-9_\-]+))\]', clean)
    if m_bracket:
        val = m_bracket.group(1).strip()
        if val.lower() not in ["info", "warn", "warning", "error", "debug", "fatal", "critical", "main", "thread"]:
            return val

    # 4. Look for explicit key=value or key:value
    m_kv = re.search(r'(?:^|\s)(?:service|app|svc|component)\s*[:=]\s*["\']?([a-zA-Z0-9_\-\.]+)["\']?', clean, re.IGNORECASE)
    if m_kv:
        val = m_kv.group(1).strip()
        if val.lower() not in ["app", "service", "unknown", "info", "warn", "error"]:
            return val

    # 5. Java/Python logger/package pattern (e.g. com.example.auth.AuthService)
    m_pkg = re.search(r'\b(?:com|org|io|net)\.[a-zA-Z0-9_\.]+\.([a-zA-Z0-9_]+)\b', clean)
    if m_pkg:
        return m_pkg.group(1).strip()

    return "Unknown Service"

def parse_iso_or_common_date(date_str: Optional[str]) -> Tuple[Optional[datetime], Optional[str]]:
    if not date_str:
        return None, None
    s = strip_bom_and_clean(date_str)
    # Check if raw epoch timestamp
    try:
        val = float(s)
        if val > 1e11:
            return datetime.utcfromtimestamp(val / 1000.0), s
        elif val > 1e8:
            return datetime.utcfromtimestamp(val), s
    except (ValueError, TypeError):
        pass

    # Try ISO formats
    for fmt in [
        "%Y-%m-%d %H:%M:%S,%f",
        "%Y-%m-%d %H:%M:%S.%f",
        "%Y-%m-%dT%H:%M:%S.%fZ",
        "%Y-%m-%dT%H:%M:%S%z",
        "%Y-%m-%dT%H:%M:%SZ",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%d/%b/%Y:%H:%M:%S %z",
        "%d/%b/%Y:%H:%M:%S",
        "%b %d %H:%M:%S",
        "%Y/%m/%d %H:%M:%S",
        "%m/%d/%Y %H:%M:%S"
    ]:
        try:
            dt = datetime.strptime(s, fmt)
            return dt, s
        except (ValueError, TypeError):
            continue
    return None, s

class StandardLogParser(BaseLogParser):
    """
    Parses standard timestamped application logs:
    2026-11-22 10:30:15.123 [auth-service] ERROR User 4819 login failed
    2026-11-22 10:30:15.123 ERROR [auth-service] User 4819 login failed
    """
    PATTERN_1 = re.compile(
        r'^(?P<timestamp>\d{4}[-/]\d{2}[-/]\d{2}[ T]\d{2}:\d{2}:\d{2}(?:[,\.]\d+)?(?:Z|[+-]\d{2}:?\d{2})?)\s+'
        r'(?:\[(?P<service>[^\]]+)\]\s+)?'
        r'(?:(?P<level>DEBUG|INFO|WARN(?:ING)?|ERROR|FATAL|CRITICAL)\s+)?'
        r'(?:\[(?P<source>[^\]]+)\]\s+)?'
        r'(?P<message>.*)$',
        re.IGNORECASE
    )
    PATTERN_2 = re.compile(
        r'^(?P<timestamp>\d{4}[-/]\d{2}[-/]\d{2}[ T]\d{2}:\d{2}:\d{2}(?:[,\.]\d+)?(?:Z|[+-]\d{2}:?\d{2})?)\s+'
        r'(?:(?P<level>DEBUG|INFO|WARN(?:ING)?|ERROR|FATAL|CRITICAL)\s+)'
        r'(?:\[(?P<service>[^\]]+)\]\s+)?'
        r'(?P<message>.*)$',
        re.IGNORECASE
    )
    PATTERN = PATTERN_1

    def parse_line(self, line: str, line_number: int) -> ParsedLogRecord:
        from app.ml.preprocessing.cleaner import LogCleaner
        clean_line = strip_bom_and_clean(line)
        if not clean_line:
            return ParsedLogRecord(
                raw_text=line, cleaned_text="", template="", timestamp=None, timestamp_str=None,
                level="INFO", service="Unknown Service", source="sys", message="", line_number=line_number,
                is_malformed=True, error_reason="Empty line"
            )
        
        match = self.PATTERN_1.match(clean_line) or self.PATTERN_2.match(clean_line)
        if match:
            gd = match.groupdict()
            ts_dt, ts_str = parse_iso_or_common_date(gd.get("timestamp"))
            level_cand = gd.get("level")
            svc_candidate = gd.get("service")
            
            # If svc_candidate is actually a severity level (e.g. [INFO] or [ERROR] in brackets)
            if svc_candidate and normalize_severity(svc_candidate) in ("DEBUG", "INFO", "WARN", "WARNING", "ERROR", "CRITICAL", "FATAL"):
                if not level_cand:
                    level_cand = svc_candidate
                svc_candidate = None

            level = normalize_severity(level_cand)
            service = svc_candidate.strip() if svc_candidate else extract_service(clean_line)
            source = gd.get("source") or "system"
            msg = gd.get("message", "").strip() or clean_line
            safe_raw = LogCleaner.redact_secrets(clean_line)
            safe_msg = LogCleaner.redact_secrets(msg)
            return ParsedLogRecord(
                raw_text=safe_raw,
                cleaned_text=LogCleaner.clean_text(safe_msg),
                template=LogCleaner.extract_template(safe_msg),
                timestamp=ts_dt,
                timestamp_str=ts_str,
                level=level,
                service=service,
                source=source.strip(),
                message=safe_msg,
                line_number=line_number
            )
        
        # Fallback for lines without strict timestamp format
        level = "INFO"
        for candidate in ["CRITICAL", "FATAL", "ERROR", "WARN", "DEBUG"]:
            if candidate in clean_line.upper():
                level = candidate
                break
                
        # Attempt date extraction from beginning of line
        parts = clean_line.split()
        ts_dt, ts_str = None, None
        if len(parts) >= 2:
            ts_candidate = f"{parts[0]} {parts[1]}"
            ts_dt, ts_str = parse_iso_or_common_date(ts_candidate)

        safe_raw = LogCleaner.redact_secrets(clean_line)
        extracted_svc = extract_service(clean_line)
        return ParsedLogRecord(
            raw_text=safe_raw,
            cleaned_text=LogCleaner.clean_text(safe_raw),
            template=LogCleaner.extract_template(safe_raw),
            timestamp=ts_dt,
            timestamp_str=ts_str,
            level=level,
            service=extracted_svc,
            source="system",
            message=safe_raw,
            line_number=line_number
        )

    def can_parse(self, sample_lines: List[str]) -> float:
        if not sample_lines:
            return 0.0
        matches = sum(1 for line in sample_lines if self.PATTERN.match(strip_bom_and_clean(line)))
        return matches / len(sample_lines)

class JSONLogParser(BaseLogParser):
    """
    Parses JSON lines or structured event objects.
    """
    def parse_line(self, line: str, line_number: int) -> ParsedLogRecord:
        from app.ml.preprocessing.cleaner import LogCleaner
        clean_line = line.strip()
        if not clean_line:
            return ParsedLogRecord(
                raw_text=line, cleaned_text="", template="", timestamp=None, timestamp_str=None,
                level="INFO", service="unknown", source="sys", message="", line_number=line_number,
                is_malformed=True, error_reason="Empty line"
            )
        try:
            data = json.loads(clean_line)
            if not isinstance(data, dict):
                raise ValueError("JSON is not a key-value object")
            
            # Find timestamp
            raw_ts = data.get("timestamp") or data.get("time") or data.get("@timestamp") or data.get("ts") or data.get("datetime")
            ts_dt, ts_str = parse_iso_or_common_date(str(raw_ts)) if raw_ts else (None, None)
            
            # Find level
            raw_level = data.get("level") or data.get("severity") or data.get("log_level") or data.get("status")
            level = normalize_severity(str(raw_level)) if raw_level else "INFO"
            
            # Find service & source
            extracted_svc = extract_service(clean_line, data)
            service = extracted_svc if extracted_svc != "Unknown Service" else str(data.get("service") or data.get("app") or data.get("component") or "Unknown Service")
            source = str(data.get("source") or data.get("host") or data.get("logger") or "json")
            
            # Find message
            msg = data.get("message") or data.get("msg") or data.get("event") or data.get("log") or clean_line
            msg_str = str(msg)
            safe_raw = LogCleaner.redact_secrets(clean_line)
            safe_msg = LogCleaner.redact_secrets(msg_str)
            
            return ParsedLogRecord(
                raw_text=safe_raw,
                cleaned_text=LogCleaner.clean_text(safe_msg),
                template=LogCleaner.extract_template(safe_msg),
                timestamp=ts_dt,
                timestamp_str=ts_str,
                level=level,
                service=service,
                source=source,
                message=safe_msg,
                line_number=line_number
            )
        except Exception as e:
            from app.ml.preprocessing.cleaner import LogCleaner
            safe_raw = LogCleaner.redact_secrets(clean_line)
            return ParsedLogRecord(
                raw_text=safe_raw,
                cleaned_text=LogCleaner.clean_text(safe_raw),
                template=LogCleaner.extract_template(safe_raw),
                timestamp=None,
                timestamp_str=None,
                level="INFO",
                service="json",
                source="raw",
                message=safe_raw,
                line_number=line_number,
                is_malformed=True,
                error_reason=f"Invalid JSON: {str(e)}"
            )

    def can_parse(self, sample_lines: List[str]) -> float:
        if not sample_lines:
            return 0.0
        success = 0
        for line in sample_lines:
            s = line.strip()
            if s.startswith("{") and s.endswith("}"):
                try:
                    obj = json.loads(s)
                    if isinstance(obj, dict):
                        success += 1
                except:
                    pass
        return success / len(sample_lines)

class NginxApacheLogParser(BaseLogParser):
    """
    Parses Nginx and Apache Combined and Common Log Format:
    192.168.1.1 - - [22/Nov/2026:10:30:15 +0000] "GET /api/v1/users HTTP/1.1" 200 1234 "-" "Mozilla/5.0"
    """
    PATTERN = re.compile(
        r'^(?P<client>\S+)\s+\S+\s+(?P<user>\S+)\s+\[(?P<timestamp>[^\]]+)\]\s+'
        r'"(?P<request>[^"]*)"\s+(?P<status>\d{3})\s+(?P<bytes>\S+)'
        r'(?:\s+"(?P<referrer>[^"]*)"\s+"(?P<user_agent>[^"]*)")?'
    )

    def parse_line(self, line: str, line_number: int) -> ParsedLogRecord:
        from app.ml.preprocessing.cleaner import LogCleaner
        clean_line = line.strip()
        match = self.PATTERN.match(clean_line)
        if match:
            gd = match.groupdict()
            ts_dt, ts_str = parse_iso_or_common_date(gd.get("timestamp"))
            status = int(gd.get("status", 200))
            if status >= 500:
                level = "ERROR"
            elif status >= 400:
                level = "WARN"
            else:
                level = "INFO"
            
            client = gd.get("client", "web")
            request = gd.get("request", "")
            msg = f"{client} {request} -> status {status}"
            safe_raw = LogCleaner.redact_secrets(clean_line)
            safe_msg = LogCleaner.redact_secrets(msg)
            return ParsedLogRecord(
                raw_text=safe_raw,
                cleaned_text=LogCleaner.clean_text(safe_msg),
                template=LogCleaner.extract_template(safe_msg),
                timestamp=ts_dt,
                timestamp_str=ts_str,
                level=level,
                service="webserver",
                source=client,
                message=safe_msg,
                line_number=line_number
            )
        
        from app.ml.preprocessing.cleaner import LogCleaner
        safe_raw = LogCleaner.redact_secrets(clean_line)
        return ParsedLogRecord(
            raw_text=safe_raw,
            cleaned_text=LogCleaner.clean_text(safe_raw),
            template=LogCleaner.extract_template(safe_raw),
            timestamp=None,
            timestamp_str=None,
            level="INFO",
            service="webserver",
            source="unknown",
            message=safe_raw,
            line_number=line_number,
            is_malformed=True,
            error_reason="Could not match Combined Log Format"
        )

    def can_parse(self, sample_lines: List[str]) -> float:
        if not sample_lines:
            return 0.0
        matches = sum(1 for line in sample_lines if self.PATTERN.match(strip_bom_and_clean(line)))
        return matches / len(sample_lines)

class CSVLogParser(BaseLogParser):
    """
    Parses CSV/TSV log export files with headers.
    """
    def __init__(self, header: Optional[List[str]] = None):
        self.header = [h.lower().strip() for h in header] if header else None

    def parse_line(self, line: str, line_number: int) -> ParsedLogRecord:
        from app.ml.preprocessing.cleaner import LogCleaner
        clean_line = line.strip()
        try:
            reader = csv.reader(io.StringIO(clean_line))
            row = next(reader)
            if not row:
                raise ValueError("Empty row")
            
            ts_dt, ts_str, level, service, source, message = None, None, "INFO", "csv", "table", clean_line
            
            if self.header and len(self.header) == len(row):
                row_dict = dict(zip(self.header, row))
                raw_ts = row_dict.get("timestamp") or row_dict.get("time") or row_dict.get("date")
                if raw_ts:
                    ts_dt, ts_str = parse_iso_or_common_date(raw_ts)
                
                raw_level = row_dict.get("level") or row_dict.get("severity") or row_dict.get("status")
                level = normalize_severity(raw_level)
                
                extracted_csv_svc = extract_service(clean_line, row_dict)
                service = extracted_csv_svc if extracted_csv_svc != "Unknown Service" else str(row_dict.get("service") or row_dict.get("app") or "Unknown Service")
                source = row_dict.get("source") or row_dict.get("host") or "table"
                message = row_dict.get("message") or row_dict.get("msg") or row_dict.get("log") or clean_line
            else:
                # Heuristic: longest column is message
                message = max(row, key=len)
                for item in row:
                    dt, raw = parse_iso_or_common_date(item)
                    if dt:
                        ts_dt, ts_str = dt, raw
                    if item.upper() in ["INFO", "WARN", "WARNING", "ERROR", "DEBUG", "CRITICAL"]:
                        level = normalize_severity(item)

            safe_raw = LogCleaner.redact_secrets(clean_line)
            safe_msg = LogCleaner.redact_secrets(str(message))
            return ParsedLogRecord(
                raw_text=safe_raw,
                cleaned_text=LogCleaner.clean_text(safe_msg),
                template=LogCleaner.extract_template(safe_msg),
                timestamp=ts_dt,
                timestamp_str=ts_str,
                level=level,
                service=str(service),
                source=str(source),
                message=safe_msg,
                line_number=line_number
            )
        except Exception as e:
            safe_raw = LogCleaner.redact_secrets(clean_line)
            return ParsedLogRecord(
                raw_text=safe_raw,
                cleaned_text=LogCleaner.clean_text(safe_raw),
                template=LogCleaner.extract_template(safe_raw),
                timestamp=None,
                timestamp_str=None,
                level="INFO",
                service="csv",
                source="raw",
                message=safe_raw,
                line_number=line_number,
                is_malformed=True,
                error_reason=f"CSV parse error: {str(e)}"
            )

    def can_parse(self, sample_lines: List[str]) -> float:
        if not sample_lines:
            return 0.0
        comma_counts = [line.count(',') for line in sample_lines if line.strip()]
        if len(comma_counts) >= 2 and all(c >= 2 for c in comma_counts):
            return 0.8
        return 0.0

class AutoDetectParser:
    """
    Automatically selects the best parser by evaluating confidence scores on sample lines.
    """
    def __init__(self, sample_lines: Optional[List[str]] = None):
        if sample_lines:
            self._parser, self._format_name = self.get_parser(sample_lines)
        else:
            self._parser = StandardLogParser()
            self._format_name = "standard"

    def parse_line(self, line: str, line_number: int) -> ParsedLogRecord:
        return self._parser.parse_line(line, line_number)

    @classmethod
    def get_parser(cls, sample_lines: List[str]) -> Tuple[BaseLogParser, str]:
        parsers = [
            ("json", JSONLogParser()),
            ("nginx_apache", NginxApacheLogParser()),
            ("standard", StandardLogParser()),
            ("csv", CSVLogParser())
        ]
        
        best_name = "standard"
        best_parser = StandardLogParser()
        best_score = -1.0
        
        for name, parser in parsers:
            score = parser.can_parse(sample_lines)
            if score > best_score and score >= 0.3:
                best_score = score
                best_name = name
                best_parser = parser
        
        return best_parser, best_name

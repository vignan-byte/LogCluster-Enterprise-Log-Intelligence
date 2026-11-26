import pytest
from app.ml.preprocessing.cleaner import LogCleaner
from app.ml.preprocessing.parser import (
    StandardLogParser,
    JSONLogParser,
    CSVLogParser,
    NginxApacheLogParser,
    AutoDetectParser
)

def test_log_cleaner_entity_masking():
    raw = "2026-11-22 10:30:15 ERROR User 4521 authentication failed from 192.168.1.10:8080 with session 123e4567-e89b-12d3-a456-426614174000"
    template = LogCleaner.extract_template(raw)
    assert "<*>" in template
    assert "192.168.1.10" not in template
    assert "4521" not in template
    assert "123e4567-e89b-12d3-a456-426614174000" not in template

def test_standard_log_parser():
    parser = StandardLogParser()
    line = "2026-11-22 14:15:30.123 [auth-service] ERROR [security] Failed authentication for admin from 10.0.1.5"
    parsed = parser.parse_line(line, 1)
    
    assert not parsed.is_malformed
    assert parsed.level == "ERROR"
    assert parsed.service == "auth-service"
    assert parsed.source == "security"
    assert "Failed authentication" in parsed.message
    assert parsed.timestamp is not None

def test_json_log_parser():
    parser = JSONLogParser()
    valid_json = '{"timestamp": "2026-11-22T10:00:00Z", "level": "WARN", "service": "payment-svc", "message": "Transaction delayed", "duration_ms": 450}'
    parsed = parser.parse_line(valid_json, 1)
    
    assert not parsed.is_malformed
    assert parsed.level == "WARN"
    assert parsed.service == "payment-svc"
    assert parsed.message == "Transaction delayed"

def test_json_log_parser_malformed():
    parser = JSONLogParser()
    malformed_json = '{"timestamp": "2026-11-22", "level": "WARN", unclosed_json'
    parsed = parser.parse_line(malformed_json, 2)
    
    assert parsed.is_malformed
    assert "Invalid JSON" in parsed.error_reason

def test_nginx_log_parser():
    parser = NginxApacheLogParser()
    line = '198.51.100.12 - - [22/Nov/2026:12:00:00 +0000] "GET /api/v1/products HTTP/1.1" 200 1420 "https://example.com" "Mozilla/5.0"'
    parsed = parser.parse_line(line, 1)
    
    assert not parsed.is_malformed
    assert parsed.level == "INFO"
    assert "GET /api/v1/products" in parsed.message

def test_auto_detect_parser():
    json_samples = [
        '{"level": "INFO", "message": "Order placed", "service": "cart"}',
        '{"level": "ERROR", "message": "DB timeout", "service": "cart"}'
    ]
    parser, name = AutoDetectParser.get_parser(json_samples)
    assert name == "json"
    assert isinstance(parser, JSONLogParser)

def test_utf8_bom_and_microservice_extraction():
    parser = StandardLogParser()
    # UTF-8 BOM on first line
    bom_line = "\ufeff2026-11-26 10:00:00.123 [auth-service] ERROR User 4819 login failed"
    rec = parser.parse_line(bom_line, 1)
    assert rec.timestamp is not None
    assert rec.service == "auth-service"
    assert rec.level == "ERROR"

    # Microservices without brackets
    line2 = "2026-11-26 10:00:01.000 order-service: INFO Checkout started for user 12"
    rec2 = parser.parse_line(line2, 2)
    assert rec2.service == "order-service"

    # Payment service in JSON
    json_parser = JSONLogParser()
    json_line = '{"timestamp": "2026-11-26T10:00:02Z", "level": "WARN", "service": "payment-service", "message": "PSP latency high"}'
    rec3 = json_parser.parse_line(json_line, 3)
    assert rec3.service == "payment-service"

    # Unknown service fallback (never 'app')
    raw_line = "2026-11-26 10:00:03.000 INFO Generic system message without explicit component"
    rec4 = parser.parse_line(raw_line, 4)
    assert rec4.service == "Unknown Service"

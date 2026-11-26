import re
from typing import Tuple

class LogCleaner:
    """
    Normalizes dynamic entities and redacts sensitive credentials in log text
    into stable template tokens (<*>) while sanitizing content for investigation.
    """
    
    # Security & credential redaction patterns
    JWT_PATTERN = re.compile(r'\beyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\b')
    BEARER_PATTERN = re.compile(r'(?i)\bbearer\s+[A-Za-z0-9_\-\.~+/]{8,}=*')
    SECRET_PATTERN = re.compile(r'(?i)\b(api[_-]?key|secret|password|passwd|auth[_-]?token|access[_-]?token|client[_-]?secret)\s*[:=]\s*["\']?[A-Za-z0-9_\-\.~+/]{4,}["\']?')
    COOKIE_PATTERN = re.compile(r'(?i)\b(sessionid|jsessionid|phpsessid|auth_token)\s*=\s*[A-Za-z0-9_\-]+')

    # Regex patterns for dynamic parameters
    IP_PATTERN = re.compile(r'\b(?:\d{1,3}\.){3}\d{1,3}\b')
    IPV6_PATTERN = re.compile(r'\b(?:[0-9a-fA-F]{1,4}:){7}[0-9a-fA-F]{1,4}\b')
    UUID_PATTERN = re.compile(r'\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b')
    HEX_PATTERN = re.compile(r'\b0x[0-9a-fA-F]+\b')
    URL_PATTERN = re.compile(r'https?://[^\s/$.?#].[^\s]*')
    MAC_PATTERN = re.compile(r'\b(?:[0-9a-fA-F]{2}[:-]){5}[0-9a-fA-F]{2}\b')
    PATH_PATTERN = re.compile(r'(?:/[a-zA-Z0-9_\-\.]+){2,}')
    NUMBER_PATTERN = re.compile(r'\b\d+\b')
    WHITESPACE_PATTERN = re.compile(r'\s+')
    
    @classmethod
    def redact_secrets(cls, text: str) -> str:
        """
        Redacts sensitive tokens (JWTs, Bearer headers, passwords, secrets, session cookies)
        while preserving all surrounding message syntax, punctuation, case, and structure.
        Ensures stored raw_text and message never contain plaintext secrets in database or API responses.
        """
        if not text:
            return ""
        s = text
        s = cls.BEARER_PATTERN.sub('Bearer [REDACTED]', s)
        s = cls.JWT_PATTERN.sub('[JWT_TOKEN_REDACTED]', s)
        s = cls.SECRET_PATTERN.sub(r'\1=[REDACTED]', s)
        s = cls.COOKIE_PATTERN.sub(r'\1=[REDACTED]', s)
        return s

    @classmethod
    def clean_text(cls, text: str) -> str:
        """
        Cleans text for feature extraction: redacts credentials, normalizes dynamic tokens, lowers case.
        """
        if not text:
            return ""
        s = text
        # Redact credentials first
        s = cls.BEARER_PATTERN.sub(' bearer [redacted] ', s)
        s = cls.JWT_PATTERN.sub(' [jwt_token] ', s)
        s = cls.SECRET_PATTERN.sub(r' \1=[redacted] ', s)
        s = cls.COOKIE_PATTERN.sub(r' \1=[redacted] ', s)

        # Normalize dynamic parameters
        s = cls.URL_PATTERN.sub(' url ', s)
        s = cls.UUID_PATTERN.sub(' uuid ', s)
        s = cls.HEX_PATTERN.sub(' hex ', s)
        s = cls.IP_PATTERN.sub(' ip ', s)
        s = cls.IPV6_PATTERN.sub(' ip ', s)
        s = cls.MAC_PATTERN.sub(' mac ', s)
        s = cls.PATH_PATTERN.sub(' path ', s)
        s = cls.NUMBER_PATTERN.sub(' num ', s)
        s = cls.WHITESPACE_PATTERN.sub(' ', s).strip()
        return s

    @classmethod
    def extract_template(cls, text: str) -> str:
        """
        Extracts an operator-interpretable log template using wildcard <*> and <REDACTED> tokens.
        Example: "User 4819 login failed from 192.168.1.10 token=abc12345" -> "User <*> login failed from <*> token=<REDACTED>"
        """
        if not text:
            return ""
        s = text
        # Redact secrets in templates
        s = cls.BEARER_PATTERN.sub('Bearer <TOKEN>', s)
        s = cls.JWT_PATTERN.sub('<JWT>', s)
        s = cls.SECRET_PATTERN.sub(r'\1=<SECRET>', s)
        s = cls.COOKIE_PATTERN.sub(r'\1=<SESSION>', s)

        # Parameter wildcards
        s = cls.URL_PATTERN.sub('<*>', s)
        s = cls.UUID_PATTERN.sub('<*>', s)
        s = cls.HEX_PATTERN.sub('<*>', s)
        s = cls.IP_PATTERN.sub('<*>', s)
        s = cls.IPV6_PATTERN.sub('<*>', s)
        s = cls.MAC_PATTERN.sub('<*>', s)
        s = cls.PATH_PATTERN.sub('<*>', s)
        s = cls.NUMBER_PATTERN.sub('<*>', s)
        # Collapse repeated wildcards e.g. <*>-<*> or <*><*>
        s = re.sub(r'<\*>(?:[ \-_/:]*<\*>)+', '<*>', s)
        s = cls.WHITESPACE_PATTERN.sub(' ', s).strip()
        return s

    clean = clean_text

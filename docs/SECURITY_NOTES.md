# LogCluster — Security Architecture & Threat Model

## 1. Threat Mitigation Strategies

### A. Untrusted Log Ingestion & Safe File Handling
- **Path Traversal Protection**: Uploaded files are never written using client-supplied filenames. The backend assigns a cryptographically random UUID v4 (`{uuid}{ext}`) and stores it exclusively within `data/raw/`.
- **MIME & Extension Enforcement**: Only `.log`, `.txt`, `.json`, `.jsonl`, `.csv` are accepted. Executable extensions (`.py`, `.sh`, `.exe`, `.dll`, `.bat`) are immediately rejected.
- **Upload Size Boundaries**: Uploads are capped at 50 MB (configurable in `.env`). Files exceeding the limit are interrupted mid-stream and unlinked from disk.
- **Zero Arbitrary Execution**: Log files are parsed as raw strings and JSON data structures. No `eval()`, `pickle`, or executable code runners are ever executed on uploaded content.

### B. Cross-Site Scripting (XSS) & UI Safety
- **React Auto-Escaping**: All raw log messages, extracted templates, and dynamic strings are rendered through standard React text nodes (`{log.message}`), preventing DOM injection.
- **Strict Content Isolation**: JSON responses use explicit `application/json` and `text/csv` headers.

### C. Injection & Persistence Security
- **Parameterized SQL**: All database operations use SQLAlchemy 2.0 ORM query builders and bound parameters, preventing SQL injection.
- **Cascade Deletion Cleanup**: Deleting a dataset automatically purges associated log records, ML experiments, and safely deletes the raw file from storage.

### D. Information Leakage Prevention
- **Global Exception Sanitization**: Unhandled server exceptions are caught by a global exception middleware returning generic error messages to API consumers, while logging detailed diagnostics server-side.
- **Secret Management**: Environment variables are managed via Pydantic `BaseSettings` and `.env`. No credentials or passwords are committed to source control.

---

## 2. Deployment Boundaries & Limitations
- **Single-User Architecture**: The initial release is designed for single-node local and laboratory environments. It does not implement multi-tenant role-based access control (RBAC) or SSO.
- **Network Boundaries**: In production deployments, the FastAPI service should sit behind a reverse proxy (e.g. Nginx, Cloudflare) with TLS termination.

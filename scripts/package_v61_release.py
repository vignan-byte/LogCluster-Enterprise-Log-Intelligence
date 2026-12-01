import os
import zipfile
import hashlib
import shutil

EXCLUDE_DIRS = {
    ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache",
    ".git", ".idea", ".vscode", "dist", ".next"
}

EXCLUDE_EXTENSIONS = {
    ".pyc", ".pyo", ".pyd", ".wal", ".shm", ".tmp", ".bak", ".zip", ".pem", ".key"
}

EXCLUDE_DB_EXTENSIONS = {".db", ".sqlite", ".sqlite3"}


def compute_sha256(filepath: str) -> str:
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def should_include_log(rel_path: str) -> bool:
    norm = rel_path.replace("\\", "/")
    if norm == "data/samples/regression_500.log":
        return True
    if norm.startswith("backend/tests/fixtures/") and norm.endswith(".log"):
        return True
    return False


def package_release():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.abspath(os.path.join(base_dir, ".."))
    parent_dir = os.path.abspath(os.path.join(project_root, ".."))

    zip_name = "LogCluster_V6.1.0_Production_Reliability_Release.zip"
    zip_path = os.path.join(parent_dir, zip_name)

    print(f"Packaging LogCluster V6.1.0 from: {project_root}")
    file_count = 0

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for root, dirs, files in os.walk(project_root):
            dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]

            rel_root = os.path.relpath(root, project_root).replace("\\", "/")
            # Exclude user raw/processed data and local trained model binaries
            if rel_root.startswith("data/raw") or rel_root.startswith("data/processed") or rel_root.startswith("models"):
                files = [f for f in files if f == ".gitkeep"]

            for file in files:
                full_path = os.path.join(root, file)
                rel_path = os.path.relpath(full_path, project_root)
                norm_rel = rel_path.replace("\\", "/")
                ext = os.path.splitext(file)[1].lower()

                if file == ".env" or (file.startswith(".env.") and file != ".env.example"):
                    continue
                if ext in EXCLUDE_EXTENSIONS or ext in EXCLUDE_DB_EXTENSIONS:
                    continue
                if file.endswith(".db-wal") or file.endswith(".db-shm"):
                    continue
                if ext == ".log" and not should_include_log(rel_path):
                    continue
                if norm_rel in ("data/samples/synthetic_auth_service.log", "data/samples/synthetic_nginx_access.log"):
                    continue

                arcname = os.path.join("LogCluster", rel_path)
                zf.write(full_path, arcname)
                file_count += 1

    sha256_hash = compute_sha256(zip_path)
    size_mb = os.path.getsize(zip_path) / (1024 * 1024)

    print(f"Archive: {zip_path}")
    print(f"File count: {file_count} files")
    print(f"Compressed size: {size_mb:.2f} MB")
    print(f"SHA-256: {sha256_hash}")

    downloads_dir = os.path.expanduser(r"~\Downloads")
    if os.path.exists(downloads_dir):
        dest_dl = os.path.join(downloads_dir, zip_name)
        shutil.copy2(zip_path, dest_dl)
        print(f"Copied release archive to Downloads: {dest_dl}")


if __name__ == "__main__":
    package_release()

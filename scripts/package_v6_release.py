import os
import zipfile
import hashlib
import shutil

EXCLUDE_DIRS = {
    ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache",
    ".git", ".idea", ".vscode", "dist", ".next"
}

EXCLUDE_EXTENSIONS = {
    ".pyc", ".pyo", ".pyd", ".wal", ".shm", ".tmp", ".log"
}

EXCLUDE_FILES = {
    "logcluster.db-wal", "logcluster.db-shm"
}

def compute_sha256(filepath: str) -> str:
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()

def package_release():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.abspath(os.path.join(base_dir, ".."))
    parent_dir = os.path.abspath(os.path.join(project_root, ".."))
    
    zip_name = "LogCluster_V6_Final_Verified_Enterprise_Release.zip"
    zip_path = os.path.join(parent_dir, zip_name)
    
    print(f"Packaging LogCluster V6 from: {project_root}")
    print(f"Target archive: {zip_path}")
    
    file_count = 0
    total_bytes = 0
    
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for root, dirs, files in os.walk(project_root):
            # Prune excluded directories
            dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
            
            for file in files:
                if file in EXCLUDE_FILES:
                    continue
                ext = os.path.splitext(file)[1].lower()
                # Allow regression_500.log in data/samples
                if ext in EXCLUDE_EXTENSIONS and not (file == "regression_500.log" and "samples" in root):
                    continue
                
                full_path = os.path.join(root, file)
                rel_path = os.path.relpath(full_path, project_root)
                arcname = os.path.join("LogCluster", rel_path)
                
                zf.write(full_path, arcname)
                file_count += 1
                total_bytes += os.path.getsize(full_path)

    sha256_hash = compute_sha256(zip_path)
    size_mb = os.path.getsize(zip_path) / (1024 * 1024)

    print("\n--- PACKAGE COMPLETED SUCCESSFULLY ---")
    print(f"Archive: {zip_path}")
    print(f"File count: {file_count} files")
    print(f"Compressed size: {size_mb:.2f} MB")
    print(f"SHA-256: {sha256_hash}")

    # Copy to artifacts directory if available
    artifact_dir = r"C:\Users\duggi\.gemini\antigravity\brain\752d9223-bf90-470c-99e2-407d850259c6"
    if os.path.exists(artifact_dir):
        dest_artifact = os.path.join(artifact_dir, zip_name)
        shutil.copy2(zip_path, dest_artifact)
        print(f"Copied release archive to artifact directory: {dest_artifact}")

    # Also copy to user's Downloads directory for one-click access
    downloads_dir = os.path.expanduser(r"~\Downloads")
    if os.path.exists(downloads_dir):
        dest_dl = os.path.join(downloads_dir, zip_name)
        shutil.copy2(zip_path, dest_dl)
        print(f"Copied release archive to Downloads: {dest_dl}")

if __name__ == "__main__":
    package_release()

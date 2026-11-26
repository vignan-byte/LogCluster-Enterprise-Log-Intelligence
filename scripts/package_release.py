import os
import zipfile
from pathlib import Path

def package_project():
    project_root = Path(__file__).resolve().parent.parent
    output_zip = project_root.parent / "LogCluster_V3_Verified_Release.zip"
    
    exclude_dirs = {
        "node_modules",
        "__pycache__",
        ".pytest_cache",
        ".git",
        ".venv",
        "venv",
        ".system_generated",
        "scratch"
    }
    
    exclude_extensions = {
        ".pyc",
        ".pyo",
        ".db",
        ".sqlite",
        ".log"
    }

    print(f"Creating clean LogCluster V3 release package from: {project_root}")
    print(f"Target archive: {output_zip}")
    
    file_count = 0
    total_size = 0
    
    with zipfile.ZipFile(output_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for root, dirs, files in os.walk(project_root):
            # Prune excluded directories in-place
            dirs[:] = [d for d in dirs if d not in exclude_dirs and not d.startswith(".")]
            
            for file in files:
                ext = Path(file).suffix.lower()
                if ext in exclude_extensions:
                    continue
                if file.startswith(".DS_Store"):
                    continue
                
                full_path = Path(root) / file
                rel_path = full_path.relative_to(project_root.parent)
                
                zf.write(full_path, arcname=str(rel_path))
                file_count += 1
                total_size += full_path.stat().st_size
                
    zip_size_mb = round(output_zip.stat().st_size / (1024 * 1024), 2)
    print(f"\nSuccessfully created {output_zip.name}:")
    print(f"  Files packaged: {file_count}")
    print(f"  Uncompressed size: {round(total_size / (1024 * 1024), 2)} MB")
    print(f"  Compressed archive size: {zip_size_mb} MB")

if __name__ == "__main__":
    package_project()

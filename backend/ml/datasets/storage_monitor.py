"""
FINORA Storage Monitor
Enforces the strict 10.0 GB maximum limit on D:\\FINORA_DATA.
"""

from pathlib import Path

DATA_DIR = Path(r"D:\FINORA_DATA")
MAX_BYTES = 10 * 1024 * 1024 * 1024  # 10.0 GB

def get_directory_size_bytes(directory: Path = DATA_DIR) -> int:
    """Calculate total size of all files in directory in bytes."""
    if not directory.exists():
        return 0
    total = 0
    for p in directory.rglob("*"):
        if p.is_file():
            total += p.stat().st_size
    return total

def check_storage_quota(directory: Path = DATA_DIR) -> dict:
    """Check current usage against the 10 GB quota."""
    size_bytes = get_directory_size_bytes(directory)
    size_mb = round(size_bytes / (1024 * 1024), 2)
    size_gb = round(size_bytes / (1024 * 1024 * 1024), 4)
    pct_used = round((size_bytes / MAX_BYTES) * 100, 2)
    within_limit = size_bytes <= MAX_BYTES
    
    if not within_limit:
        raise ResourceWarning(f"Storage limit exceeded! Current: {size_gb} GB, Max: 10.0 GB")
        
    return {
        "directory": str(directory),
        "size_bytes": size_bytes,
        "size_mb": size_mb,
        "size_gb": size_gb,
        "max_gb": 10.0,
        "percent_used": pct_used,
        "within_limit": within_limit,
    }

if __name__ == "__main__":
    status = check_storage_quota()
    print("FINORA Storage Monitor Status:")
    for k, v in status.items():
        print(f"  {k}: {v}")

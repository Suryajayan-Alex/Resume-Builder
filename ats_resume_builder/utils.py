import os
import re
import shutil
import logging
from pathlib import Path
from datetime import datetime

logger = logging.getLogger("utils")

def sanitise_filename(name: str) -> str:
    # Removes characters not in [a-zA-Z0-9_\-]
    # Replaces spaces with underscores
    # Truncates to 60 characters
    s = name.replace(" ", "_")
    s = re.sub(r'[^a-zA-Z0-9_\-]', '', s)
    return s[:60]

def truncate_text(text: str, max_chars: int = 8000) -> str:
    # Truncates text to max_chars safely (at word boundary)
    if len(text) <= max_chars:
        return text
    
    truncated = text[:max_chars]
    # Find last whitespace to avoid cutting a word
    last_space = truncated.rfind(" ")
    if last_space != -1:
        truncated = truncated[:last_space]
    
    return truncated + "\n[...truncated]"

def format_date_label() -> str:
    # Returns current date as "YYYY-MM-DD"
    return datetime.now().strftime("%Y-%m-%d")

def safe_copy_file(src: str, dst: str) -> bool:
    # Copies file using shutil.copy2
    # Creates destination directory if needed
    try:
        src_path = Path(src)
        dst_path = Path(dst)
        
        if not src_path.exists():
            logger.warning(f"Source file does not exist: {src}")
            return False
            
        dst_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        return True
    except Exception as e:
        logger.error(f"Failed to copy file from {src} to {dst}: {e}")
        return False

def validate_api_key(key: str) -> bool:
    # Returns True if key starts with "AIza" and len > 30
    if not key:
        return False
    return key.startswith("AIza") and len(key) > 30

def estimate_token_count(text: str) -> int:
    # Rough estimate: len(text) // 4
    return len(text) // 4

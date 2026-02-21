"""
Submissions database.
Tracks downloaded submissions to avoid re-downloading.
"""

import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

from .settings import get_settings


@dataclass
class SubmissionEntry:
    """Single submission entry in database."""
    file_id: int = 0
    downloaded_at: str = ""
    
    def __post_init__(self):
        if not self.downloaded_at:
            self.downloaded_at = datetime.now().isoformat()


class SubmissionsDB:
    """JSON-based database for tracking downloaded submissions."""
    
    _instance: Optional['SubmissionsDB'] = None
    _data: dict[int, SubmissionEntry]
    _db_path: Path
    _version: int = 2
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        self._data = {}
        self._db_path = Path(get_settings().system_path) / "furdown.db.json"
        self._load()
    
    def _load(self) -> None:
        """Load database from file."""
        if self._db_path.exists():
            try:
                with open(self._db_path, 'r', encoding='utf-8') as f:
                    raw = json.load(f)
                
                version = raw.get("version", 1)
                submissions = raw.get("submissions", {})
                
                for sub_id, entry in submissions.items():
                    if isinstance(entry, dict):
                        self._data[int(sub_id)] = SubmissionEntry(**entry)
                    else:
                        # Legacy format: just file_id as value
                        self._data[int(sub_id)] = SubmissionEntry(file_id=entry)
                
                print(f"Database loaded: {len(self._data)} submissions")
            except (json.JSONDecodeError, TypeError) as e:
                print(f"Database corrupted, starting fresh: {e}")
                self._data = {}
        else:
            print("No database found, starting fresh.")
    
    def save(self) -> None:
        """Save database to file."""
        try:
            self._db_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Convert to serializable format
            submissions = {}
            for sub_id, entry in self._data.items():
                submissions[str(sub_id)] = {
                    "file_id": entry.file_id,
                    "downloaded_at": entry.downloaded_at
                }
            
            data = {
                "version": self._version,
                "submissions": submissions
            }
            
            with open(self._db_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)
            
            print(f"Database saved: {len(self._data)} submissions")
        except OSError as e:
            print(f"[Error] Failed to save database: {e}")
    
    def exists(self, submission_id: int) -> bool:
        """Check if submission exists in database."""
        return submission_id in self._data
    
    def get_file_id(self, submission_id: int) -> int:
        """Get file ID for a submission, returns 0 if not found."""
        entry = self._data.get(submission_id)
        return entry.file_id if entry else 0
    
    def add(self, submission_id: int, file_id: int = 0) -> bool:
        """
        Add submission to database.
        Returns True if newly added, False if already existed.
        """
        is_new = submission_id not in self._data
        self._data[submission_id] = SubmissionEntry(
            file_id=file_id,
            downloaded_at=datetime.now().isoformat()
        )
        return is_new
    
    def remove(self, submission_id: int) -> bool:
        """
        Remove submission from database.
        Returns True if removed, False if didn't exist.
        """
        if submission_id in self._data:
            del self._data[submission_id]
            return True
        return False
    
    def clear(self) -> None:
        """Clear all entries from database."""
        self._data.clear()
        self.save()
    
    def count(self) -> int:
        """Get total number of submissions in database."""
        return len(self._data)
    
    def get_all_ids(self) -> list[int]:
        """Get all submission IDs in database."""
        return list(self._data.keys())


# Convenience functions
def get_db() -> SubmissionsDB:
    """Get the database singleton instance."""
    return SubmissionsDB()


def reload_db() -> None:
    """Force reload database from disk."""
    SubmissionsDB._instance = None
    SubmissionsDB()

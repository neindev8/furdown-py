"""
Submission properties dataclass.
Holds all metadata for a single FurAffinity submission.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class SubmissionProps:
    """Properties extracted from a FurAffinity submission page."""
    
    # Core identifiers
    submid: str = ""           # Submission ID
    url: str = ""              # Direct download URL
    artist: str = ""           # Artist username
    
    # File identifiers
    fileid: str = ""           # Initial file ID (constant)
    curfileid: str = ""        # Current file ID (changes on updates)
    
    # Filename components
    filefull: str = ""         # Full original filename
    filepart: str = ""         # Filename with extension
    filepartne: str = ""       # Filename without extension
    ext: str = ""              # File extension
    
    # Metadata
    title: str = ""            # Submission title
    
    # Publication date components
    pdyear: str = ""           # Year (4 digits)
    pdmon: str = ""            # Month (2 digits)
    pdday: str = ""            # Day (2 digits)
    pdhour: str = ""           # Hour (2 digits)
    pdmin: str = ""            # Minute (2 digits)
    pdsec: str = ""            # Second (2 digits)
    
    # Location flags
    is_scraps: bool = False    # Whether submission is in scraps
    
    def fill_date_from_datetime(self, dt: datetime) -> None:
        """Fill date fields from a datetime object."""
        self.pdyear = f"{dt.year:04d}"
        self.pdmon = f"{dt.month:02d}"
        self.pdday = f"{dt.day:02d}"
        self.pdhour = f"{dt.hour:02d}"
        self.pdmin = f"{dt.minute:02d}"
        self.pdsec = f"{dt.second:02d}"
    
    def to_template_dict(self) -> dict[str, str]:
        """Convert to dictionary for template substitution."""
        return {
            "SUBMID": self.submid,
            "URL": self.url,
            "ARTIST": self.artist,
            "FILEID": self.fileid,
            "CURFILEID": self.curfileid,
            "FILEFULL": self.filefull,
            "FILEPART": self.filepart,
            "FILEPARTNE": self.filepartne,
            "EXT": self.ext,
            "TITLE": self.title,
            "PDYEAR": self.pdyear,
            "PDMON": self.pdmon,
            "PDDAY": self.pdday,
            "PDHOUR": self.pdhour,
            "PDMIN": self.pdmin,
            "PDSEC": self.pdsec,
        }

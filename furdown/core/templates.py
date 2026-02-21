"""
Filename template engine.
Handles variable substitution for download filenames.
"""

import re
from pathlib import Path
from typing import Optional

from .submission import SubmissionProps
from ..storage.settings import get_settings


# Characters not allowed in filenames
INVALID_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def strip_invalid_filename_chars(name: str) -> str:
    """Remove characters that are invalid in filenames."""
    return INVALID_FILENAME_CHARS.sub('_', name)


def apply_template(
    template: str,
    props: SubmissionProps,
    scraps_value: Optional[str] = None
) -> str:
    """
    Apply template substitution to generate a filename.
    
    Args:
        template: Template string with %VARIABLE% placeholders
        props: SubmissionProps with values to substitute
        scraps_value: Optional override for %SCRAPS% value
    
    Returns:
        Processed filename string
    """
    settings = get_settings()
    
    # Determine scraps template value
    if scraps_value is not None:
        scraps = scraps_value
    elif props.is_scraps:
        scraps = settings.scraps_template_active
    else:
        scraps = settings.scraps_template_passive
    
    # Start with template
    result = template
    
    # Replace %SCRAPS% first
    result = result.replace("%SCRAPS%", scraps)
    
    # Replace all other variables
    template_dict = props.to_template_dict()
    for key, value in template_dict.items():
        placeholder = f"%{key}%"
        result = result.replace(placeholder, value)
    
    # Normalize path separators
    result = result.replace("\\", "/")
    
    return result


def generate_filename(props: SubmissionProps) -> str:
    """Generate submission filename from template."""
    settings = get_settings()
    return apply_template(settings.filename_template, props)


def generate_description_filename(props: SubmissionProps) -> str:
    """Generate description filename from template."""
    settings = get_settings()
    return apply_template(settings.descr_filename_template, props)


def get_full_path(filename: str) -> Path:
    """Get full path by combining download directory with filename."""
    settings = get_settings()
    return Path(settings.download_path) / filename


def ensure_parent_directory(filepath: Path) -> bool:
    """
    Ensure parent directory exists.
    Returns True if successful, False otherwise.
    """
    try:
        filepath.parent.mkdir(parents=True, exist_ok=True)
        return True
    except OSError as e:
        print(f"[Error] Failed to create directory: {e}")
        return False


# Template help text for UI
TEMPLATE_HELP = """
Available template variables:
  %SUBMID%     - Submission ID
  %ARTIST%     - Artist username
  %TITLE%      - Submission title
  %FILEID%     - File ID (initial, constant)
  %CURFILEID%  - File ID (current, changes when updated)
  %FILEPART%   - Original filename with extension
  %FILEPARTNE% - Original filename without extension
  %EXT%        - File extension
  %PDYEAR%     - Publication year (4 digits)
  %PDMON%      - Publication month (2 digits)
  %PDDAY%      - Publication day (2 digits)
  %PDHOUR%     - Publication hour (2 digits)
  %PDMIN%      - Publication minute (2 digits)
  %PDSEC%      - Publication second (2 digits)
  %SCRAPS%     - Scraps indicator (configurable)
""".strip()

"""
Application core.
Orchestrates gallery listing, submission processing, and downloads.
"""

import asyncio
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Callable

from .downloader import get_client, file_hash
from .parser import (
    parse_fa_url, build_gallery_url, fix_gallery_url,
    parse_gallery_page, get_favorites_next_id, get_inbox_next_page,
    parse_submission_page, extract_description_html,
    GalleryEntry, InboxPagination
)
from .templates import (
    generate_filename, generate_description_filename,
    get_full_path, ensure_parent_directory
)
from .submission import SubmissionProps
from ..storage.settings import get_settings
from ..storage.database import get_db


@dataclass
class ProcessingResults:
    """Results from processing submissions."""
    processed_count: int = 0
    failed_pages: list[str] = field(default_factory=list)
    failed_downloads: list[str] = field(default_factory=list)


@dataclass
class SubmissionTask:
    """Parsed submission task from input."""
    submission_id: str
    file_id: int = 0
    is_scraps: bool = False


class AppCore:
    """Main application logic."""
    
    def __init__(self):
        self.default_user_id: str = ""
        self.is_initialized: bool = False
        self._progress_callback: Optional[Callable[[int, int, str], None]] = None
    
    def set_progress_callback(self, callback: Optional[Callable[[int, int, str], None]]) -> None:
        """
        Set callback for progress updates.
        Callback signature: (current, total, message)
        """
        self._progress_callback = callback
    
    def _report_progress(self, current: int, total: int, message: str = "") -> None:
        """Report progress to callback if set."""
        if self._progress_callback:
            self._progress_callback(current, total, message)
    
    async def init(self) -> bool:
        """
        Initialize the app by checking authentication.
        
        Returns:
            True if authenticated successfully
        """
        print("Checking authorization...")
        
        client = get_client()
        is_auth, username, error = await client.check_auth()
        
        if not is_auth:
            print(f"Auth failed: {error}")
            return False
        
        print("Auth check completed successfully.")
        
        if username:
            self.default_user_id = username
            print(f"Logged in as: {username}")
        else:
            print("Warning: Could not determine username")
        
        self.is_initialized = True
        return True
    
    async def build_submissions_list(self, gallery_url: str) -> Optional[list[SubmissionTask]]:
        """
        Build list of submissions from a gallery URL.
        
        Args:
            gallery_url: URL to gallery, scraps, favorites, folder, or single submission
        
        Returns:
            List of SubmissionTask objects, or None on error
        """
        print(f"[Core] build_submissions_list called with: '{gallery_url}'")
        url = fix_gallery_url(gallery_url)
        parsed = parse_fa_url(url)
        
        print(f"[Core] Fixed URL: '{url}'")
        print(f"[Core] Parsed result: {parsed}")
        
        if parsed is None:
            print(f"Error: Cannot parse URL: {url}")
            print("Supported: gallery, scraps, favorites, folder, submission, submissions inbox")
            return None
        
        # Handle single submission
        if parsed.url_type == "submission":
            return [SubmissionTask(submission_id=parsed.submission_id)]
        
        print(f"Building submissions list for {url}")
        
        client = get_client()
        entries: list[GalleryEntry] = []
        is_scraps = parsed.url_type == "scraps"
        
        # Pagination state
        page = 0
        fav_next_id: Optional[int] = None
        inbox_pagination: Optional[InboxPagination] = None
        
        self._report_progress(0, 0, "Building submissions list...")
        
        while True:
            page += 1
            
            # Build page URL
            if parsed.url_type == "favorites" and fav_next_id is not None:
                page_url = f"{url}/{fav_next_id}/next"
            elif parsed.url_type == "inbox" and inbox_pagination is not None:
                page_url = f"{url}/{inbox_pagination.direction}~{inbox_pagination.timestamp}@{inbox_pagination.spp}/"
            else:
                page_url = build_gallery_url(parsed, page)
            
            # Fetch page
            html = await client.get_page(page_url)
            if html is None:
                print(f"Error: Failed to get page {page_url}")
                return None
            
            # Parse submissions
            page_entries = parse_gallery_page(html, is_scraps)
            
            if not page_entries:
                print(f"Reached empty page. Total elements: {len(entries)}")
                break
            
            entries.extend(page_entries)
            self._report_progress(len(entries), 0, f"Found {len(entries)} submissions...")
            
            # Handle pagination
            if parsed.url_type == "favorites":
                fav_next_id = get_favorites_next_id(html)
                if fav_next_id is None:
                    print("Last favorites page reached.")
                    break
            
            elif parsed.url_type == "inbox":
                current_ts = inbox_pagination.timestamp if inbox_pagination else 0
                current_dir = inbox_pagination.direction if inbox_pagination else "new"
                inbox_pagination = get_inbox_next_page(html, current_dir, current_ts)
                if inbox_pagination is None:
                    print("Last inbox page reached.")
                    break
        
        # Convert to tasks
        tasks = [
            SubmissionTask(
                submission_id=e.submission_id,
                file_id=int(e.file_id) if e.file_id.isdigit() else 0,
                is_scraps=e.is_scraps
            )
            for e in entries
        ]
        
        return tasks
    
    async def process_submissions(
        self,
        tasks: list[SubmissionTask],
        save_descriptions: bool = False,
        update_mode: bool = False
    ) -> ProcessingResults:
        """
        Process a list of submissions.
        
        Args:
            tasks: List of submission tasks to process
            save_descriptions: Whether to save HTML descriptions
            update_mode: Whether to check for updates
        
        Returns:
            ProcessingResults with counts and failures
        """
        print(f"Processing {len(tasks)} submissions...")
        
        results = ProcessingResults()
        settings = get_settings()
        db = get_db()
        client = get_client()
        
        total = len(tasks)
        
        # Process in reverse order (oldest first, like original)
        for idx, task in enumerate(reversed(tasks)):
            current = idx + 1
            sub_id = task.submission_id
            sub_id_int = int(sub_id) if sub_id.isdigit() else 0
            
            self._report_progress(current, total, f"Processing #{sub_id}")
            
            print(f"\n> Processing submission {sub_id}" +
                  (f" (file id {task.file_id})" if task.file_id else ""))
            
            # Check if can skip without network request
            db_exists = db.exists(sub_id_int)
            db_file_id = db.get_file_id(sub_id_int)
            
            if db_exists and settings.download_only_once:
                if not update_mode:
                    print("Skipped (present in DB)")
                    continue
                elif update_mode and db_file_id == task.file_id and db_file_id != 0:
                    print("Skipped (present in DB, file ID matches)")
                    continue
                else:
                    print("Present in DB but may be updated, checking...")
            
            # Fetch submission page
            sub_url = f"https://www.furaffinity.net/view/{sub_id}"
            html = await client.get_page(sub_url)
            
            if html is None:
                print(f"Failed to get page for #{sub_id}")
                results.failed_pages.append(sub_id)
                continue
            
            # Parse submission
            props = parse_submission_page(html, sub_id)
            if props is None:
                print(f"Failed to parse submission #{sub_id}")
                results.failed_pages.append(sub_id)
                continue
            
            # Apply scraps from task if known
            if task.is_scraps:
                props.is_scraps = True
            
            # Generate filenames
            filename = generate_filename(props)
            filepath = get_full_path(filename)
            
            # Ensure directories exist
            if not ensure_parent_directory(filepath):
                print("Failed to create directories")
                continue
            
            # Save description if requested
            if save_descriptions:
                desc_filename = generate_description_filename(props)
                desc_filepath = get_full_path(desc_filename)
                
                if ensure_parent_directory(desc_filepath):
                    try:
                        desc_html = extract_description_html(html, props)
                        desc_filepath.write_text(desc_html, encoding="utf-8")
                        print(f"Description saved: {desc_filename}")
                    except OSError as e:
                        print(f"Error saving description: {e}")
            
            # Check if file exists
            file_exists = filepath.exists()
            cur_file_id = int(props.curfileid) if props.curfileid.isdigit() else 0
            init_file_id = int(props.fileid) if props.fileid.isdigit() else 0
            
            print(f"Target: {filename}" + (" (exists)" if file_exists else ""))
            
            # Determine if we should download
            should_download = True
            may_be_useless = False
            old_hash = ""
            
            if settings.download_only_once:
                if not update_mode and file_exists:
                    if init_file_id != cur_file_id:
                        print(f"Note: Exists locally but may be updated (run in update mode)")
                        db.add(sub_id_int)
                    else:
                        print("Already exists, skipping")
                        db.add(sub_id_int, cur_file_id)
                    should_download = False
                
                elif update_mode and db_file_id == cur_file_id and db_file_id != 0:
                    print("Already downloaded (DB file ID matches)")
                    should_download = False
            else:
                # Not download-only-once mode
                if not update_mode and file_exists:
                    db.add(sub_id_int, cur_file_id if init_file_id == cur_file_id else 0)
                    print("Already exists, skipping")
                    should_download = False
                
                elif update_mode and file_exists and db_file_id == cur_file_id and db_file_id != 0:
                    print("Already exists, skipping")
                    should_download = False
            
            if not should_download:
                continue
            
            # Handle versioned filename if file exists
            download_path = filepath
            if file_exists:
                old_hash = file_hash(filepath)
                download_path = filepath.parent / f"{filepath.stem} [v.{cur_file_id}]{filepath.suffix}"
                
                if not (cur_file_id != db_file_id and db_file_id != 0):
                    print("Info: Downloading to compare against local file")
                    may_be_useless = True
            
            # Download file
            success = await client.download_file(props.url, download_path)
            
            if not success:
                print(f"Failed to download #{sub_id}")
                results.failed_downloads.append(sub_id)
                continue
            
            # Update database
            db.add(sub_id_int, cur_file_id)
            
            # Check if download was actually needed
            if may_be_useless and download_path.exists():
                new_hash = file_hash(download_path)
                if new_hash == old_hash:
                    print("Note: Downloaded file matches existing, removing duplicate")
                    download_path.unlink()
            
            print(f"Done: #{sub_id}")
            results.processed_count += 1
        
        # Save database
        db.save()
        
        # Save failure logs
        self._save_failure_logs(results)
        
        return results
    
    def _save_failure_logs(self, results: ProcessingResults) -> None:
        """Save failure logs to system directory."""
        if not results.failed_pages and not results.failed_downloads:
            return
        
        settings = get_settings()
        system_path = Path(settings.system_path)
        
        try:
            if results.failed_pages:
                log_path = system_path / "get_sub_page_failed.log"
                log_path.write_text("\n".join(results.failed_pages), encoding="utf-8")
            
            if results.failed_downloads:
                log_path = system_path / "download_failed.log"
                log_path.write_text("\n".join(results.failed_downloads), encoding="utf-8")
        except OSError as e:
            print(f"Failed to save failure logs: {e}")
    
    async def process_url(
        self,
        url: str,
        save_descriptions: bool = False,
        update_mode: bool = False
    ) -> ProcessingResults:
        """
        Process a URL (gallery or file of URLs).
        
        Args:
            url: Gallery URL or $filepath for file of URLs
            save_descriptions: Whether to save descriptions
            update_mode: Whether to check for updates
        
        Returns:
            ProcessingResults
        """
        print(f"\n[Core] process_url called with: '{url}'")
        all_tasks: list[SubmissionTask] = []
        
        if url.startswith("$"):
            # Load URLs from file
            filepath = Path(url[1:])
            if not filepath.exists():
                raise FileNotFoundError(f"URL list file not found: {filepath}")
            
            urls = filepath.read_text(encoding="utf-8").strip().split("\n")
            
            for line in urls:
                line = line.strip()
                if not line:
                    continue
                
                tasks = await self.build_submissions_list(line)
                if tasks:
                    all_tasks.extend(tasks)
                else:
                    print(f"Note: No submissions found for {line}")
        else:
            print(f"[Core] Building submissions list for URL...")
            tasks = await self.build_submissions_list(url)
            if tasks:
                all_tasks = tasks
                print(f"[Core] Found {len(all_tasks)} submissions to process")
            else:
                print(f"[Core] No tasks returned from build_submissions_list")
        
        # Save submissions list
        self._save_submissions_list(all_tasks)
        
        # Process all submissions
        print(f"[Core] Starting process_submissions with {len(all_tasks)} tasks")
        result = await self.process_submissions(all_tasks, save_descriptions, update_mode)
        print(f"[Core] process_url completed: {result}")
        return result
    
    def _save_submissions_list(self, tasks: list[SubmissionTask]) -> None:
        """Save submissions list to system directory."""
        settings = get_settings()
        try:
            log_path = Path(settings.system_path) / "latest_subs.log"
            lines = [t.submission_id for t in tasks]
            log_path.write_text("\n".join(lines), encoding="utf-8")
            print(f"Submissions list saved to latest_subs.log ({len(lines)} entries)")
        except OSError as e:
            print(f"Failed to save submissions list: {e}")
    
    def parse_submission_ids(self, text: str) -> list[SubmissionTask]:
        """
        Parse submission IDs from text input.
        
        Accepts:
        - Plain IDs: 12345678
        - URLs: https://www.furaffinity.net/view/12345678
        - With file ID: 12345678#87654321
        
        Args:
            text: Multi-line text with IDs or URLs
        
        Returns:
            List of SubmissionTask objects
        """
        import re
        
        tasks: list[SubmissionTask] = []
        
        # Clean up text
        text = text.lower()
        text = text.replace("https://", "").replace("http://", "")
        text = text.replace("www.", "")
        text = text.replace("furaffinity.net/view/", "")
        text = text.replace("furaffinity.net/full/", "")
        text = text.replace("/", "")
        
        for line in text.split("\n"):
            line = line.strip()
            if not line:
                continue
            
            # Parse ID#FileID format
            match = re.match(r'^(\d+)(?:#(\d+))?$', line)
            if match:
                sub_id = match.group(1)
                file_id = int(match.group(2)) if match.group(2) else 0
                tasks.append(SubmissionTask(submission_id=sub_id, file_id=file_id))
        
        return tasks


# Global instance
_core: Optional[AppCore] = None


def get_core() -> AppCore:
    """Get the global AppCore instance."""
    global _core
    if _core is None:
        _core = AppCore()
    return _core

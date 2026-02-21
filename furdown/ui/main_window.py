"""
Main application window.
Integrates all tabs and manages application flow.
"""

import asyncio
from enum import Enum, auto
from typing import Optional, Any
from dataclasses import dataclass

from PyQt6.QtCore import Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtWidgets import (
    QMainWindow, QTabWidget, QWidget, QVBoxLayout,
    QMessageBox, QProgressDialog, QApplication, QStatusBar, QLabel
)

from .widgets.tasks_tab import TasksTab
from .widgets.settings_tab import SettingsTab
from .widgets.database_tab import DatabaseTab
from ..core.app import get_core, SubmissionTask
from ..storage.database import get_db
from ..storage.settings import get_settings


class AutoScanState(Enum):
    """States for auto-scan mode."""
    IDLE = auto()           # Not running
    SCANNING = auto()       # Building submission list
    DOWNLOADING = auto()    # Downloading files
    WAITING = auto()        # Waiting for next scan
    STOPPING = auto()       # Stop requested, finishing current download


@dataclass
class DownloadResults:
    """Results from a download operation."""
    processed_count: int = 0
    failed_pages: list = None
    failed_downloads: list = None
    
    def __post_init__(self):
        if self.failed_pages is None:
            self.failed_pages = []
        if self.failed_downloads is None:
            self.failed_downloads = []


class DownloadWorker(QThread):
    """Worker thread for download operations."""
    
    progress = pyqtSignal(int, int, str)  # current, total, message
    finished = pyqtSignal(object)  # results or exception
    error = pyqtSignal(str)  # error message
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._url: Optional[str] = None
        self._tasks: Optional[list] = None
        self._descriptions: bool = False
        self._update_mode: bool = False
        self._mode: str = "gallery"  # "gallery" or "list"
    
    def setup_gallery(self, url: str, descriptions: bool, update_mode: bool) -> None:
        """Configure for gallery download."""
        self._url = url
        self._descriptions = descriptions
        self._update_mode = update_mode
        self._mode = "gallery"
    
    def setup_list(self, tasks: list, descriptions: bool, update_mode: bool) -> None:
        """Configure for list download."""
        self._tasks = tasks
        self._descriptions = descriptions
        self._update_mode = update_mode
        self._mode = "list"
    
    def run(self) -> None:
        """Run the download operation."""
        print(f"[Worker] Starting run(), mode: {self._mode}")
        try:
            # Create new event loop for this thread
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            try:
                if self._mode == "gallery":
                    print(f"[Worker] Processing gallery: {self._url}")
                    result = loop.run_until_complete(
                        self._process_gallery()
                    )
                else:
                    print(f"[Worker] Processing list: {len(self._tasks or [])} tasks")
                    result = loop.run_until_complete(
                        self._process_list()
                    )
                print(f"[Worker] Finished successfully, emitting result: {result}")
                self.finished.emit(result)
            finally:
                loop.close()
                
        except Exception as e:
            import traceback
            print(f"[Worker] Exception: {e}")
            traceback.print_exc()
            self.error.emit(str(e))
    
    async def _process_gallery(self) -> DownloadResults:
        """Process gallery download."""
        core = get_core()
        
        # Progress callback
        def on_progress(current: int, total: int, message: str):
            self.progress.emit(current, total, message)
        
        core.set_progress_callback(on_progress)
        
        try:
            results = await core.process_url(
                self._url, 
                self._descriptions, 
                self._update_mode
            )
            return results
        finally:
            core.set_progress_callback(None)
    
    async def _process_list(self) -> DownloadResults:
        """Process submissions list download."""
        core = get_core()
        
        # Progress callback
        def on_progress(current: int, total: int, message: str):
            self.progress.emit(current, total, message)
        
        core.set_progress_callback(on_progress)
        
        try:
            results = await core.process_submissions(
                self._tasks,
                self._descriptions,
                self._update_mode
            )
            return results
        finally:
            core.set_progress_callback(None)


class MainWindow(QMainWindow):
    """Main application window."""
    
    def __init__(self, default_user: str = ""):
        super().__init__()
        self.default_user = default_user
        self._progress_dialog: Optional[QProgressDialog] = None
        self._worker: Optional[DownloadWorker] = None
        
        # Auto-scan state
        self._auto_scan_state = AutoScanState.IDLE
        self._auto_scan_url: str = ""
        self._auto_scan_descriptions: bool = False
        self._auto_scan_update_mode: bool = False
        
        # Timers
        self._scan_timer = QTimer(self)
        self._scan_timer.setSingleShot(True)  # Only fire once per schedule
        self._scan_timer.timeout.connect(self._on_scan_timer)
        self._countdown_timer = QTimer(self)
        self._countdown_timer.timeout.connect(self._on_countdown_tick)
        self._countdown_remaining: int = 0  # Seconds remaining
        self._scan_scheduled_at: int = 0  # Track when scan was scheduled
        
        self.setWindowTitle("furdown :: tasks")
        self.setMinimumSize(620, 450)
        
        self._setup_ui()
        self._connect_signals()
    
    def _setup_ui(self) -> None:
        """Set up the UI components."""
        # Central widget
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(5, 5, 5, 5)
        
        # Tab widget
        self.tabs = QTabWidget()
        
        # Tasks tab
        self.tasks_tab = TasksTab(self.default_user)
        self.tabs.addTab(self.tasks_tab, "Tasks")
        
        # Settings tab
        self.settings_tab = SettingsTab()
        self.tabs.addTab(self.settings_tab, "Settings")
        
        # Database tab
        self.database_tab = DatabaseTab()
        self.tabs.addTab(self.database_tab, "Database")
        
        layout.addWidget(self.tabs)
        
        # Status bar
        self._status_bar = QStatusBar()
        self.setStatusBar(self._status_bar)
        self._status_label = QLabel("Ready")
        self._status_bar.addWidget(self._status_label, 1)
        
    def _connect_signals(self) -> None:
        """Connect widget signals."""
        # Tasks tab - auto-scan
        self.tasks_tab.auto_scan_start_requested.connect(self._on_auto_scan_start)
        self.tasks_tab.auto_scan_stop_requested.connect(self._on_auto_scan_stop)
        
        # Tasks tab - list downloads (kept separate from auto-scan)
        self.tasks_tab.download_list_requested.connect(self._on_download_list)
        
        # Settings tab
        self.settings_tab.settings_saved.connect(self._on_settings_saved)
    
    def _on_settings_saved(self) -> None:
        """Handle settings saved."""
        # Switch back to tasks tab
        self.tabs.setCurrentWidget(self.tasks_tab)
    
    # ==================== Auto-Scan Methods ====================
    
    def _on_auto_scan_start(self, url: str, descriptions: bool, update_mode: bool) -> None:
        """Start auto-scan mode."""
        print(f"\n{'='*50}")
        print(f"[AutoScan] GO! pressed")
        print(f"[AutoScan] URL received: '{url}'")
        print(f"[AutoScan] Descriptions: {descriptions}, Update mode: {update_mode}")
        print(f"[AutoScan] Current state before start: {self._auto_scan_state}")
        print(f"{'='*50}\n")
        
        if not url:
            print("[AutoScan] ERROR: Empty URL received!")
            self._update_status("Error: Empty URL")
            return
        
        self._auto_scan_url = url
        self._auto_scan_descriptions = descriptions
        self._auto_scan_update_mode = update_mode
        
        # Update UI state
        self.tasks_tab.set_auto_scan_state(True)
        self._update_status("Starting download...")
        
        # Start first scan immediately - this downloads from URL
        self._start_scan()
    
    def _on_auto_scan_stop(self) -> None:
        """Request stop of auto-scan mode."""
        print(f"[AutoScan] Stop requested, current state: {self._auto_scan_state}")
        
        # Stop timers first
        self._scan_timer.stop()
        self._countdown_timer.stop()
        
        if self._auto_scan_state in (AutoScanState.DOWNLOADING, AutoScanState.SCANNING):
            # Mark as stopping, will complete current download
            self._auto_scan_state = AutoScanState.STOPPING
            self._update_status("Stopping... (waiting for current download)")
        else:
            # Can stop immediately
            self._stop_auto_scan()
    
    def _stop_auto_scan(self) -> None:
        """Actually stop auto-scan mode."""
        self._auto_scan_state = AutoScanState.IDLE
        self._auto_scan_url = ""
        self.tasks_tab.set_auto_scan_state(False)
        self._update_status("Stopped")
        print("[AutoScan] Stopped")
    
    def _start_scan(self) -> None:
        """Start a scan cycle."""
        print(f"[AutoScan] _start_scan() called, current state: {self._auto_scan_state}")
        print(f"[AutoScan] URL to scan: {self._auto_scan_url}")
        
        # Safety check - don't start if already running
        if self._worker is not None and self._worker.isRunning():
            print("[AutoScan] WARNING: Worker still running, skipping scan")
            return
        
        self._auto_scan_state = AutoScanState.SCANNING
        self._update_status("Scanning...")
        
        # Create and start worker
        self._worker = DownloadWorker(self)
        self._worker.setup_gallery(
            self._auto_scan_url,
            self._auto_scan_descriptions,
            self._auto_scan_update_mode
        )
        self._worker.progress.connect(self._on_scan_progress)
        self._worker.finished.connect(self._on_scan_finished)
        self._worker.error.connect(self._on_scan_error)
        
        print("[AutoScan] Starting worker thread...")
        self._worker.start()
        print(f"[AutoScan] Worker started: {self._worker.isRunning()}")
    
    def _on_scan_progress(self, current: int, total: int, message: str) -> None:
        """Handle progress during auto-scan."""
        if self._auto_scan_state in (AutoScanState.SCANNING, AutoScanState.DOWNLOADING):
            self._auto_scan_state = AutoScanState.DOWNLOADING
            if total > 0:
                self._update_status(f"Downloading {current}/{total}: {message}")
            else:
                self._update_status(message)
    
    def _on_scan_finished(self, results) -> None:
        """Handle scan completion."""
        print(f"[AutoScan] _on_scan_finished called, results: {results}")
        self._worker = None
        
        # Check if stop was requested
        if self._auto_scan_state == AutoScanState.STOPPING:
            self._stop_auto_scan()
            return
        
        # Log results
        if results:
            processed = getattr(results, 'processed_count', 0)
            failed_pages = len(getattr(results, 'failed_pages', []))
            failed_downloads = len(getattr(results, 'failed_downloads', []))
            print(f"[AutoScan] Scan complete: {processed} processed, {failed_pages} failed pages, {failed_downloads} failed downloads")
            
            # Show brief status before countdown
            if processed > 0:
                self._update_status(f"Downloaded: {processed} files. Preparing next scan...")
            else:
                self._update_status("No new files. Preparing next scan...")
        else:
            print("[AutoScan] Scan complete: no results returned")
            self._update_status("Scan complete. Preparing next scan...")
        
        # Brief delay to show status before countdown starts
        QTimer.singleShot(2000, self._schedule_next_scan)
    
    def _on_scan_error(self, message: str) -> None:
        """Handle scan error."""
        self._worker = None
        print(f"[AutoScan] Error: {message}")
        
        # Check if stop was requested
        if self._auto_scan_state == AutoScanState.STOPPING:
            self._stop_auto_scan()
            return
        
        # Schedule retry
        self._update_status(f"Error: {message}. Retrying...")
        self._schedule_next_scan()
    
    def _schedule_next_scan(self) -> None:
        """Schedule the next scan cycle."""
        import time
        
        self._auto_scan_state = AutoScanState.WAITING
        
        settings = get_settings()
        interval_seconds = settings.scan_interval_minutes * 60
        self._countdown_remaining = interval_seconds
        self._scan_scheduled_at = int(time.time())
        
        print(f"[AutoScan] Next scan scheduled in {interval_seconds} seconds")
        
        # Start countdown display timer (every second)
        self._countdown_timer.start(1000)
        self._update_countdown_status()
        
        # Schedule actual scan - use singleShot for reliability
        self._scan_timer.start(interval_seconds * 1000)
        print(f"[AutoScan] Timer started: {self._scan_timer.isActive()}, interval: {self._scan_timer.interval()}ms")
    
    def _on_scan_timer(self) -> None:
        """Called when scan timer fires."""
        print(f"[AutoScan] Timer fired! State: {self._auto_scan_state}")
        
        self._countdown_timer.stop()
        
        if self._auto_scan_state == AutoScanState.WAITING:
            print("[AutoScan] Starting new scan cycle...")
            self._start_scan()
        else:
            print(f"[AutoScan] Timer fired but state is {self._auto_scan_state}, ignoring")
    
    def _on_countdown_tick(self) -> None:
        """Update countdown display."""
        import time
        
        if self._auto_scan_state != AutoScanState.WAITING:
            self._countdown_timer.stop()
            return
        
        # Calculate remaining time based on real clock
        elapsed = int(time.time()) - self._scan_scheduled_at
        settings = get_settings()
        total_interval = settings.scan_interval_minutes * 60
        self._countdown_remaining = max(0, total_interval - elapsed)
        
        if self._countdown_remaining > 0:
            self._update_countdown_status()
        else:
            # Fallback: if timer didn't fire, trigger scan manually
            print("[AutoScan] Countdown reached 0, checking if scan timer fired...")
            if not self._scan_timer.isActive() and self._auto_scan_state == AutoScanState.WAITING:
                print("[AutoScan] Timer not active, triggering scan manually")
                self._countdown_timer.stop()
                self._start_scan()
    
    def _update_countdown_status(self) -> None:
        """Update status bar with countdown."""
        minutes = self._countdown_remaining // 60
        seconds = self._countdown_remaining % 60
        self._update_status(f"Next scan in {minutes}:{seconds:02d}")
    
    def _update_status(self, message: str) -> None:
        """Update status bar message."""
        self._status_label.setText(message)
    
    # ==================== List Download Methods ====================
    
    def _on_download_list(self, ids: list[str], descriptions: bool, update_mode: bool) -> None:
        """Handle submission list download request."""
        # Don't allow if auto-scan is downloading
        if self._auto_scan_state in (AutoScanState.SCANNING, AutoScanState.DOWNLOADING):
            QMessageBox.warning(
                self, "Warning",
                "Cannot start list download while auto-scan is downloading.\n"
                "Wait for current download to finish or stop auto-scan."
            )
            return
        
        print(f"Download list: {len(ids)} submissions")
        
        tasks = [SubmissionTask(submission_id=id_) for id_ in ids]
        
        self._show_progress("Processing submissions...")
        self.tasks_tab.set_enabled(False)
        
        # Pause auto-scan countdown if running
        was_waiting = self._auto_scan_state == AutoScanState.WAITING
        if was_waiting:
            self._scan_timer.stop()
            self._countdown_timer.stop()
        
        # Create and start worker
        self._worker = DownloadWorker(self)
        self._worker.setup_list(tasks, descriptions, update_mode)
        self._worker.progress.connect(self._on_progress)
        self._worker.finished.connect(lambda r: self._on_list_finished(r, was_waiting))
        self._worker.error.connect(lambda m: self._on_list_error(m, was_waiting))
        self._worker.start()
    
    def _on_progress(self, current: int, total: int, message: str) -> None:
        """Handle progress update from worker."""
        if self._progress_dialog:
            if total > 0:
                self._progress_dialog.setMaximum(total)
                self._progress_dialog.setValue(current)
            self._progress_dialog.setLabelText(message)
    
    def _on_list_finished(self, results, was_auto_scan_waiting: bool) -> None:
        """Handle list download completion."""
        self._hide_progress()
        self.tasks_tab.set_enabled(True)
        self._worker = None
        
        # Resume auto-scan if it was waiting
        if was_auto_scan_waiting and self._auto_scan_state == AutoScanState.WAITING:
            self._schedule_next_scan()
        
        self._show_results(results)
    
    def _on_list_error(self, message: str, was_auto_scan_waiting: bool) -> None:
        """Handle list download error."""
        self._hide_progress()
        self.tasks_tab.set_enabled(True)
        self._worker = None
        
        # Resume auto-scan if it was waiting
        if was_auto_scan_waiting and self._auto_scan_state == AutoScanState.WAITING:
            self._schedule_next_scan()
        
        QMessageBox.critical(self, "Error", message)
    
    def _show_progress(self, message: str) -> None:
        """Show progress dialog."""
        self._progress_dialog = QProgressDialog(message, "Cancel", 0, 0, self)
        self._progress_dialog.setWindowTitle("Processing")
        self._progress_dialog.setWindowModality(Qt.WindowModality.WindowModal)
        self._progress_dialog.setMinimumDuration(0)
        self._progress_dialog.canceled.connect(self._on_cancel)
        self._progress_dialog.show()
    
    def _on_cancel(self) -> None:
        """Handle cancel button."""
        if self._worker and self._worker.isRunning():
            self._worker.terminate()
            self._worker.wait()
            self._worker = None
            self.tasks_tab.set_enabled(True)
    
    def _hide_progress(self) -> None:
        """Hide progress dialog."""
        if self._progress_dialog:
            self._progress_dialog.close()
            self._progress_dialog = None
    
    def _show_results(self, results) -> None:
        """Show download results."""
        if results is None:
            QMessageBox.warning(self, "Warning", "No results returned")
            return
        
        processed = getattr(results, 'processed_count', 0)
        msg = f"Downloaded {processed} files."
        
        failed_pages = getattr(results, 'failed_pages', [])
        failed_downloads = getattr(results, 'failed_downloads', [])
        
        if failed_pages or failed_downloads:
            msg += "\n\nSome files were not downloaded."
            msg += "\nCheck get_sub_page_failed.log and download_failed.log"
        
        QMessageBox.information(self, "Complete", msg)
    
    def closeEvent(self, event) -> None:
        """Handle window close."""
        # Stop auto-scan if running
        if self._auto_scan_state != AutoScanState.IDLE:
            self._scan_timer.stop()
            self._countdown_timer.stop()
        
        # Stop worker if running
        if self._worker and self._worker.isRunning():
            self._worker.terminate()
            self._worker.wait()
        
        # Save database
        get_db().save()
        
        event.accept()


def create_main_window(default_user: str = "") -> MainWindow:
    """Create and return the main window."""
    return MainWindow(default_user)

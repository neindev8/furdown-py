"""
Tasks tab widget.
Handles gallery downloads and submission lists.
"""

from pathlib import Path
from typing import Optional

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGroupBox,
    QLabel, QLineEdit, QComboBox, QTextEdit,
    QPushButton, QCheckBox, QFileDialog, QMessageBox
)


class TasksTab(QWidget):
    """Tab for download tasks."""
    
    # Signals
    download_gallery_requested = pyqtSignal(str, bool, bool)  # url, descriptions, update_mode
    download_list_requested = pyqtSignal(list, bool, bool)    # ids, descriptions, update_mode
    auto_scan_start_requested = pyqtSignal(str, bool, bool)   # url, descriptions, update_mode
    auto_scan_stop_requested = pyqtSignal()
    
    def __init__(self, default_user: str = "", parent=None):
        super().__init__(parent)
        self.default_user = default_user
        self._setup_ui()
    
    def _setup_ui(self) -> None:
        """Set up the UI components."""
        layout = QVBoxLayout(self)
        
        # === Gallery Download Section ===
        gallery_group = QGroupBox("Download gallery, scraps, favorites or a folder")
        gallery_layout = QVBoxLayout(gallery_group)
        
        # URL input row
        url_row = QHBoxLayout()
        
        self.url_combo = QComboBox()
        self.url_combo.setEditable(True)
        self.url_combo.setMinimumWidth(400)
        self._populate_url_combo()
        url_row.addWidget(self.url_combo, 1)
        
        self.links_list_btn = QPushButton("Use links list")
        self.links_list_btn.clicked.connect(self._on_use_links_list)
        url_row.addWidget(self.links_list_btn)
        
        gallery_layout.addLayout(url_row)
        
        # Options row
        options_row = QHBoxLayout()
        
        self.gallery_descr_check = QCheckBox("also save .htm descriptions")
        options_row.addWidget(self.gallery_descr_check)
        
        self.gallery_update_check = QCheckBox("updates check mode")
        options_row.addWidget(self.gallery_update_check)
        
        options_row.addStretch()
        
        self.gallery_stop_btn = QPushButton("Stop")
        self.gallery_stop_btn.setMinimumWidth(80)
        self.gallery_stop_btn.setEnabled(False)
        self.gallery_stop_btn.clicked.connect(self._on_gallery_stop)
        options_row.addWidget(self.gallery_stop_btn)
        
        self.gallery_go_btn = QPushButton("Go!")
        self.gallery_go_btn.setMinimumWidth(80)
        self.gallery_go_btn.clicked.connect(self._on_gallery_go)
        options_row.addWidget(self.gallery_go_btn)
        
        gallery_layout.addLayout(options_row)
        layout.addWidget(gallery_group)
        
        # === Submissions List Section ===
        list_group = QGroupBox("Download a list of submissions")
        list_layout = QVBoxLayout(list_group)
        
        # Text area and buttons row
        list_row = QHBoxLayout()
        
        self.subs_text = QTextEdit()
        self.subs_text.setPlaceholderText(
            "Enter submission IDs or URLs, one per line.\n"
            "Formats: 12345678, https://www.furaffinity.net/view/12345678"
        )
        list_row.addWidget(self.subs_text, 1)
        
        # Buttons column
        btns_col = QVBoxLayout()
        
        self.load_prev_btn = QPushButton("Load previous")
        self.load_prev_btn.clicked.connect(self._on_load_previous)
        btns_col.addWidget(self.load_prev_btn)
        
        self.load_file_btn = QPushButton("Load from file")
        self.load_file_btn.clicked.connect(self._on_load_from_file)
        btns_col.addWidget(self.load_file_btn)
        
        btns_col.addStretch()
        list_row.addLayout(btns_col)
        
        list_layout.addLayout(list_row)
        
        # Options row
        list_options_row = QHBoxLayout()
        
        self.list_descr_check = QCheckBox("also save .htm descriptions")
        list_options_row.addWidget(self.list_descr_check)
        
        self.list_update_check = QCheckBox("updates check mode")
        list_options_row.addWidget(self.list_update_check)
        
        list_options_row.addStretch()
        
        self.list_go_btn = QPushButton("Go!")
        self.list_go_btn.setMinimumWidth(80)
        self.list_go_btn.clicked.connect(self._on_list_go)
        list_options_row.addWidget(self.list_go_btn)
        
        list_layout.addLayout(list_options_row)
        layout.addWidget(list_group)
        
        # Stretch at bottom
        layout.addStretch()
    
    def _populate_url_combo(self) -> None:
        """Populate URL combo with defaults."""
        if self.default_user:
            self.url_combo.addItem(f"https://www.furaffinity.net/gallery/{self.default_user}")
            self.url_combo.addItem(f"https://www.furaffinity.net/scraps/{self.default_user}")
            self.url_combo.addItem(f"https://www.furaffinity.net/favorites/{self.default_user}")
        
        self.url_combo.addItem("https://www.furaffinity.net/msg/submissions")
    
    def _on_use_links_list(self) -> None:
        """Handle Use links list button."""
        filepath, _ = QFileDialog.getOpenFileName(
            self,
            "Select URLs file",
            "",
            "Text files (*.txt);;All files (*.*)"
        )
        
        if filepath:
            self.url_combo.setCurrentText(f"${filepath}")
            self.gallery_go_btn.setFocus()
    
    def _on_gallery_go(self) -> None:
        """Handle gallery download button - starts auto-scan mode."""
        url = self.url_combo.currentText().strip()
        
        if not url:
            QMessageBox.warning(self, "Warning", "Please enter a URL")
            return
        
        # Remove trailing slash
        if url.endswith("/"):
            url = url[:-1]
            self.url_combo.setCurrentText(url)
        
        # Emit auto-scan start signal
        self.auto_scan_start_requested.emit(
            url,
            self.gallery_descr_check.isChecked(),
            self.gallery_update_check.isChecked()
        )
    
    def _on_gallery_stop(self) -> None:
        """Handle gallery stop button - stops auto-scan mode."""
        self.auto_scan_stop_requested.emit()
    
    def _on_load_previous(self) -> None:
        """Load previous submissions list."""
        from ...storage.settings import get_settings
        
        settings = get_settings()
        log_path = Path(settings.system_path) / "latest_subs.log"
        
        if log_path.exists():
            try:
                content = log_path.read_text(encoding="utf-8")
                self.subs_text.setPlainText(content)
            except OSError as e:
                QMessageBox.warning(self, "Error", f"Failed to load file: {e}")
        else:
            QMessageBox.information(
                self, "Info",
                "latest_subs.log does not exist yet."
            )
    
    def _on_load_from_file(self) -> None:
        """Load submissions from file."""
        filepath, _ = QFileDialog.getOpenFileName(
            self,
            "Select submissions file",
            "",
            "Text files (*.txt *.log);;All files (*.*)"
        )
        
        if filepath:
            try:
                content = Path(filepath).read_text(encoding="utf-8")
                self.subs_text.setPlainText(content)
            except OSError as e:
                QMessageBox.warning(self, "Error", f"Failed to load file: {e}")
    
    def _on_list_go(self) -> None:
        """Handle submissions list download button."""
        text = self.subs_text.toPlainText().strip()
        
        if not text:
            QMessageBox.warning(self, "Warning", "Please enter submission IDs")
            return
        
        # Parse and validate IDs
        from ...core.app import get_core
        
        core = get_core()
        tasks = core.parse_submission_ids(text)
        
        if not tasks:
            QMessageBox.warning(
                self, "Warning",
                "No valid submission IDs found.\n"
                "Only IDs or URLs, one per line, are allowed."
            )
            return
        
        # Update text with cleaned IDs
        self.subs_text.setPlainText("\n".join(t.submission_id for t in tasks))
        
        self.download_list_requested.emit(
            [t.submission_id for t in tasks],
            self.list_descr_check.isChecked(),
            self.list_update_check.isChecked()
        )
    
    def set_enabled(self, enabled: bool) -> None:
        """Enable/disable all interactive elements."""
        self.url_combo.setEnabled(enabled)
        self.links_list_btn.setEnabled(enabled)
        self.gallery_descr_check.setEnabled(enabled)
        self.gallery_update_check.setEnabled(enabled)
        self.gallery_go_btn.setEnabled(enabled)
        self.gallery_stop_btn.setEnabled(not enabled)  # Stop enabled when Go disabled
        
        self.subs_text.setEnabled(enabled)
        self.load_prev_btn.setEnabled(enabled)
        self.load_file_btn.setEnabled(enabled)
        self.list_descr_check.setEnabled(enabled)
        self.list_update_check.setEnabled(enabled)
        self.list_go_btn.setEnabled(enabled)
    
    def set_auto_scan_state(self, running: bool) -> None:
        """Set UI state for auto-scan mode."""
        # Gallery controls
        self.url_combo.setEnabled(not running)
        self.links_list_btn.setEnabled(not running)
        self.gallery_descr_check.setEnabled(not running)
        self.gallery_update_check.setEnabled(not running)
        self.gallery_go_btn.setEnabled(not running)
        self.gallery_stop_btn.setEnabled(running)
        
        # List controls remain enabled when auto-scan is NOT downloading
        # They will be disabled separately during actual downloads

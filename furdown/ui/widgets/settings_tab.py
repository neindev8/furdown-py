"""
Settings tab widget.
Handles configuration for paths, templates, and behavior.
"""

from pathlib import Path

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLabel, QLineEdit, QPushButton, QCheckBox,
    QFileDialog, QMessageBox, QTextEdit, QSpinBox
)

from ...storage.settings import GlobalSettings, get_settings
from ...core.templates import TEMPLATE_HELP


class SettingsTab(QWidget):
    """Tab for application settings."""
    
    settings_saved = pyqtSignal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
        self._load_settings()
    
    def _setup_ui(self) -> None:
        """Set up the UI components."""
        layout = QVBoxLayout(self)
        
        # === Paths Section ===
        form = QFormLayout()
        
        # Download path
        download_row = QHBoxLayout()
        self.download_path_edit = QLineEdit()
        download_row.addWidget(self.download_path_edit, 1)
        
        download_browse_btn = QPushButton("...")
        download_browse_btn.setMaximumWidth(30)
        download_browse_btn.clicked.connect(self._browse_download_path)
        download_row.addWidget(download_browse_btn)
        
        form.addRow("Location for downloaded files:", download_row)
        
        # System path
        system_row = QHBoxLayout()
        self.system_path_edit = QLineEdit()
        system_row.addWidget(self.system_path_edit, 1)
        
        system_browse_btn = QPushButton("...")
        system_browse_btn.setMaximumWidth(30)
        system_browse_btn.clicked.connect(self._browse_system_path)
        system_row.addWidget(system_browse_btn)
        
        form.addRow("System and temp files path:", system_row)
        
        layout.addLayout(form)
        
        # === Templates Section ===
        layout.addWidget(QLabel("Filenames template:"))
        self.filename_template_edit = QLineEdit()
        layout.addWidget(self.filename_template_edit)
        
        # Help text
        help_label = QLabel(TEMPLATE_HELP)
        help_label.setStyleSheet("""
            QLabel {
                font-family: monospace;
                font-size: 11px;
                color: #666;
                background: #f5f5f5;
                padding: 8px;
                border-radius: 4px;
            }
        """)
        help_label.setWordWrap(True)
        layout.addWidget(help_label)
        
        layout.addWidget(QLabel("Description filename template:"))
        self.descr_template_edit = QLineEdit()
        layout.addWidget(self.descr_template_edit)
        
        # === Scraps Templates ===
        scraps_form = QFormLayout()
        
        self.scraps_active_edit = QLineEdit()
        scraps_form.addRow("%SCRAPS% value when handling scraps:", self.scraps_active_edit)
        
        self.scraps_passive_edit = QLineEdit()
        scraps_form.addRow("%SCRAPS% value when handling non-scraps galleries:", self.scraps_passive_edit)
        
        layout.addLayout(scraps_form)
        
        # === Behavior ===
        self.download_once_check = QCheckBox("Don't download files downloaded before")
        layout.addWidget(self.download_once_check)
        
        # Auto-scan interval
        scan_row = QHBoxLayout()
        scan_row.addWidget(QLabel("Auto-scan interval (minutes):"))
        self.scan_interval_spin = QSpinBox()
        self.scan_interval_spin.setRange(1, 60)
        self.scan_interval_spin.setValue(5)
        self.scan_interval_spin.setMaximumWidth(80)
        scan_row.addWidget(self.scan_interval_spin)
        scan_row.addStretch()
        layout.addLayout(scan_row)
        
        # === Save Button ===
        layout.addStretch()
        
        self.save_btn = QPushButton("Save and apply")
        self.save_btn.clicked.connect(self._on_save)
        layout.addWidget(self.save_btn)
    
    def _browse_download_path(self) -> None:
        """Browse for download directory."""
        current = self.download_path_edit.text()
        path = QFileDialog.getExistingDirectory(
            self,
            "Select download directory",
            current
        )
        if path:
            self.download_path_edit.setText(path)
    
    def _browse_system_path(self) -> None:
        """Browse for system directory."""
        current = self.system_path_edit.text()
        path = QFileDialog.getExistingDirectory(
            self,
            "Select system directory",
            current
        )
        if path:
            self.system_path_edit.setText(path)
    
    def _load_settings(self) -> None:
        """Load current settings into UI."""
        settings = get_settings()
        
        self.download_path_edit.setText(settings.download_path)
        self.system_path_edit.setText(settings.system_path)
        self.filename_template_edit.setText(settings.filename_template)
        self.descr_template_edit.setText(settings.descr_filename_template)
        self.scraps_active_edit.setText(settings.scraps_template_active)
        self.scraps_passive_edit.setText(settings.scraps_template_passive)
        self.download_once_check.setChecked(settings.download_only_once)
        self.scan_interval_spin.setValue(settings.scan_interval_minutes)
    
    def _on_save(self) -> None:
        """Save settings."""
        download_path = self.download_path_edit.text().strip()
        system_path = self.system_path_edit.text().strip()
        
        # Validate paths
        try:
            Path(download_path).mkdir(parents=True, exist_ok=True)
            Path(system_path).mkdir(parents=True, exist_ok=True)
        except OSError as e:
            QMessageBox.warning(
                self, "Error",
                f"Invalid paths:\n{e}"
            )
            return
        
        # Update settings
        settings = get_settings()
        settings.download_path = download_path
        settings.system_path = system_path
        settings.filename_template = self.filename_template_edit.text()
        settings.descr_filename_template = self.descr_template_edit.text()
        settings.scraps_template_active = self.scraps_active_edit.text()
        settings.scraps_template_passive = self.scraps_passive_edit.text()
        settings.download_only_once = self.download_once_check.isChecked()
        settings.scan_interval_minutes = self.scan_interval_spin.value()
        
        # Save to file
        GlobalSettings().save()
        
        # Emit signal
        self.settings_saved.emit()
        
        QMessageBox.information(self, "Saved", "Settings saved successfully.")

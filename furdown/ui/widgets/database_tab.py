"""
Database tab widget.
Handles database manipulation for downloaded submissions tracking.
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGroupBox,
    QLabel, QTextEdit, QPushButton, QMessageBox
)

from ...storage.database import get_db


class DatabaseTab(QWidget):
    """Tab for database manipulation."""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
    
    def _setup_ui(self) -> None:
        """Set up the UI components."""
        layout = QVBoxLayout(self)
        
        # === Main Group ===
        group = QGroupBox("Downloaded submissions database manipulation")
        group_layout = QVBoxLayout(group)
        
        # Content row
        content_row = QHBoxLayout()
        
        # Text area
        self.ids_text = QTextEdit()
        self.ids_text.setPlaceholderText(
            "Enter submission IDs, one per line.\n"
            "You can also paste URLs."
        )
        content_row.addWidget(self.ids_text, 1)
        
        # Buttons column
        btns_col = QVBoxLayout()
        
        self.add_btn = QPushButton("Add to DB as downloaded")
        self.add_btn.clicked.connect(self._on_add)
        btns_col.addWidget(self.add_btn)
        
        self.remove_btn = QPushButton("Remove from DB")
        self.remove_btn.clicked.connect(self._on_remove)
        btns_col.addWidget(self.remove_btn)
        
        btns_col.addStretch()
        content_row.addLayout(btns_col)
        
        group_layout.addLayout(content_row)
        layout.addWidget(group)
        
        # Clear button at bottom
        self.clear_btn = QPushButton("Clear database")
        self.clear_btn.clicked.connect(self._on_clear)
        layout.addWidget(self.clear_btn)
        
        # Status
        self._status_label = QLabel()
        layout.addWidget(self._status_label)
        layout.addStretch()
        self._update_status()
    
    def _parse_ids(self, text: str) -> list[int]:
        """Parse submission IDs from text."""
        import re
        
        ids = []
        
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
            
            # Extract just the ID number
            match = re.match(r'^(\d+)', line)
            if match:
                try:
                    ids.append(int(match.group(1)))
                except ValueError:
                    pass
        
        return ids
    
    def _on_add(self) -> None:
        """Add IDs to database."""
        text = self.ids_text.toPlainText()
        ids = self._parse_ids(text)
        
        if not ids:
            QMessageBox.warning(self, "Warning", "No valid IDs found")
            return
        
        db = get_db()
        added = 0
        failed = []
        
        for sub_id in ids:
            if db.add(sub_id):
                added += 1
            else:
                failed.append(str(sub_id))
        
        db.save()
        
        # Update text with failed ones
        self.ids_text.setPlainText("\n".join(failed))
        
        QMessageBox.information(
            self, "Done",
            f"{added} submissions have been added to the database."
        )
        
        self._update_status()
    
    def _on_remove(self) -> None:
        """Remove IDs from database."""
        text = self.ids_text.toPlainText()
        ids = self._parse_ids(text)
        
        if not ids:
            QMessageBox.warning(self, "Warning", "No valid IDs found")
            return
        
        db = get_db()
        removed = 0
        failed = []
        
        for sub_id in ids:
            if db.remove(sub_id):
                removed += 1
            else:
                failed.append(str(sub_id))
        
        db.save()
        
        # Update text with failed ones
        self.ids_text.setPlainText("\n".join(failed))
        
        QMessageBox.information(
            self, "Done",
            f"{removed} submissions have been removed from the database."
        )
        
        self._update_status()
    
    def _on_clear(self) -> None:
        """Clear the entire database."""
        reply = QMessageBox.question(
            self, "Confirm",
            "Are you sure you want to clear the database?\n"
            "This cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            db = get_db()
            db.clear()
            
            QMessageBox.information(self, "Done", "Database cleared.")
            self._update_status()
    
    def _update_status(self) -> None:
        """Update status display."""
        db = get_db()
        count = db.count()
        self._status_label.setText(f"Database: {count} submissions tracked")

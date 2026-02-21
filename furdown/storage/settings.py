"""
Global settings management.
Handles persistent configuration stored as JSON.
"""

import json
import os
from dataclasses import dataclass, field, asdict, fields
from pathlib import Path
from typing import Optional

import platformdirs


APP_NAME = "furdown-py"
APP_AUTHOR = "furdown"


@dataclass
class Settings:
    """Application settings with defaults."""
    
    # Paths
    download_path: str = ""
    system_path: str = ""
    
    # Filename templates
    filename_template: str = "%ARTIST%%SCRAPS%/%SUBMID%.%FILEPART%"
    descr_filename_template: str = "%ARTIST%%SCRAPS%/%SUBMID%.%FILEPART%.dsc.htm"
    
    # Behavior
    download_only_once: bool = True
    
    # Auto-scan settings
    scan_interval_minutes: int = 5  # Minutes between auto-scans
    
    # Scraps template substitution
    scraps_template_active: str = ".scraps"    # Used when in scraps
    scraps_template_passive: str = ""          # Used when NOT in scraps
    
    def __post_init__(self):
        """Set default paths if not provided."""
        if not self.download_path:
            self.download_path = str(
                Path(platformdirs.user_data_dir(APP_NAME, APP_AUTHOR)) / "downloads"
            )
        if not self.system_path:
            self.system_path = str(
                Path(platformdirs.user_data_dir(APP_NAME, APP_AUTHOR)) / "system"
            )


class GlobalSettings:
    """Singleton settings manager."""
    
    _instance: Optional['GlobalSettings'] = None
    _settings: Settings
    _config_path: Path
    _portable_mode: bool = False
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        self._settings = Settings()
        self._config_path = self._determine_config_path()
        self._load()
    
    def _determine_config_path(self) -> Path:
        """Determine config file path, checking for portable mode."""
        portable_file = Path("./furdown-portable.json")
        if portable_file.exists():
            self._portable_mode = True
            return portable_file
        
        # Check if we should create portable mode
        portable_marker = Path("./furdown-portable.conf")
        if portable_marker.exists():
            self._portable_mode = True
            return portable_file
        
        # Standard location
        config_dir = Path(platformdirs.user_data_dir(APP_NAME, APP_AUTHOR))
        return config_dir / "furdown.json"
    
    def _load(self) -> None:
        """Load settings from file."""
        if self._config_path.exists():
            try:
                with open(self._config_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    known_fields = {f.name for f in fields(Settings)}
                    filtered = {k: v for k, v in data.items() if k in known_fields}
                    self._settings = Settings(**filtered)
                    print(f"Settings loaded from {self._config_path}")
            except (json.JSONDecodeError, TypeError) as e:
                print(f"Settings file corrupted, using defaults: {e}")
                self._settings = Settings()
        else:
            print("No settings file found, using defaults.")
            self._settings = Settings()
        
        # Ensure directories exist
        self._ensure_directories()
    
    def _ensure_directories(self) -> None:
        """Create necessary directories."""
        try:
            Path(self._settings.download_path).mkdir(parents=True, exist_ok=True)
            Path(self._settings.system_path).mkdir(parents=True, exist_ok=True)
        except OSError as e:
            print(f"[Error] Failed to create directories: {e}")
    
    def save(self) -> None:
        """Save settings to file."""
        try:
            self._config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self._config_path, 'w', encoding='utf-8') as f:
                json.dump(asdict(self._settings), f, indent=2)
            print(f"Settings saved to {self._config_path}")
        except OSError as e:
            print(f"[Error] Failed to save settings: {e}")
    
    @property
    def settings(self) -> Settings:
        """Get current settings."""
        return self._settings
    
    @property
    def is_portable(self) -> bool:
        """Check if running in portable mode."""
        return self._portable_mode
    
    @property
    def config_path(self) -> Path:
        """Get config file path."""
        return self._config_path


# Convenience function
def get_settings() -> Settings:
    """Get the global settings instance."""
    return GlobalSettings().settings

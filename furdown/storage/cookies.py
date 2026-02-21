"""
Cookie storage for FA authentication.
Handles cookies with file persistence and environment variable override.
"""

import json
import os
from pathlib import Path
from typing import Optional

import platformdirs


APP_NAME = "furdown-py"
APP_AUTHOR = "furdown"


class CookiesStorage:
    """Persistent storage for FA cookies and user agent."""
    
    _instance: Optional['CookiesStorage'] = None
    _cookies: Optional[str] = None
    _user_agent: str = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    _username: str = ""
    _cookies_path: Optional[Path] = None
    _initialized: bool = False
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        self._cookies_path = self._get_cookies_path()
        self._load()
    
    def _get_cookies_path(self) -> Path:
        """Get the path to cookies file."""
        # Check for portable mode
        portable_marker = Path("./furdown-portable.conf")
        if portable_marker.exists() or Path("./furdown-portable.json").exists():
            return Path("./furdown-cookies.json")
        
        # Standard location
        config_dir = Path(platformdirs.user_data_dir(APP_NAME, APP_AUTHOR))
        return config_dir / "cookies.json"
    
    def _load(self) -> None:
        """Load cookies from file."""
        if self._cookies_path and self._cookies_path.exists():
            try:
                with open(self._cookies_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self._cookies = data.get("cookies")
                    self._user_agent = data.get("user_agent", self._user_agent)
                    self._username = data.get("username", "")
                    print(f"Cookies loaded from {self._cookies_path}")
            except (json.JSONDecodeError, OSError) as e:
                print(f"Failed to load cookies: {e}")
                self._cookies = None
    
    def save(self) -> None:
        """Save cookies to file."""
        if not self._cookies_path:
            return
        
        try:
            self._cookies_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self._cookies_path, 'w', encoding='utf-8') as f:
                json.dump({
                    "cookies": self._cookies,
                    "user_agent": self._user_agent,
                    "username": self._username
                }, f, indent=2)
            print(f"Cookies saved to {self._cookies_path}")
        except OSError as e:
            print(f"Failed to save cookies: {e}")
    
    def get_cookies(self) -> Optional[str]:
        """
        Get cookie string.
        Environment variable FURDOWN_COOKIES takes precedence.
        """
        env_cookies = os.environ.get("FURDOWN_COOKIES")
        if env_cookies:
            return env_cookies
        return self._cookies
    
    def set_cookies(self, cookies: str, username: str = "") -> None:
        """Set cookie string and optionally save."""
        self._cookies = cookies
        if username:
            self._username = username
        self.save()
    
    def get_user_agent(self) -> str:
        """
        Get user agent string.
        Environment variable FURDOWN_USERAGENT takes precedence.
        """
        env_ua = os.environ.get("FURDOWN_USERAGENT")
        if env_ua:
            return env_ua
        return self._user_agent
    
    def set_user_agent(self, user_agent: str) -> None:
        """Set user agent string."""
        self._user_agent = user_agent
        # Don't auto-save here, will be saved with cookies
    
    def get_username(self) -> str:
        """Get stored username."""
        return self._username
    
    def clear(self) -> None:
        """Clear stored cookies and delete file."""
        self._cookies = None
        self._username = ""
        if self._cookies_path and self._cookies_path.exists():
            try:
                self._cookies_path.unlink()
                print(f"Cookies file deleted: {self._cookies_path}")
            except OSError as e:
                print(f"Failed to delete cookies file: {e}")
    
    def has_cookies(self) -> bool:
        """Check if cookies are available (stored or env)."""
        return self.get_cookies() is not None
    
    def is_using_env_cookies(self) -> bool:
        """Check if using environment variable cookies."""
        return os.environ.get("FURDOWN_COOKIES") is not None


# Convenience functions
def get_cookies_storage() -> CookiesStorage:
    """Get the cookies storage singleton."""
    return CookiesStorage()


def get_cookies() -> Optional[str]:
    """Get current cookies."""
    return CookiesStorage().get_cookies()


def get_user_agent() -> str:
    """Get current user agent."""
    return CookiesStorage().get_user_agent()

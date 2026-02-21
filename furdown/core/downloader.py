"""
HTTP downloader for FurAffinity.
Handles all network requests with retry logic and timeout handling.
"""

import asyncio
import threading
from pathlib import Path
from typing import Optional, Callable
import hashlib

import httpx

from ..storage.cookies import get_cookies, get_user_agent


# Default timeout for requests (seconds)
DEFAULT_TIMEOUT = 30.0
DOWNLOAD_TIMEOUT = 60.0

# Retry configuration
MAX_RETRIES = 3
RETRY_DELAY = 2.0


class FAClient:
    """HTTP client configured for FurAffinity."""
    
    def __init__(self):
        # Use thread-local storage for the client
        self._local = threading.local()
    
    def _get_thread_client(self) -> Optional[httpx.AsyncClient]:
        """Get the client for the current thread."""
        return getattr(self._local, 'client', None)
    
    def _set_thread_client(self, client: Optional[httpx.AsyncClient]) -> None:
        """Set the client for the current thread."""
        self._local.client = client
    
    async def _ensure_client(self) -> httpx.AsyncClient:
        """Get or create the HTTP client for this thread/event loop."""
        client = self._get_thread_client()
        
        if client is None or client.is_closed:
            cookies = get_cookies()
            headers = {
                "User-Agent": get_user_agent(),
                "Accept": "*/*",
                "Accept-Encoding": "gzip, deflate",
            }
            if cookies:
                headers["Cookie"] = cookies
            
            client = httpx.AsyncClient(
                headers=headers,
                timeout=httpx.Timeout(DEFAULT_TIMEOUT),
                follow_redirects=True,
            )
            self._set_thread_client(client)
        
        return client
    
    async def close(self) -> None:
        """Close the HTTP client for this thread."""
        client = self._get_thread_client()
        if client and not client.is_closed:
            await client.aclose()
            self._set_thread_client(None)
    
    async def get_page(self, url: str, retries: int = MAX_RETRIES) -> Optional[str]:
        """
        Fetch a page and return its content.
        
        Args:
            url: URL to fetch
            retries: Number of retry attempts
        
        Returns:
            Page content as string, or None on failure
        """
        client = await self._ensure_client()
        
        for attempt in range(retries):
            try:
                print(f"Getting page: {url}")
                response = await client.get(url)
                response.raise_for_status()
                return response.text
            except httpx.HTTPError as e:
                print(f"GET request error ({url}): {e}")
                if attempt < retries - 1:
                    await asyncio.sleep(RETRY_DELAY)
                else:
                    print(f"Giving up on {url}")
                    return None
        
        return None
    
    async def download_file(
        self,
        url: str,
        dest_path: Path,
        retries: int = MAX_RETRIES,
        progress_callback: Optional[Callable[[int, int], None]] = None
    ) -> bool:
        """
        Download a file to disk.
        
        Args:
            url: URL to download
            dest_path: Destination file path
            retries: Number of retry attempts
            progress_callback: Optional callback(downloaded_bytes, total_bytes)
        
        Returns:
            True if successful, False otherwise
        """
        client = await self._ensure_client()
        
        # URL encode special characters (like ? in filenames)
        safe_url = url.replace("?", "%3F")
        
        for attempt in range(retries):
            try:
                print(f"Downloading: {url}")
                
                async with client.stream("GET", safe_url, timeout=DOWNLOAD_TIMEOUT) as response:
                    response.raise_for_status()
                    
                    total = int(response.headers.get("content-length", 0))
                    downloaded = 0
                    
                    # Ensure parent directory exists
                    dest_path.parent.mkdir(parents=True, exist_ok=True)
                    
                    with open(dest_path, "wb") as f:
                        async for chunk in response.aiter_bytes(chunk_size=8192):
                            f.write(chunk)
                            downloaded += len(chunk)
                            
                            if progress_callback and total > 0:
                                progress_callback(downloaded, total)
                
                return True
                
            except httpx.HTTPError as e:
                print(f"Download error ({url}): {e}")
                
                # Remove incomplete file
                if dest_path.exists():
                    dest_path.unlink()
                
                if attempt < retries - 1:
                    await asyncio.sleep(RETRY_DELAY)
                else:
                    print(f"Giving up on downloading {url}")
                    return False
            
            except asyncio.TimeoutError:
                print(f"Download timeout ({url})")
                
                if dest_path.exists():
                    dest_path.unlink()
                
                if attempt < retries - 1:
                    await asyncio.sleep(RETRY_DELAY)
                else:
                    return False
        
        return False
    
    async def check_auth(self) -> tuple[bool, Optional[str], Optional[str]]:
        """
        Check if current cookies are valid for FA.
        
        Returns:
            Tuple of (is_authenticated, default_username, error_message)
        """
        from .parser import check_auth, extract_default_user
        
        html = await self.get_page("https://www.furaffinity.net/")
        if html is None:
            return False, None, "Failed to reach FurAffinity"
        
        is_auth, error = check_auth(html)
        if not is_auth:
            return False, None, error
        
        username = extract_default_user(html)
        return True, username, None


def file_hash(path: Path) -> str:
    """Calculate MD5 hash of a file."""
    md5 = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            md5.update(chunk)
    return md5.hexdigest()


# Global client instance
_client: Optional[FAClient] = None


def get_client() -> FAClient:
    """Get the global FA client instance."""
    global _client
    if _client is None:
        _client = FAClient()
    return _client


async def close_client() -> None:
    """Close the global client."""
    global _client
    if _client:
        await _client.close()
        _client = None

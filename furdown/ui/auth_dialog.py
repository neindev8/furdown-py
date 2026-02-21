"""
Authentication dialog with WebView for FA login.
"""

from PyQt6.QtCore import Qt, QUrl, pyqtSignal
from PyQt6.QtWidgets import QDialog, QVBoxLayout
from PyQt6.QtNetwork import QNetworkCookie

from ..storage.cookies import get_cookies_storage


class AuthDialog(QDialog):
    """Dialog for FA authentication via WebView."""
    
    auth_completed = pyqtSignal(bool, str)  # success, username
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._logged_in = False
        self._cookies: dict[str, str] = {}
        self._user_agent = ""
        
        self.setWindowTitle("furdown :: login")
        self.setMinimumSize(900, 700)
        
        self._setup_ui()
    
    def _setup_ui(self) -> None:
        """Set up the UI components."""
        from PyQt6.QtWebEngineWidgets import QWebEngineView
        from PyQt6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        # WebView
        self.webview = QWebEngineView()
        layout.addWidget(self.webview)
        
        # Use default profile (persists cookies)
        self.profile = QWebEngineProfile.defaultProfile()
        page = QWebEnginePage(self.profile, self.webview)
        self.webview.setPage(page)
        
        # Connect to cookie store to capture ALL cookies including HttpOnly
        self.cookie_store = self.profile.cookieStore()
        self.cookie_store.cookieAdded.connect(self._on_cookie_added)
        
        # Connect load finished signal
        self.webview.loadFinished.connect(self._on_load_finished)
    
    def _on_cookie_added(self, cookie: QNetworkCookie) -> None:
        """Capture cookies as they're set."""
        domain = cookie.domain()
        if "furaffinity" in domain:
            name = cookie.name().data().decode('utf-8')
            value = cookie.value().data().decode('utf-8')
            self._cookies[name] = value
            # print(f"Cookie captured: {name}={value[:20]}...")
    
    def _on_load_finished(self, ok: bool) -> None:
        """Handle page load completion."""
        if not ok:
            print("Page load failed")
            return
        
        current_url = self.webview.url().toString()
        print(f"Page loaded: {current_url}")
        
        # Only check auth on FA pages
        if "furaffinity.net" not in current_url:
            return
        
        # Get user agent from JavaScript
        self.webview.page().runJavaScript(
            "navigator.userAgent",
            self._store_user_agent
        )
        
        # Check if logged in via page content
        self.webview.page().runJavaScript(
            """
            (function() {
                var html = document.documentElement.outerHTML;
                return {
                    hasLogout: html.indexOf('logout-link') > -1 || 
                               html.indexOf('/logout') > -1
                };
            })();
            """,
            self._process_page_info
        )
    
    def _store_user_agent(self, ua) -> None:
        """Store user agent."""
        if ua:
            self._user_agent = ua
    
    def _process_page_info(self, info) -> None:
        """Process page info from JavaScript."""
        if not info:
            print("No page info received")
            return
        
        has_logout = info.get("hasLogout", False)
        
        # Check if we have the essential FA cookies
        has_a_cookie = "a" in self._cookies
        has_b_cookie = "b" in self._cookies
        
        print(f"HasLogout: {has_logout}, Cookie 'a': {has_a_cookie}, Cookie 'b': {has_b_cookie}")
        
        if has_logout and has_a_cookie and has_b_cookie:
            # User is logged in!
            print("Login detected!")
            self._logged_in = True
            
            # Build cookie string for httpx
            cookie_str = "; ".join(f"{k}={v}" for k, v in self._cookies.items())
            print(f"Total cookies: {len(self._cookies)}, Cookie string: {len(cookie_str)} chars")
            
            # Store credentials
            storage = get_cookies_storage()
            storage.set_cookies(cookie_str, "")  # Username set later
            if self._user_agent:
                storage.set_user_agent(self._user_agent)
            
            # Extract username from page
            self.webview.page().runJavaScript(
                """
                (function() {
                    var link = document.querySelector('a[href*="/user/"]');
                    if (link) {
                        var match = link.href.match(/\\/user\\/([^\\/]+)/);
                        return match ? match[1] : '';
                    }
                    return '';
                })();
                """,
                self._on_username_extracted
            )
    
    def _on_username_extracted(self, username) -> None:
        """Handle username extraction."""
        username = username or "user"
        print(f"Logged in as: {username}")
        
        # Update stored username
        storage = get_cookies_storage()
        storage._username = username
        storage.save()
        
        # Emit success signal
        self.auth_completed.emit(True, username)
        self.accept()
    
    def showEvent(self, event) -> None:
        """Handle dialog show."""
        super().showEvent(event)
        
        # Load FA login page directly
        print("Loading FA login page...")
        self.webview.setUrl(QUrl("https://www.furaffinity.net/login/"))
    
    def closeEvent(self, event) -> None:
        """Handle dialog close."""
        # If closed without auth, emit failure
        if not self._logged_in:
            self.auth_completed.emit(False, "")
        super().closeEvent(event)

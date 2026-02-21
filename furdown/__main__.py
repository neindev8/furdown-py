"""
furdown-py main entry point.
Handles both GUI and CLI modes.
"""

import sys
import asyncio
from typing import Optional


def run_gui() -> int:
    """Run the GUI application."""
    try:
        # MUST set this before QApplication is created
        from PyQt6.QtCore import Qt
        from PyQt6.QtWidgets import QApplication
        QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    except ImportError:
        print("Error: PyQt6 is required for GUI mode.")
        print("Install with: pip install PyQt6 PyQt6-WebEngine")
        return 1
    
    # Create Qt application
    app = QApplication(sys.argv)
    app.setApplicationName("furdown-py")

    # Set application icon
    from PyQt6.QtGui import QIcon
    from pathlib import Path
    base_path = Path(getattr(sys, '_MEIPASS', Path(__file__).parent.parent))
    for icon_name in ("icon.png", "icon.ico"):
        icon_path = base_path / icon_name
        if icon_path.exists():
            app.setWindowIcon(QIcon(str(icon_path)))
            break

    # Now safe to import WebEngine
    from .ui.auth_dialog import AuthDialog
    from .ui.main_window import create_main_window
    
    # Initialize settings and database
    from .storage.settings import GlobalSettings
    from .storage.database import get_db
    from .storage.cookies import get_cookies_storage
    from .core.app import get_core
    from .core.downloader import close_client
    
    GlobalSettings()
    get_db()
    
    storage = get_cookies_storage()
    core = get_core()
    
    # Main window reference (to keep it alive)
    main_window = None
    auth_dialog = None
    
    def show_main_window(username: str = ""):
        nonlocal main_window
        main_window = create_main_window(username)
        main_window.show()
    
    def show_auth_dialog():
        nonlocal auth_dialog
        auth_dialog = AuthDialog()
        auth_dialog.auth_completed.connect(on_auth_complete)
        auth_dialog.show()
    
    def on_auth_complete(success: bool, username: str):
        if success:
            show_main_window(username)
        else:
            # User closed auth without logging in
            app.quit()
    
    # Check for saved or environment cookies first
    if storage.has_cookies():
        print("Found saved cookies, validating...")
        # Try silent auth with saved cookies
        import asyncio
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            auth_success = loop.run_until_complete(core.init())
            if auth_success:
                # Use stored username or the one from core
                username = storage.get_username() or core.default_user_id
                print(f"Cookies valid, logged in as: {username}")
                show_main_window(username)
            else:
                print("Saved cookies invalid or expired, showing login...")
                storage.clear()  # Clear invalid cookies
                show_auth_dialog()
        except Exception as e:
            print(f"Error validating cookies: {e}")
            storage.clear()
            show_auth_dialog()
        finally:
            loop.close()
    else:
        # No saved cookies - show auth dialog
        print("No saved cookies found, showing login...")
        show_auth_dialog()
    
    # Run Qt event loop
    result = app.exec()
    
    # Cleanup
    import asyncio
    loop = asyncio.new_event_loop()
    loop.run_until_complete(close_client())
    loop.close()
    
    return result


def run_cli(argv: Optional[list[str]] = None) -> int:
    """Run the CLI application."""
    from .cli.commands import main
    return main(argv)


def main() -> int:
    """Main entry point."""
    # Check if CLI mode
    if len(sys.argv) > 1:
        # Legacy -b flag or any other argument means CLI mode
        first_arg = sys.argv[1]
        
        # If first arg is -b, strip it (legacy compatibility)
        if first_arg == "-b":
            return run_cli(sys.argv[2:])
        
        # Any other flag also means CLI
        if first_arg.startswith("-"):
            return run_cli(sys.argv[1:])
    
    # Default to GUI mode
    return run_gui()


if __name__ == "__main__":
    sys.exit(main())

"""User interface components."""

# Lazy imports - these modules require Qt to be configured first
# Import directly when needed:
#   from furdown.ui.main_window import MainWindow, create_main_window
#   from furdown.ui.auth_dialog import AuthDialog

__all__ = [
    "MainWindow",
    "create_main_window",
    "AuthDialog",
]


def __getattr__(name):
    """Lazy import for UI components."""
    if name in ("MainWindow", "create_main_window"):
        from .main_window import MainWindow, create_main_window
        return MainWindow if name == "MainWindow" else create_main_window
    elif name == "AuthDialog":
        from .auth_dialog import AuthDialog
        return AuthDialog
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

"""UI widget components."""

__all__ = [
    "TasksTab",
    "SettingsTab",
    "DatabaseTab",
]


def __getattr__(name):
    """Lazy import for widget components."""
    if name == "TasksTab":
        from .tasks_tab import TasksTab
        return TasksTab
    elif name == "SettingsTab":
        from .settings_tab import SettingsTab
        return SettingsTab
    elif name == "DatabaseTab":
        from .database_tab import DatabaseTab
        return DatabaseTab
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

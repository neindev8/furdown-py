"""
furdown-py self-extracting launcher.
Single exe that extracts the full app on first run, then launches it instantly.
The app zip is appended to this exe by build_pack.py.
"""

import os
import sys
import shutil
import subprocess
import zipfile
import threading
from pathlib import Path

APP_NAME = "furdown-py"
APP_VERSION = "0.2.4"


def get_install_dir():
    """Get persistent install directory."""
    # Portable mode: extract next to the exe
    exe_dir = Path(sys.executable).parent
    if (exe_dir / "furdown-portable.conf").exists():
        return exe_dir / "furdown-app"

    # Standard: use LOCALAPPDATA on Windows
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA", os.path.expanduser("~"))
    else:
        base = os.path.join(os.path.expanduser("~"), ".local", "share")
    return Path(base) / APP_NAME / "app"


def is_installed(install_dir):
    """Check if app is extracted and version matches."""
    version_file = install_dir / ".version"
    exe_path = install_dir / f"{APP_NAME}.exe"
    if not exe_path.exists() or not version_file.exists():
        return False
    try:
        return version_file.read_text().strip() == APP_VERSION
    except Exception:
        return False


def has_bundled_data():
    """Check if this exe has a zip appended to it."""
    try:
        zf = zipfile.ZipFile(sys.executable, "r")
        zf.close()
        return True
    except (zipfile.BadZipFile, OSError):
        return False


def extract_app(install_dir, progress_callback=None):
    """Extract the app from the zip appended to this exe."""
    try:
        zf = zipfile.ZipFile(sys.executable, "r")
    except zipfile.BadZipFile:
        return False

    # Clean previous install
    if install_dir.exists():
        shutil.rmtree(install_dir, ignore_errors=True)
    install_dir.mkdir(parents=True, exist_ok=True)

    members = zf.namelist()
    total = len(members)
    for i, member in enumerate(members):
        zf.extract(member, install_dir)
        if progress_callback:
            progress_callback(i + 1, total)
    zf.close()

    # Write version marker
    (install_dir / ".version").write_text(APP_VERSION)
    return True


def extract_with_gui(install_dir):
    """Show a tkinter progress window during extraction."""
    import tkinter as tk
    from tkinter import ttk

    root = tk.Tk()
    root.title(APP_NAME)
    root.geometry("420x120")
    root.resizable(False, False)

    # Center on screen
    root.update_idletasks()
    x = (root.winfo_screenwidth() - 420) // 2
    y = (root.winfo_screenheight() - 120) // 2
    root.geometry(f"+{x}+{y}")

    # Try to use the exe's embedded icon
    try:
        root.iconbitmap(sys.executable)
    except Exception:
        pass

    tk.Label(
        root, text="Setting up furdown-py for first use...", pady=10
    ).pack()

    progress = ttk.Progressbar(root, length=370, mode="determinate")
    progress.pack(padx=25, pady=5)

    status_label = tk.Label(root, text="Preparing...")
    status_label.pack()

    state = {"current": 0, "total": 0, "done": False, "success": False}

    def on_progress(current, total):
        state["current"] = current
        state["total"] = total

    def worker():
        state["success"] = extract_app(install_dir, on_progress)
        state["done"] = True

    def poll():
        if state["total"] > 0:
            pct = (state["current"] / state["total"]) * 100
            progress["value"] = pct
            status_label["text"] = (
                f"Extracting... {state['current']}/{state['total']}"
            )
        if state["done"]:
            root.after(300, root.destroy)
        else:
            root.after(50, poll)

    t = threading.Thread(target=worker, daemon=True)
    t.start()
    root.after(100, poll)
    root.mainloop()
    t.join(timeout=10)

    return state["success"]


def extract_with_console(install_dir):
    """Fallback: console-based progress for headless/CLI environments."""
    total_ref = [0]

    def on_progress(current, total):
        total_ref[0] = total
        pct = int((current / total) * 100)
        bar = "#" * (pct // 2) + "-" * (50 - pct // 2)
        print(f"\r  [{bar}] {pct}% ({current}/{total})", end="", flush=True)

    print("First run - extracting application files...")
    success = extract_app(install_dir, on_progress)
    print()  # newline after progress bar
    return success


def launch_app(install_dir, args):
    """Launch the extracted app, forwarding all arguments."""
    exe_path = install_dir / f"{APP_NAME}.exe"
    if not exe_path.exists():
        print(f"Error: {exe_path} not found")
        return 1

    # Forward to real app - replace this process
    try:
        result = subprocess.run([str(exe_path)] + args)
        return result.returncode
    except KeyboardInterrupt:
        return 130


def main():
    install_dir = get_install_dir()
    args = sys.argv[1:]

    # Already installed and up to date? Just launch.
    if is_installed(install_dir):
        return launch_app(install_dir, args)

    # Need to extract first
    if not has_bundled_data():
        print("Error: No bundled application data found.")
        print("This executable must be built with build.bat")
        return 1

    # Extract with GUI progress bar (fall back to console)
    try:
        success = extract_with_gui(install_dir)
    except Exception:
        success = extract_with_console(install_dir)

    if not success:
        print("Error: Failed to extract application files.")
        return 1

    print(f"Installed to: {install_dir}")
    return launch_app(install_dir, args)


if __name__ == "__main__":
    sys.exit(main())

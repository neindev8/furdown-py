"""
Pack the built app into the self-extracting launcher.
1. Zips the contents of dist/furdown-py/ (the full app)
2. Appends that zip to the launcher exe
3. Result: a single exe that extracts itself on first run

Python's zipfile reads the central directory from the END of a file,
so appending a zip to an exe works - zipfile ignores the exe prefix.
"""

import os
import sys
import zipfile
from pathlib import Path


def create_app_zip(source_dir, output_zip):
    """Zip the contents of the app directory."""
    source = Path(source_dir)
    file_count = 0

    print(f"  Source: {source}")
    with zipfile.ZipFile(output_zip, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for root, dirs, files in os.walk(source):
            for filename in files:
                file_path = Path(root) / filename
                arcname = str(file_path.relative_to(source))
                zf.write(file_path, arcname)
                file_count += 1

    size_mb = os.path.getsize(output_zip) / (1024 * 1024)
    print(f"  Files: {file_count}")
    print(f"  Size:  {size_mb:.1f} MB")


def append_zip_to_exe(launcher_exe, zip_path, output_exe):
    """Append zip data to the launcher exe, creating the final distributable."""
    with open(output_exe, "wb") as out:
        with open(launcher_exe, "rb") as exe:
            out.write(exe.read())
        with open(zip_path, "rb") as zdata:
            out.write(zdata.read())

    size_mb = os.path.getsize(output_exe) / (1024 * 1024)
    print(f"  Output: {output_exe}")
    print(f"  Size:   {size_mb:.1f} MB")


def verify_result(output_exe):
    """Verify the final exe has valid zip data appended."""
    try:
        zf = zipfile.ZipFile(output_exe, "r")
        count = len(zf.namelist())
        zf.close()
        print(f"  Verified: {count} files readable from exe")
        return True
    except zipfile.BadZipFile:
        print("  ERROR: Zip data not readable from final exe!")
        return False


if __name__ == "__main__":
    app_dir = Path("dist/furdown-py")
    zip_path = Path("dist/furdown-py-data.zip")
    launcher_exe = Path("dist/launcher/launcher.exe")
    output_exe = Path("dist/furdown-py.exe")

    if not app_dir.exists():
        print(f"Error: {app_dir} not found. Build the app first.")
        sys.exit(1)
    if not launcher_exe.exists():
        print(f"Error: {launcher_exe} not found. Build the launcher first.")
        sys.exit(1)

    print("Step 1: Creating app archive...")
    create_app_zip(app_dir, zip_path)

    print("\nStep 2: Creating self-extracting executable...")
    append_zip_to_exe(launcher_exe, zip_path, output_exe)

    print("\nStep 3: Verifying...")
    if not verify_result(output_exe):
        sys.exit(1)

    # Cleanup temp zip
    zip_path.unlink()
    print("\nDone! Distribute: dist/furdown-py.exe")

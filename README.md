# furdown-py


A Python rewrite of [furdown](https://github.com/crouvpony47/furdown) - mass downloader for FurAffinity.

<img width="1024" height="1024" alt="icon" src="https://github.com/user-attachments/assets/d2b9fc17-a580-4388-8df6-e39779216036" />

## Features

- Download galleries, scraps, favorites, and folders
- Download submissions inbox
- Download from list of submission IDs/URLs
- Customizable filename templates
- Track downloaded submissions (avoid re-downloads)
- Update mode: detect and re-download updated submissions
- Save HTML descriptions
- GUI and CLI modes
- Portable mode support

## Download

Grab the latest `furdown-py.exe` from [Releases](https://github.com/crouvpony47/furdown-py/releases). It's a single file — no installation or dependencies needed.

On first launch it will set itself up automatically (one-time, takes a few seconds).

## Usage

### GUI Mode

Double-click `furdown-py.exe` (or run it without arguments). You'll be prompted to log in to FurAffinity on first use.

### CLI Mode

```bash
# Download a gallery
furdown-py -g https://www.furaffinity.net/gallery/username

# Download scraps with descriptions
furdown-py -g https://www.furaffinity.net/scraps/username -d

# Download from file of URLs
furdown-py -f urls.txt -o /path/to/downloads

# Update mode (check for updated submissions)
furdown-py -g URL -u

# Don't re-download files in database
furdown-py -g URL -dbi
```

### CLI Arguments

| Argument | Description |
|----------|-------------|
| `-g URL` | Gallery/scraps/favorites URL to download |
| `-f FILE` | File containing URLs (one per line) |
| `-d` | Save HTML descriptions |
| `-u` | Update mode: check for updated submissions |
| `-o DIR` | Override download directory |
| `-st TEMPLATE` | Override filename template |
| `-dt TEMPLATE` | Override description filename template |
| `-dbi` | Skip files already in database |
| `-dbf` | Force re-download (ignore database) |
| `-v` | Show version |

### Environment Variables

For headless/automated use, you can bypass WebView authentication:

```bash
export FURDOWN_COOKIES="a=xxx; b=xxx; ..."
export FURDOWN_USERAGENT="Mozilla/5.0 ..."
```

## Filename Templates

Available variables:

| Variable | Description |
|----------|-------------|
| `%SUBMID%` | Submission ID |
| `%ARTIST%` | Artist username |
| `%TITLE%` | Submission title |
| `%FILEID%` | Initial file ID |
| `%CURFILEID%` | Current file ID (changes on update) |
| `%FILEPART%` | Original filename with extension |
| `%FILEPARTNE%` | Original filename without extension |
| `%EXT%` | File extension |
| `%PDYEAR%` | Publication year |
| `%PDMON%` | Publication month |
| `%PDDAY%` | Publication day |
| `%PDHOUR%` | Publication hour |
| `%PDMIN%` | Publication minute |
| `%PDSEC%` | Publication second |
| `%SCRAPS%` | Scraps indicator |

Default template: `%ARTIST%%SCRAPS%/%SUBMID%.%FILEPART%`

## Portable Mode

Create an empty file named `furdown-portable.conf` next to the executable to enable portable mode. All configuration, database, and application files will be stored locally instead of in the user data directory.

## Building from Source

Requires Python 3.10+.

```bash
git clone https://github.com/crouvpony47/furdown-py
cd furdown-py

# Run from source
pip install -r requirements.txt
python main.py

# Or install as package
pip install -e .
furdown
```

### Building the Executable

Place an `icon.png` in the project root (optional), then:

```bash
build.bat
```

This produces `dist/furdown-py.exe` — a self-extracting executable that bundles the full application.

## Differences from Original

- Python instead of C#/.NET
- JSON configuration instead of binary serialization
- JSON database instead of binary format
- PyQt6 WebEngine instead of WebView2
- Cross-platform (Windows, Linux, macOS)
- Single-file self-extracting executable

## License

MIT License - See [LICENSE](LICENSE)

## Credits

Original project: [crouvpony47/furdown](https://github.com/crouvpony47/furdown)

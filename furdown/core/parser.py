"""
FurAffinity page parser.
Handles HTML scraping for gallery listings and submission pages.
"""

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from html import unescape
from typing import Optional
from urllib.parse import quote

from .submission import SubmissionProps
from .templates import strip_invalid_filename_chars


# =============================================================================
# Regex Patterns
# =============================================================================

# Auth check - looks for logout link
RE_LOGOUT_LINK = re.compile(r'class="[^"]*logout-link[^"]*"')

# Classic theme detection
RE_CLASSIC_THEME = re.compile(r'/themes/classic/')

# Extract default username from commissions link
RE_DEFAULT_USER = re.compile(r'href="/commissions/(.+?)/"')

# Submission ID and file ID from gallery listing
# Group 1: submission ID, Group 2: file ID
RE_SUBMISSION_LISTING = re.compile(
    r'figure id="sid-(.+?)".+?@.+?-(.+?)[."]',
    re.DOTALL
)

# Download URL components
# Groups: artist, curfid (current file id), fid (initial file id), fname
RE_DOWNLOAD_URL = re.compile(
    r'/art/(?P<artist>.+?)/.*?(?P<curfid>\d+?)/(?P<fid>.+?)\.(?P<fname>.*)$'
)

# Favorites next page
RE_FAVS_NEXT = re.compile(r'<form.+?action="/favorites/.+?/(.+?)/next')

# Submissions inbox pagination
RE_INBOX_NEXT = re.compile(r'<a.*?(new|old)~(.+?)@(.*?)/.*?/a>')

# Submission title
RE_TITLE = re.compile(r'<h2><p>(.+?)</p></h2>')

# Submission date (Unix timestamp)
RE_DATE = re.compile(
    r'<strong.+?class="popup_date".+data-time="(.+?)".+?</strong>'
)

# Human readable date in title attribute
RE_DATE_READABLE = re.compile(r'title="(.+?)".*?>(.+?)</')

# Scraps location check
def make_scraps_check_pattern(artist: str) -> re.Pattern:
    return re.compile(rf'href="/scraps/{re.escape(artist)}/"')


# =============================================================================
# URL Handling
# =============================================================================

@dataclass
class ParsedUrl:
    """Parsed FA URL with type and components."""
    url_type: str  # gallery, scraps, favorites, folder, inbox, submission
    user: str = ""
    folder_id: str = ""
    folder_name: str = ""
    submission_id: str = ""


def fix_gallery_url(url: str) -> str:
    """
    Normalize a FA gallery URL.
    
    Handles:
    - Missing https://
    - http:// to https://
    - Missing www.
    - Trailing slashes
    """
    url = url.strip(" /")
    
    # Add protocol if missing
    if not url.startswith("http"):
        url = "https://" + url
    
    # Force https
    url = url.replace("http://", "https://")
    
    # Ensure www.
    url = url.replace("https://furaffinity.net", "https://www.furaffinity.net")
    
    return url


def parse_fa_url(url: str) -> Optional[ParsedUrl]:
    """
    Parse a FurAffinity URL and extract components.
    
    Returns None if URL is not recognized.
    """
    url = fix_gallery_url(url)
    
    # Folder URL
    folder_match = re.match(
        r'https://www\.furaffinity\.net/gallery/([^/]+)/folder/(\d+)(/([^/]+))?',
        url
    )
    if folder_match:
        return ParsedUrl(
            url_type="folder",
            user=folder_match.group(1),
            folder_id=folder_match.group(2),
            folder_name=folder_match.group(4) or "folder"
        )
    
    # Gallery/scraps/favorites
    gal_match = re.match(
        r'https://www\.furaffinity\.net/(gallery|scraps|favorites)/([^/]+)',
        url
    )
    if gal_match:
        return ParsedUrl(
            url_type=gal_match.group(1),
            user=gal_match.group(2)
        )
    
    # Submissions inbox
    if url.startswith("https://www.furaffinity.net/msg/submissions"):
        return ParsedUrl(url_type="inbox")
    
    # Single submission
    sub_match = re.match(
        r'https://www\.furaffinity\.net/view/(\d+)',
        url
    )
    if sub_match:
        return ParsedUrl(
            url_type="submission",
            submission_id=sub_match.group(1)
        )
    
    return None


def build_gallery_url(parsed: ParsedUrl, page: int = 1) -> str:
    """Build gallery URL for a specific page."""
    base = "https://www.furaffinity.net"
    
    if parsed.url_type == "folder":
        url = f"{base}/gallery/{parsed.user}/folder/{parsed.folder_id}/{parsed.folder_name}"
    elif parsed.url_type in ("gallery", "scraps", "favorites"):
        url = f"{base}/{parsed.url_type}/{parsed.user}"
    elif parsed.url_type == "inbox":
        url = f"{base}/msg/submissions"
    else:
        return ""
    
    if page > 1:
        url += f"/{page}"
    else:
        url += "/"
    
    return url


# =============================================================================
# Auth Checking
# =============================================================================

def check_auth(html: str) -> tuple[bool, Optional[str]]:
    """
    Check if user is authenticated from page HTML.
    
    Returns:
        Tuple of (is_authenticated, error_message)
    """
    # Check for logout link = authenticated
    if RE_LOGOUT_LINK.search(html):
        # Check for classic theme
        if RE_CLASSIC_THEME.search(html):
            return False, "Classic theme detected. Please switch to Modern theme."
        return True, None
    
    return False, "Not authenticated"


def extract_default_user(html: str) -> Optional[str]:
    """Extract logged-in username from page HTML."""
    match = RE_DEFAULT_USER.search(html)
    return match.group(1) if match else None


# =============================================================================
# Gallery Parsing
# =============================================================================

@dataclass
class GalleryEntry:
    """Single entry from gallery listing."""
    submission_id: str
    file_id: str
    is_scraps: bool = False


def parse_gallery_page(html: str, is_scraps: bool = False) -> list[GalleryEntry]:
    """
    Parse gallery page and extract submission entries.
    
    Args:
        html: Page HTML content
        is_scraps: Whether this is a scraps gallery
    
    Returns:
        List of GalleryEntry objects
    """
    entries = []
    
    # Find all submissions in page
    for match in RE_SUBMISSION_LISTING.finditer(html):
        # Check for malformed match (contains </figure)
        if "</figure" in match.group(0):
            print("Warning: Unexpected match pattern, skipping")
            continue
        
        try:
            sub_id = match.group(1)
            file_id = match.group(2)
            
            entries.append(GalleryEntry(
                submission_id=sub_id,
                file_id=file_id,
                is_scraps=is_scraps
            ))
        except (ValueError, IndexError) as e:
            print(f"Warning: Failed to parse submission entry: {e}")
            continue
    
    return entries


def get_favorites_next_id(html: str) -> Optional[int]:
    """Extract next page ID for favorites pagination."""
    match = RE_FAVS_NEXT.search(html)
    if match:
        try:
            return int(match.group(1))
        except ValueError:
            pass
    return None


@dataclass
class InboxPagination:
    """Pagination info for submissions inbox."""
    direction: str  # "new" or "old"
    timestamp: int
    spp: int  # submissions per page


def get_inbox_next_page(html: str, current_direction: str, current_timestamp: int) -> Optional[InboxPagination]:
    """Extract next page info for submissions inbox."""
    matches = RE_INBOX_NEXT.findall(html)
    
    for direction, timestamp_str, spp_str in matches:
        try:
            timestamp = int(timestamp_str)
            spp = int(spp_str) if spp_str else 48
            
            # Check if this is a valid "next" page
            if current_direction == "new" and timestamp < current_timestamp:
                return InboxPagination(direction, timestamp, spp)
            elif current_direction == "old" and timestamp > current_timestamp:
                return InboxPagination(direction, timestamp, spp)
            elif current_timestamp == 0:  # First page
                return InboxPagination(direction, timestamp, spp)
        except ValueError:
            continue
    
    return None


# =============================================================================
# Submission Page Parsing
# =============================================================================

def parse_submission_page(html: str, submission_id: str) -> Optional[SubmissionProps]:
    """
    Parse a submission page and extract all properties.
    
    Args:
        html: Submission page HTML
        submission_id: Known submission ID
    
    Returns:
        SubmissionProps if successful, None otherwise
    """
    props = SubmissionProps()
    props.submid = submission_id
    
    # Find download URL
    download_keys = [
        '<a href="//d.facdn.net/',
        '<a href="//d2.facdn.net/',
        '<a href="//d.furaffinity.net/'
    ]
    
    download_start = -1
    for key in download_keys:
        pos = html.find(key)
        if pos >= 0:
            download_start = pos
            break
    
    if download_start < 0:
        print("[Error] No download link found on page")
        return None
    
    # Extract download URL
    html_from_download = html[download_start:]
    url_start = html_from_download.find("/")
    url_end = html_from_download.find('"', url_start)
    props.url = "https:" + html_from_download[url_start:url_end]
    
    # Parse URL components
    url_match = RE_DOWNLOAD_URL.search(props.url)
    if not url_match:
        print(f"[Error] Could not parse download URL: {props.url}")
        return None
    
    props.artist = url_match.group("artist")
    props.curfileid = url_match.group("curfid")
    props.fileid = url_match.group("fid")
    filename = url_match.group("fname")
    
    # Parse filename
    # Pattern: artist_originalname.ext OR artist.originalname.ext (old)
    fname_pattern = re.compile(rf'^{re.escape(props.artist)}[_.](.+)')
    fname_match = fname_pattern.match(filename)
    
    if fname_match:
        filepart = fname_match.group(1)
        
        # Handle missing extension
        if filepart.endswith(".") or "." not in filepart:
            print("Info: Missing filename extension, assuming .jpg")
            if filepart.endswith("."):
                filepart = filepart[:-1] + ".jpg"
            else:
                filepart = filepart + ".jpg"
        
        parts = filepart.rsplit(".", 1)
        props.filepart = strip_invalid_filename_chars(filepart)
        props.filepartne = strip_invalid_filename_chars(parts[0])
        props.ext = strip_invalid_filename_chars(parts[1]) if len(parts) > 1 else "jpg"
    else:
        # Completely broken filename
        print("Info: Broken filename detected, using 'unknown.jpg'")
        props.filepart = "unknown.jpg"
        props.filepartne = "unknown"
        props.ext = "jpg"
    
    props.filefull = strip_invalid_filename_chars(
        f"{props.fileid}.{props.artist}_{props.filepart}"
    )
    
    # Detect scraps location
    scraps_pattern = make_scraps_check_pattern(props.artist)
    title_key = '<div class="submission-title">'
    title_pos = html.find(title_key)
    
    scraps_match = scraps_pattern.search(html)
    if scraps_match and title_pos > 0 and scraps_match.start() < title_pos:
        props.is_scraps = True
        print("Location: scraps")
    else:
        print("Location: main gallery")
    
    # Set default date
    props.fill_date_from_datetime(datetime.now())
    props.title = "Unknown"
    
    # Extract title
    if title_pos >= 0:
        # Find the title div content
        html_from_title = html[title_pos:]
        title_match = RE_TITLE.search(html_from_title)
        if title_match:
            raw_title = unescape(title_match.group(1))
            props.title = strip_invalid_filename_chars(raw_title)
            print(f"Title: {props.title}")
    
    # Extract date
    date_match = RE_DATE.search(html)
    if date_match:
        try:
            unix_time = int(date_match.group(1))
            dt = datetime.fromtimestamp(unix_time, tz=timezone.utc)
            props.fill_date_from_datetime(dt)
        except (ValueError, OSError) as e:
            print(f"Warning: Cannot parse date: {e}")
    
    return props


def extract_description_html(html: str, props: SubmissionProps) -> str:
    """
    Extract and format description HTML from submission page.
    
    Args:
        html: Full submission page HTML
        props: Parsed submission properties
    
    Returns:
        Formatted description HTML
    """
    desc_key = '<div class="submission-description user-submitted-links">'
    end_div = "</div>"
    
    desc_start = html.find(desc_key)
    if desc_start < 0:
        return ""
    
    html_from_desc = html[desc_start:]
    
    # Find closing div (nested)
    first_end = html_from_desc.find(end_div)
    second_end = html_from_desc.find(end_div, first_end + 1)
    
    if second_end < 0:
        return ""
    
    description = html_from_desc[:second_end + len(end_div)]
    
    # Fix relative URLs
    description = description.replace('href="/', 'href="https://furaffinity.net/')
    description = description.replace('src="//', 'src="https://')
    
    # Extract human-readable date
    date_str = ""
    date_match = RE_DATE.search(html)
    if date_match:
        readable_match = RE_DATE_READABLE.search(date_match.group(0))
        if readable_match:
            date_str = readable_match.group(1)
            # Check if fuzzy/fixed are swapped
            if " ago" in date_str:
                date_str = readable_match.group(2)
    
    # Build formatted HTML
    header = f'''<div class="submission-description-container link-override">
    <div class="submission-title">
        <h2 class="submission-title-header">{props.title}</h2>
        Posted {date_str}
    </div><hr>'''
    
    return header + description

"""Core application logic."""

from .app import AppCore, get_core
from .submission import SubmissionProps
from .downloader import FAClient, get_client
from .parser import parse_fa_url, fix_gallery_url
from .templates import generate_filename, TEMPLATE_HELP

__all__ = [
    "AppCore",
    "get_core",
    "SubmissionProps",
    "FAClient",
    "get_client",
    "parse_fa_url",
    "fix_gallery_url",
    "generate_filename",
    "TEMPLATE_HELP",
]

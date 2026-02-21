"""
Command-line interface for furdown.
"""

import argparse
import asyncio
import sys
from typing import Optional

from .. import __version__
from ..core.app import get_core
from ..core.downloader import close_client
from ..storage.settings import GlobalSettings, get_settings
from ..storage.database import get_db


def create_parser() -> argparse.ArgumentParser:
    """Create the argument parser."""
    parser = argparse.ArgumentParser(
        prog="furdown",
        description="Mass downloader for FurAffinity",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  furdown -g https://www.furaffinity.net/gallery/username
  furdown -g https://www.furaffinity.net/scraps/username -d
  furdown -f urls.txt -o /path/to/downloads
  furdown -g URL -u -dbi
        """
    )
    
    # Main options
    parser.add_argument(
        "-g", "--gallery",
        metavar="URL",
        help="Gallery/scraps/favorites/folder URL to download"
    )
    
    parser.add_argument(
        "-f", "--file",
        metavar="FILE",
        help="File containing list of URLs (one per line)"
    )
    
    parser.add_argument(
        "-d", "--descriptions",
        action="store_true",
        help="Save HTML descriptions"
    )
    
    parser.add_argument(
        "-u", "--update",
        action="store_true",
        help="Update mode: check for updated submissions"
    )
    
    # Output options
    parser.add_argument(
        "-o", "--output",
        metavar="DIR",
        help="Override download directory"
    )
    
    parser.add_argument(
        "-st", "--submission-template",
        metavar="TEMPLATE",
        help="Override filename template"
    )
    
    parser.add_argument(
        "-dt", "--description-template",
        metavar="TEMPLATE",
        help="Override description filename template"
    )
    
    # Database options
    parser.add_argument(
        "-dbi", "--db-ignore",
        action="store_true",
        help="Skip files already in database (download only once)"
    )
    
    parser.add_argument(
        "-dbf", "--db-force",
        action="store_true",
        help="Allow re-downloading files in database"
    )
    
    # Other
    parser.add_argument(
        "-v", "--version",
        action="version",
        version=f"furdown-py {__version__}",
        help="Show version and exit"
    )
    
    return parser


async def run_cli(args: argparse.Namespace) -> int:
    """
    Run CLI with parsed arguments.
    
    Returns:
        Exit code (0 for success)
    """
    # Initialize settings
    GlobalSettings()
    settings = get_settings()
    
    # Apply overrides
    if args.output:
        settings.download_path = args.output
    
    if args.submission_template:
        settings.filename_template = args.submission_template
    
    if args.description_template:
        settings.descr_filename_template = args.description_template
    
    if args.db_ignore:
        settings.download_only_once = True
    
    if args.db_force:
        settings.download_only_once = False
    
    # Determine URL
    url: Optional[str] = None
    
    if args.gallery:
        url = args.gallery
    elif args.file:
        url = f"${args.file}"
    
    if not url:
        print("Error: No gallery URL or file provided.")
        print("Use -g URL or -f FILE. See --help for usage.")
        return 1
    
    # Initialize core
    core = get_core()
    
    # Check authentication
    if not await core.init():
        print("\nAuthentication failed!")
        print("Please run in GUI mode first to log in, or set FURDOWN_COOKIES environment variable.")
        return 1
    
    try:
        # Process
        results = await core.process_url(
            url,
            save_descriptions=args.descriptions,
            update_mode=args.update
        )
        
        # Report results
        msg = f"\nDownloaded {results.processed_count} files."
        
        if results.failed_pages or results.failed_downloads:
            msg += "\nSome files failed - check get_sub_page_failed.log and download_failed.log"
        
        print(msg)
        return 0
        
    except FileNotFoundError as e:
        print(f"Error: {e}")
        return 1
    except Exception as e:
        print(f"Error: {e}")
        return 1
    finally:
        await close_client()


def main(argv: Optional[list[str]] = None) -> int:
    """Main CLI entry point."""
    parser = create_parser()
    
    if argv is None:
        argv = sys.argv[1:]
    
    # Handle legacy -b flag (batch mode indicator from original)
    if argv and argv[0] == "-b":
        argv = argv[1:]
    
    if not argv:
        parser.print_help()
        return 0
    
    args = parser.parse_args(argv)
    
    return asyncio.run(run_cli(args))


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""
EPUB Chapter Splitter (Fixed Version)
Splits an EPUB file into individual chapter files based on Table of Contents.
Handles duplicate TOC entries and section markers intelligently.
"""

import argparse
import os
import re
import sys
from pathlib import Path
from typing import List, Tuple, Optional, Dict
from urllib.parse import unquote, urlparse

import ebooklib
from ebooklib import epub
from lxml import etree
from weasyprint import HTML, CSS
from io import BytesIO


def sanitize_filename(filename: str, max_length: int = 100) -> str:
    """
    Sanitize a string to be used as a filename.

    Args:
        filename: The string to sanitize
        max_length: Maximum length of the filename

    Returns:
        A sanitized filename string
    """
    # Remove or replace invalid characters
    filename = re.sub(r'[<>:"/\\|?*]', '', filename)
    # Replace multiple spaces with single space
    filename = re.sub(r'\s+', ' ', filename)
    # Remove leading/trailing whitespace and dots
    filename = filename.strip('. ')
    # Truncate if too long
    if len(filename) > max_length:
        filename = filename[:max_length].strip()
    # If empty after sanitization, use a default
    if not filename:
        filename = 'untitled'
    return filename


WORD_TO_NUM = {
    'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5,
    'six': 6, 'seven': 7, 'eight': 8, 'nine': 9, 'ten': 10,
    'eleven': 11, 'twelve': 12, 'thirteen': 13, 'fourteen': 14, 'fifteen': 15,
    'sixteen': 16, 'seventeen': 17, 'eighteen': 18, 'nineteen': 19, 'twenty': 20,
    'twenty-one': 21, 'twenty-two': 22, 'twenty-three': 23, 'twenty-four': 24,
    'twenty-five': 25, 'twenty-six': 26, 'twenty-seven': 27, 'twenty-eight': 28,
    'twenty-nine': 29, 'thirty': 30,
}


def extract_chapter_number(title: str) -> Optional[int]:
    """
    Extract chapter number from a title string.

    Args:
        title: The chapter title

    Returns:
        Chapter number as integer, or None if not found
    """
    # Try patterns like "Chapter 1:", "Chapter 1 ", "Chapter 1.", etc.
    patterns = [
        r'Chapter\s+(\d+)',
        r'Ch\.?\s+(\d+)',
        r'^(\d+)\.',  # "1. Title"
        r'^(\d+)\s',  # "1 Title"
    ]

    for pattern in patterns:
        match = re.search(pattern, title, re.IGNORECASE)
        if match:
            return int(match.group(1))

    # Try word numbers: "One. The Basics", "Two. A Brief Visit"
    word_pattern = r'^(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|twenty-one|twenty-two|twenty-three|twenty-four|twenty-five|twenty-six|twenty-seven|twenty-eight|twenty-nine|thirty)[.\s:]'
    match = re.search(word_pattern, title, re.IGNORECASE)
    if match:
        return WORD_TO_NUM.get(match.group(1).lower())

    return None


def is_section_marker(title: str) -> bool:
    """
    Check if a TOC entry is a section marker rather than actual content.

    Args:
        title: The TOC entry title

    Returns:
        True if this is a section marker (Part, Appendix, etc.)
    """
    # Patterns for section markers
    section_patterns = [
        r'^Part\s+[IVX\d]+',  # Part I, Part II, Part 1, etc.
        r'^Section\s+[IVX\d]+',  # Section I, Section 1, etc.
        r'^Book\s+[IVX\d]+',  # Book I, Book II, etc.
        r'^Volume\s+[IVX\d]+',  # Volume I, Volume 1, etc.
        r'^Appendices$',  # Just "Appendices"
        r'^Front\s+Matter$',  # Front Matter
        r'^Back\s+Matter$',  # Back Matter
        r'^Index$',  # Index
        r'^Glossary$',  # Glossary
        r'^Table\s+of\s+Contents$',  # TOC
        r'^Preface$',  # Preface
        r'^Introduction$',  # Introduction (standalone)
        r'^Foreword$',  # Foreword
    ]

    for pattern in section_patterns:
        if re.match(pattern, title.strip(), re.IGNORECASE):
            return True

    return False


def score_title_quality(title: str) -> int:
    """
    Score the quality/informativeness of a title.
    Higher scores mean more descriptive titles.

    Args:
        title: The chapter title

    Returns:
        Quality score (higher is better)
    """
    score = 0

    # Start with base score from length
    score += len(title)

    # Titles with colons often have subtitles (more descriptive)
    if ':' in title:
        score += 100

    # Penalize titles that are just "Chapter X" with nothing else
    if re.match(r'^Chapter\s+\d+\s*$', title, re.IGNORECASE):
        score -= 500

    # Heavily penalize titles with excessive dots/ellipsis (TOC formatting artifacts)
    dot_count = title.count('.')
    if dot_count > 5:
        score -= dot_count * 20  # Much heavier penalty

    # Penalize titles with many consecutive dots
    if '. .' in title or '...' in title:
        score -= 100

    # Bonus for titles with actual words after the chapter number
    if re.search(r'Chapter\s+\d+[:\s]+\w+', title, re.IGNORECASE):
        score += 50

    # Prefer titles that end with page numbers (cleaner format)
    if re.search(r'\d+\s*$', title):
        score += 50

    # Penalize titles that look like sentence fragments (semicolons, lowercase starts after commas)
    if ';' in title:
        # Check if it's a fragment by looking for lowercase after semicolon
        if re.search(r';\s+[a-z]', title):
            score -= 200

    # Penalize titles with commas followed by lowercase (likely fragments)
    if re.search(r',\s+[a-z]{2,}', title):  # At least 2 lowercase letters to avoid initials
        score -= 150

    return score


def deduplicate_chapters(raw_chapters: List[Tuple[str, str]]) -> List[Tuple[int, str, str]]:
    """
    Deduplicate chapters by chapter number, keeping the best title for each.

    Args:
        raw_chapters: List of (title, href) tuples

    Returns:
        List of (chapter_num, best_title, href) tuples, sorted by chapter number
    """
    # Group chapters by chapter number
    chapters_by_number: Dict[int, List[Tuple[str, str, int]]] = {}

    for title, href in raw_chapters:
        chapter_num = extract_chapter_number(title)

        if chapter_num is not None:
            quality = score_title_quality(title)

            if chapter_num not in chapters_by_number:
                chapters_by_number[chapter_num] = []

            chapters_by_number[chapter_num].append((title, href, quality))

    # Select best title for each chapter number
    deduplicated = []
    for chapter_num in sorted(chapters_by_number.keys()):
        entries = chapters_by_number[chapter_num]
        # Sort by quality score (descending) and pick the best
        best_entry = max(entries, key=lambda x: x[2])
        best_title, best_href, _ = best_entry
        deduplicated.append((chapter_num, best_title, best_href))

    return deduplicated


def extract_toc_chapters(book: epub.EpubBook) -> List[Tuple[int, str, str]]:
    """
    Extract chapter information from the EPUB's Table of Contents.
    Handles duplicate entries, section markers, and poorly structured TOCs.

    Args:
        book: The EpubBook object

    Returns:
        List of tuples: (chapter_number, chapter_title, href)
    """
    raw_chapters = []

    def process_item(item):
        """Process a TOC item and extract title/href."""
        title = None
        href = None

        if isinstance(item, tuple):
            # EPUB2 format: (Section, [children])
            section, children = item
            if hasattr(section, 'title') and hasattr(section, 'href'):
                title = section.title
                href = section.href

            # Also process children
            if children:
                for child in children:
                    process_item(child)

        elif isinstance(item, epub.Link):
            # EPUB3 format or simple link
            title = item.title
            href = item.href

        elif isinstance(item, epub.Section):
            # Section object
            if hasattr(item, 'title') and hasattr(item, 'href'):
                title = item.title
                href = item.href

        elif isinstance(item, list):
            for subitem in item:
                process_item(subitem)

        # Add to raw chapters if we found both title and href
        if title and href:
            # Skip section markers
            if not is_section_marker(title):
                # Only add if it looks like a chapter
                if extract_chapter_number(title) is not None:
                    raw_chapters.append((title, href))

    toc = book.toc
    if not toc:
        return []

    if isinstance(toc, list):
        for item in toc:
            process_item(item)
    else:
        process_item(toc)

    # Deduplicate and sort
    return deduplicate_chapters(raw_chapters)


def get_item_by_href(book: epub.EpubBook, href: str) -> Optional[epub.EpubItem]:
    """
    Get an EPUB item by its href, handling fragments and URL encoding.

    Args:
        book: The EpubBook object
        href: The href to look up (may include fragment identifier)

    Returns:
        The matching EpubItem or None
    """
    # Remove fragment identifier if present
    href_without_fragment = href.split('#')[0]
    # Decode URL encoding
    href_without_fragment = unquote(href_without_fragment)

    # Try direct lookup
    item = book.get_item_with_href(href_without_fragment)
    if item:
        return item

    # Try with different path variations
    for item in book.get_items():
        if hasattr(item, 'file_name'):
            if item.file_name == href_without_fragment:
                return item
            # Try matching just the filename
            if os.path.basename(item.file_name) == os.path.basename(href_without_fragment):
                return item

    return None


def create_chapter_epub(book: epub.EpubBook, chapter_num: int, chapter_title: str,
                       chapter_href: str, next_chapter_href: Optional[str], output_path: Path) -> Tuple[bool, Optional[List], Optional[str]]:
    """
    Create a new EPUB file containing a single chapter.
    Extracts all content from chapter_href up to (but not including) next_chapter_href.

    Args:
        book: The original EpubBook object
        chapter_num: Chapter number (for numbering)
        chapter_title: Title of the chapter
        chapter_href: href where the chapter starts in the original EPUB
        next_chapter_href: href where the next chapter starts (None for last chapter)
        output_path: Path where the new EPUB should be saved

    Returns:
        Tuple of (success: bool, chapter_items: List or None, original_title: str or None)
    """
    # Create a new EPUB book
    new_book = epub.EpubBook()

    # Copy metadata
    new_book.set_identifier(book.get_metadata('DC', 'identifier')[0][0] if book.get_metadata('DC', 'identifier') else 'unknown')

    original_title = book.get_metadata('DC', 'title')[0][0] if book.get_metadata('DC', 'title') else 'Unknown'
    new_book.set_title(f"{original_title} - {chapter_title}")

    new_book.set_language(book.get_metadata('DC', 'language')[0][0] if book.get_metadata('DC', 'language') else 'en')

    # Copy authors
    authors = book.get_metadata('DC', 'creator')
    if authors:
        for author in authors:
            new_book.add_author(author[0])

    # Get all items in the spine (reading order)
    spine_items = []
    for item_id, linear in book.spine:
        item = book.get_item_with_id(item_id)
        if item and item.get_type() == ebooklib.ITEM_DOCUMENT:
            spine_items.append(item)

    # Find the range of spine items for this chapter
    chapter_items = []
    start_collecting = False

    # Normalize hrefs for comparison
    chapter_file = chapter_href.split('#')[0]
    next_chapter_file = next_chapter_href.split('#')[0] if next_chapter_href else None

    for item in spine_items:
        item_file = item.file_name

        # Start collecting when we hit the chapter's file
        if not start_collecting and item_file == chapter_file:
            start_collecting = True

        # Collect items while in the chapter range
        if start_collecting:
            # Stop if we hit the next chapter's file
            if next_chapter_file and item_file == next_chapter_file:
                break
            chapter_items.append(item)

    # If we didn't find items by file matching, fall back to single item
    if not chapter_items:
        chapter_item = get_item_by_href(book, chapter_href)
        if not chapter_item:
            print(f"Warning: Could not find content for chapter: {chapter_title}")
            return (False, None, None)
        chapter_items = [chapter_item]

    # Add all chapter items
    for item in chapter_items:
        new_book.add_item(item)

    # Collect all referenced items (CSS, images, fonts, etc.)
    referenced_items = set()

    def collect_references(item):
        """Recursively collect all items referenced by this item."""
        if item.get_type() == ebooklib.ITEM_DOCUMENT:
            try:
                content = item.get_content()
                tree = etree.HTML(content)

                # Find all links, images, and other references
                for elem in tree.xpath('//*[@href or @src]'):
                    ref = elem.get('href') or elem.get('src')
                    if ref and not ref.startswith(('http://', 'https://', 'mailto:', '#')):
                        # Resolve relative path
                        base_path = os.path.dirname(item.file_name)
                        resolved_path = os.path.normpath(os.path.join(base_path, ref)).replace('\\', '/')
                        ref_item = get_item_by_href(book, resolved_path)
                        if ref_item and ref_item not in referenced_items:
                            referenced_items.add(ref_item)
            except Exception as e:
                print(f"Warning: Error parsing references in {item.file_name}: {e}")

    # Collect references from all chapter items
    for item in chapter_items:
        collect_references(item)

    # Add all referenced items
    for item in referenced_items:
        new_book.add_item(item)

    # Create spine (reading order) with all chapter items
    new_book.spine = ['nav'] + chapter_items

    # Add navigation
    new_book.toc = (epub.Link(chapter_items[0].file_name, chapter_title, 'chapter'),)

    # Add default NCX and Nav files
    new_book.add_item(epub.EpubNcx())
    new_book.add_item(epub.EpubNav())

    # Write the EPUB file
    try:
        epub.write_epub(str(output_path), new_book)
        return (True, chapter_items, original_title)
    except Exception as e:
        print(f"Error writing EPUB for chapter '{chapter_title}': {e}")
        return (False, None, None)


def create_chapter_pdf(book: epub.EpubBook, chapter_items: List, chapter_title: str,
                       original_title: str, output_path: Path) -> bool:
    """
    Create a PDF file from chapter items.

    Args:
        book: The original EpubBook object
        chapter_items: List of EpubItem objects containing the chapter content
        chapter_title: Title of the chapter
        original_title: Original book title
        output_path: Path where the PDF should be saved

    Returns:
        True if successful, False otherwise
    """
    if not chapter_items:
        return False

    try:
        # Combine all chapter HTML content
        combined_html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <title>{original_title} - {chapter_title}</title>
            <style>
                body {{
                    font-family: Georgia, serif;
                    line-height: 1.6;
                    max-width: 800px;
                    margin: 40px auto;
                    padding: 20px;
                    color: #333;
                }}
                h1, h2, h3, h4, h5, h6 {{
                    margin-top: 1.5em;
                    margin-bottom: 0.5em;
                    line-height: 1.2;
                }}
                p {{
                    margin-bottom: 1em;
                }}
                img {{
                    max-width: 100%;
                    height: auto;
                }}
                @page {{
                    margin: 2cm;
                }}
            </style>
        </head>
        <body>
            <h1>{chapter_title}</h1>
        """

        # Add each item's content
        for item in chapter_items:
            if item.get_type() == ebooklib.ITEM_DOCUMENT:
                try:
                    content = item.get_content().decode('utf-8')

                    # Remove XML declaration if present (lxml doesn't like it with unicode strings)
                    content = re.sub(r'<\?xml[^>]+\?>\s*', '', content)

                    # Parse HTML content
                    tree = etree.HTML(content)
                    body = tree.find('.//body')

                    if body is not None:
                        # Get text content recursively from body and all descendants
                        body_html = etree.tostring(body, encoding='unicode', method='html')
                        # Strip opening and closing body tags
                        body_html = re.sub(r'^<body[^>]*>', '', body_html)
                        body_html = re.sub(r'</body>$', '', body_html)
                        combined_html += body_html
                    else:
                        # No body tag found, just add the content as-is
                        combined_html += content
                except Exception as e:
                    pass  # Skip items that fail to process

        combined_html += """
        </body>
        </html>
        """

        # Convert HTML to PDF
        HTML(string=combined_html).write_pdf(str(output_path))
        return True

    except Exception as e:
        print(f"Error creating PDF for chapter '{chapter_title}': {e}")
        return False


def split_epub(epub_path: str, output_dir: str = None) -> None:
    """
    Split an EPUB file into individual chapter files.

    Args:
        epub_path: Path to the input EPUB file
        output_dir: Directory where chapter files should be saved (optional)
    """
    # Validate input file
    if not os.path.exists(epub_path):
        print(f"Error: File not found: {epub_path}")
        sys.exit(1)

    if not epub_path.lower().endswith('.epub'):
        print(f"Error: File must be an EPUB file: {epub_path}")
        sys.exit(1)

    print(f"Reading EPUB: {epub_path}")

    # Read the EPUB file
    try:
        book = epub.read_epub(epub_path)
    except Exception as e:
        print(f"Error reading EPUB file: {e}")
        sys.exit(1)

    # Extract chapters from TOC
    chapters = extract_toc_chapters(book)

    if not chapters:
        print("Error: No chapters found in Table of Contents")
        print("The EPUB file may not have a proper TOC structure")
        sys.exit(1)

    print(f"Found {len(chapters)} unique chapters (after deduplication)")

    # Determine output directory
    if output_dir is None:
        # Create subdirectory based on book name
        book_name = Path(epub_path).stem
        output_dir = os.path.join('chapters', book_name)

    # Create output directories for EPUB and PDF
    output_path = Path(output_dir)
    epub_output_path = output_path / 'epub'
    pdf_output_path = output_path / 'pdf'

    epub_output_path.mkdir(parents=True, exist_ok=True)
    pdf_output_path.mkdir(parents=True, exist_ok=True)
    print(f"Output directory: {output_path}")
    print(f"  EPUB: {epub_output_path}")
    print(f"  PDF:  {pdf_output_path}")

    # Process each chapter
    success_count_epub = 0
    success_count_pdf = 0

    for i, (chapter_num, chapter_title, chapter_href) in enumerate(chapters):
        # Get next chapter's href (None for last chapter)
        next_chapter_href = chapters[i + 1][2] if i + 1 < len(chapters) else None

        # Create filename
        sanitized_title = sanitize_filename(chapter_title)
        base_filename = f"{chapter_num:02d}_{sanitized_title}"
        epub_filename = f"{base_filename}.epub"
        pdf_filename = f"{base_filename}.pdf"

        epub_output_file = epub_output_path / epub_filename
        pdf_output_file = pdf_output_path / pdf_filename

        print(f"Creating: {base_filename}")

        # Create EPUB
        success, chapter_items, original_title = create_chapter_epub(
            book, chapter_num, chapter_title, chapter_href, next_chapter_href, epub_output_file
        )

        if success:
            success_count_epub += 1
            print(f"  ✓ EPUB created")

            # Create PDF using the same chapter items
            if create_chapter_pdf(book, chapter_items, chapter_title, original_title, pdf_output_file):
                success_count_pdf += 1
                print(f"  ✓ PDF created")
            else:
                print(f"  ✗ PDF failed")
        else:
            print(f"  ✗ Failed to create chapter: {chapter_title}")

    print(f"\nCompleted:")
    print(f"  EPUB: {success_count_epub}/{len(chapters)} chapters extracted successfully")
    print(f"  PDF:  {success_count_pdf}/{len(chapters)} chapters extracted successfully")
    print(f"Output location: {output_path.absolute()}")


def main():
    """Main entry point for the script."""
    parser = argparse.ArgumentParser(
        description='Split an EPUB file into individual chapter files',
        epilog='Example: python split_epub.py books/mybook.epub'
    )
    parser.add_argument(
        'epub_file',
        nargs='?',
        default=None,
        help='Path to the EPUB file to split (default: scan books/ folder)'
    )
    parser.add_argument(
        '-o', '--output',
        help='Output directory for chapter files (default: chapters/<book_name>/)',
        default=None
    )

    args = parser.parse_args()

    if args.epub_file:
        split_epub(args.epub_file, args.output)
    else:
        # Scan books/ folder for EPUBs
        books_dir = Path('books')
        if not books_dir.exists():
            print("Error: books/ folder not found")
            print("Create it and add EPUB files, or specify a file path")
            sys.exit(1)

        epub_files = list(books_dir.glob('*.epub'))
        if not epub_files:
            print("No EPUB files found in books/ folder")
            sys.exit(1)

        print(f"Found {len(epub_files)} EPUB file(s) in books/\n")
        for epub_file in epub_files:
            print(f"{'='*60}")
            split_epub(str(epub_file), args.output)
            print()


if __name__ == '__main__':
    main()

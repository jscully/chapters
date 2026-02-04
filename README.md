# EPUB Chapter Splitter

A Python utility that splits EPUB files into individual chapter files (both EPUB and PDF) for easier reading and learning.

## Overview

This tool reads an EPUB file and extracts each chapter based on the book's Table of Contents (TOC), creating separate EPUB and PDF files for each chapter. Perfect for studying textbooks, breaking down long books into manageable sections, or extracting specific chapters for reference.

## Quick Start

**If you're getting too many chapter files** (e.g., 104 files for a 33-chapter book), use the fixed version:

```bash
python split_epub_fixed.py books/yourbook.epub
```

This automatically handles duplicate TOC entries and section markers, giving you the correct number of unique chapters.

## Versions

### `split_epub_fixed.py` (Recommended)
The improved version with intelligent deduplication:
- **Automatically detects and removes duplicate TOC entries**
- **Filters out section markers** (Part I, Part II, etc.)
- **Smart title selection** - picks the most descriptive title when duplicates exist
- **Handles poorly structured EPUBs** with flat or repetitive TOC structures
- Creates both EPUB and PDF outputs

### `split_epub.py` (Original)
Basic version that processes all TOC entries as-is. May create duplicate files if the EPUB has a repetitive TOC structure.

**Recommendation**: Use `split_epub_fixed.py` for all books, especially technical/academic books which often have complex TOC structures.

## Features

- Extracts chapters based on the book's Table of Contents
- **Intelligent deduplication** - handles books with duplicate TOC entries
- **Dual output** - creates both EPUB and PDF files for each chapter
- **Smart title scoring** - selects the most descriptive chapter title
- Filters section markers (Part I, II, etc.) automatically
- Preserves original formatting, images, and styling
- Automatically names files with chapter numbers and titles (e.g., `01_Introduction.epub`)
- Handles referenced resources (CSS, images, fonts)
- Creates organized output in subdirectories

## Requirements

- Python 3.7 or higher
- pip (Python package manager)

## Installation

1. Install the required dependencies:

```bash
pip install -r requirements.txt
```

This will install:
- `ebooklib` - For reading and writing EPUB files
- `lxml` - For parsing HTML/XML content

## Usage

### Basic Usage (Recommended)

```bash
python split_epub_fixed.py path/to/your/book.epub
```

This will create a subdirectory in `chapters/` with the book's name and save all chapter files there (both EPUB and PDF formats).

### Example

```bash
python split_epub_fixed.py books/Python_Programming_Guide.epub
```

Output:
```
chapters/Python_Programming_Guide/
├── epub/
│   ├── 01_Introduction.epub
│   ├── 02_Getting_Started.epub
│   ├── 03_Basic_Syntax.epub
│   └── ...
└── pdf/
    ├── 01_Introduction.pdf
    ├── 02_Getting_Started.pdf
    ├── 03_Basic_Syntax.pdf
    └── ...
```

### Custom Output Directory

You can specify a custom output directory:

```bash
python split_epub_fixed.py books/mybook.epub -o custom/output/path
```

### Help

```bash
python split_epub_fixed.py --help
```

## How It Works

### `split_epub_fixed.py` (Improved Algorithm)

1. **Reads the EPUB**: Opens and parses the EPUB file structure
2. **Extracts TOC**: Reads the Table of Contents to identify all entries
3. **Deduplicates Chapters**:
   - Extracts chapter numbers from all TOC entries
   - Groups entries by chapter number
   - Scores each title for quality/descriptiveness
   - Selects the best title for each chapter
   - Filters out section markers (Part I, Part II, etc.)
4. **Creates Chapter Files**: For each unique chapter:
   - Creates both EPUB and PDF files
   - Copies the chapter content
   - Includes all referenced resources (images, CSS, fonts)
   - Names files based on chapter number and best title
5. **Saves Output**: Writes all chapter files to organized subdirectories

### Title Quality Scoring

The tool intelligently scores TOC entries to pick the best title:
- **Prefers**: Titles with colons (subtitles), proper capitalization, page numbers
- **Avoids**: Excessive dots (...), sentence fragments, generic "Chapter X" entries
- **Example**: For Chapter 7, prefers "Chapter 7: Why Processes Are Critical to Scale 131" over "Chapter 7" or "Chapter 7 .........."

## Understanding the Duplicate TOC Problem

Many EPUB files (especially technical and academic books) have **duplicate TOC entries** for the same chapter. This happens because:

1. **Multiple TOC formats**: The EPUB contains references from different sections (main TOC, part TOCs, running headers)
2. **Page number listings**: Separate entries for TOC page listings vs. actual chapters
3. **Section markers**: "Part I", "Part II" entries mixed with chapter entries
4. **Navigation aids**: Short references ("Chapter 7") alongside full titles

### Example

A book with 33 chapters might have a TOC with 104 entries like this:
```
Entry 1-31:   Chapters 3-33 (TOC page format with dots)
Entry 32:     "Part I" (section marker)
Entry 33-38:  Chapters 1-6 (full titles with page numbers) ← Best quality
Entry 39-44:  Chapters 1-6 (short "Chapter X" format)
Entry 45:     "Part II" (section marker)
Entry 46-58:  Chapters 7-19 (full titles)
Entry 59-73:  Chapters 7-19 (short format)
...and so on
```

The original `split_epub.py` would create **104 files** (with duplicates).
The fixed `split_epub_fixed.py` creates **33 unique chapters** by intelligently deduplicating.

## File Naming

Chapter files are named using this pattern:
- Format: `{chapter_number}_{sanitized_title}.epub`
- Chapter numbers are zero-padded (01, 02, ..., 10, 11, ...)
- Titles are sanitized to remove invalid filename characters
- Maximum filename length is 100 characters

Examples:
- `01_Introduction.epub`
- `02_Getting_Started_with_Python.epub`
- `03_Variables_and_Data_Types.epub`

## Troubleshooting

### Too Many Chapter Files Created

**Problem**: The tool created way more files than the book actually has chapters (e.g., 104 files for a 33-chapter book).

**Solution**: Use `split_epub_fixed.py` instead of `split_epub.py`. The fixed version automatically:
- Detects duplicate TOC entries
- Filters section markers (Part I, II, etc.)
- Selects the best title for each unique chapter

**Diagnosis**: Run the diagnostic tool to see your book's TOC structure:
```bash
python inspect_toc.py books/yourbook.epub | head -100
```

### "No chapters found in Table of Contents"

This means the EPUB file doesn't have a proper TOC structure. Some possible reasons:
- The EPUB is malformed or non-standard
- The book doesn't define chapters in its navigation structure
- The file might not be a valid EPUB

Try the original `split_epub.py` which has less strict filtering, or check if the EPUB is valid.

### "Could not find content for chapter"

This warning appears when a TOC entry references content that can't be found. The tool will skip this chapter and continue with others. This is normal for some TOC entries that are just navigation aids.

### Missing images or styling

If extracted chapters are missing images or CSS:
- The original EPUB might use absolute URLs for resources
- The resource references might be malformed
- This is rare but can happen with non-standard EPUBs

### PDF Generation Fails

If EPUB files are created but PDF generation fails:
- Ensure `weasyprint` is installed: `pip install weasyprint`
- WeasyPrint requires additional system dependencies (see requirements.txt)
- Some complex EPUBs with custom fonts may have PDF rendering issues

## Project Structure

```
chapters/
├── books/                    # Place your EPUB files here
│   └── book.epub
├── chapters/                 # Extracted chapters saved here
│   └── [book_name]/         # Each book gets its own subdirectory
│       ├── epub/            # EPUB format chapters
│       └── pdf/             # PDF format chapters
├── split_epub_fixed.py      # Main script (RECOMMENDED)
├── split_epub.py            # Original script
├── inspect_toc.py           # Diagnostic tool for TOC analysis
├── requirements.txt         # Python dependencies
├── venv/                    # Virtual environment
└── README.md               # This file
```

## Limitations

- Requires EPUB files to have a valid Table of Contents
- Only supports EPUB format as input (not PDF, MOBI, or other formats)
- Chapter detection relies on the book's TOC structure
- Some complex EPUB formatting may not translate perfectly to PDF
- Chapter boundaries are determined by TOC entries (content between chapters is included)

## Tips

- **Always use `split_epub_fixed.py`** unless you need the raw TOC output
- Make sure your EPUB files are in the `books/` directory for easy organization
- Use `inspect_toc.py` to diagnose TOC structure issues before splitting
- The tool preserves all metadata and attributes from the original book
- Each chapter EPUB is a fully valid, standalone EPUB file
- PDFs are formatted with clean typography suitable for reading
- If you get too many files, that's a sign you need the fixed version!

## Diagnostic Tools

### Inspecting TOC Structure

To understand how your EPUB's Table of Contents is structured:

```bash
python inspect_toc.py books/yourbook.epub
```

This shows:
- All TOC entries with their titles and hrefs
- Nesting structure (if any)
- Total number of entries

Useful for diagnosing why you're getting unexpected chapter counts.

## Which Version to Use?

| Scenario | Recommended Script |
|----------|-------------------|
| Technical/academic books | `split_epub_fixed.py` |
| Books with many TOC entries | `split_epub_fixed.py` |
| Getting duplicate chapters | `split_epub_fixed.py` |
| Want both EPUB and PDF | `split_epub_fixed.py` |
| Simple fiction books | Either version works |
| Debugging TOC issues | `inspect_toc.py` first |
| Need exact TOC structure | `split_epub.py` (no filtering) |

## License

This is a personal utility script. Feel free to modify and use as needed.

## Contributing

This is a personal project, but suggestions and improvements are welcome!

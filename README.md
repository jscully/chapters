# EPUB Chapter Splitter

Splits EPUB files into individual chapter files (EPUB and PDF) based on Table of Contents.

## Quick Start

```bash
pip install -r requirements.txt
python split_epub.py                    # process all EPUBs in books/
python split_epub.py books/mybook.epub  # process single file
```

## Features

- Extracts chapters based on TOC
- Intelligent deduplication of duplicate TOC entries
- Filters section markers (Part I, II, etc.)
- Dual output: EPUB and PDF
- Smart title scoring for best chapter names
- Preserves formatting, images, styling

## Usage

```bash
python split_epub.py                          # process all EPUBs in books/
python split_epub.py path/to/book.epub        # process single file
python split_epub.py book.epub -o output/dir  # custom output directory
```

Output structure:
```
chapters/Book_Name/
├── epub/
│   ├── 01_Introduction.epub
│   └── ...
└── pdf/
    ├── 01_Introduction.pdf
    └── ...
```

## Requirements

- Python 3.7+
- `ebooklib` - EPUB reading/writing
- `lxml` - HTML/XML parsing
- `weasyprint` - PDF generation

## Troubleshooting

**"No chapters found"**: EPUB lacks proper TOC structure or chapters aren't numbered.

**PDF fails**: Ensure weasyprint is installed with system dependencies.

**Missing images/styling**: Some non-standard EPUBs have malformed resource references.

## Limitations

- Requires valid TOC in EPUB
- Only EPUB input supported
- Chapter detection relies on numbered chapter patterns

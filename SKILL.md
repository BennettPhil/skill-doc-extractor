---
name: doc-extractor
description: A code documentation extractor that parses source files and generates structured API documentation from comments, type annotations, and function signatures.
version: 0.1.0
license: Apache-2.0
---

# doc-extractor

Parses Python, JavaScript, and TypeScript source files to extract structured API documentation from comments, type annotations, and function signatures.

## Features

- **Python**: Uses the `ast` module for accurate extraction of functions, classes, methods, parameters with type annotations, return types, and docstrings.
- **JavaScript/TypeScript**: Uses regex patterns to extract JSDoc comments, function signatures, arrow functions, class methods, and TypeScript type annotations.
- **Output formats**: Markdown (default) or JSON.
- **Privacy control**: Skips private/internal items (prefixed with `_`) unless `--include-private` is specified.
- **Flexible input**: Accepts individual file paths or directories (recursively scans for supported files).

## Usage

```bash
# Single file
./scripts/run.sh path/to/file.py

# Directory
./scripts/run.sh src/

# JSON output
./scripts/run.sh --format=json path/to/file.py

# Include private items
./scripts/run.sh --include-private path/to/file.py
```

---
name: doc-extractor
description: A tool that extracts structured API documentation from Python and JavaScript source files.
version: 0.1.0
license: Apache-2.0
---

# Code Documentation Extractor

## Purpose
This skill parses source files (Python and JavaScript) to extract function signatures and their associated documentation (docstrings or JSDoc). it generates a structured Markdown report, making it easier to review and share API definitions.

## Quick Start

```bash
$ ./scripts/run.py my_script.py
# API Documentation for my_script.py
...
```

## Usage Examples

### Example: Extract from Python

```bash
$ ./scripts/run.py main.py
```

### Example: Extract from JavaScript

```bash
$ ./scripts/run.py index.js
```

## Options Reference
- `file`: Path to the source file (positional argument).

## Validation
This skill's correctness is validated by `scripts/test.sh`, which verifies extraction accuracy for both Python docstrings and JSDoc comments.

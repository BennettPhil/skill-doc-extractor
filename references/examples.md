# doc-extractor Usage Examples

## Basic Python File

Given `example.py`:

```python
"""Module for math utilities."""

def add(a: int, b: int) -> int:
    """Add two numbers together."""
    return a + b

class Calculator:
    """A simple calculator class."""

    def multiply(self, x: float, y: float) -> float:
        """Multiply two numbers."""
        return x * y
```

### Markdown Output (default)

```bash
./scripts/run.sh example.py
```

### JSON Output

```bash
./scripts/run.sh --format=json example.py
```

## JavaScript with JSDoc

```bash
./scripts/run.sh src/utils.js
```

## TypeScript File

```bash
./scripts/run.sh --format=json src/api.ts
```

## Directory Scan

```bash
./scripts/run.sh --format=markdown src/
```

## Include Private Members

```bash
./scripts/run.sh --include-private lib/internal.py
```

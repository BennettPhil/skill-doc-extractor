#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EXTRACT="python3 ${SCRIPT_DIR}/extract.py"
TMPDIR=$(mktemp -d)
PASS=0
FAIL=0

cleanup() {
    rm -rf "$TMPDIR"
}
trap cleanup EXIT

pass() {
    PASS=$((PASS + 1))
    echo "  PASS: $1"
}

fail() {
    FAIL=$((FAIL + 1))
    echo "  FAIL: $1"
    echo "    $2"
}

echo "=== doc-extractor test suite ==="
echo ""

# -----------------------------------------------------------------------
# Test 1: Python file with functions and docstrings
# -----------------------------------------------------------------------
echo "Test 1: Python file with functions and docstrings"

cat > "$TMPDIR/funcs.py" << 'PY1'
"""A utility module."""

def greet(name: str) -> str:
    """Greet someone by name."""
    return f"Hello, {name}!"

def add(a: int, b: int = 0) -> int:
    """Add two numbers."""
    return a + b
PY1

OUTPUT=$($EXTRACT "$TMPDIR/funcs.py")

if echo "$OUTPUT" | grep -qF -- "greet(name: str) -> str"; then
    pass "found greet signature"
else
    fail "greet signature" "expected 'greet(name: str) -> str'"
fi

if echo "$OUTPUT" | grep -qF -- "Greet someone by name."; then
    pass "found greet docstring"
else
    fail "greet docstring" "expected 'Greet someone by name.'"
fi

if echo "$OUTPUT" | grep -qF -- "add(a: int, b: int = 0) -> int"; then
    pass "found add signature with default"
else
    fail "add signature" "expected 'add(a: int, b: int = 0) -> int'"
fi

if echo "$OUTPUT" | grep -qF -- "A utility module."; then
    pass "found module docstring"
else
    fail "module docstring" "expected 'A utility module.'"
fi

echo ""

# -----------------------------------------------------------------------
# Test 2: Python class with methods and type hints
# -----------------------------------------------------------------------
echo "Test 2: Python class with methods and type hints"

cat > "$TMPDIR/myclass.py" << 'PY2'
class Calculator:
    """A simple calculator."""

    def add(self, x: float, y: float) -> float:
        """Add two floats."""
        return x + y

    def _internal(self) -> None:
        """Private helper."""
        pass
PY2

OUTPUT=$($EXTRACT "$TMPDIR/myclass.py")

if echo "$OUTPUT" | grep -qF -- "class \`Calculator\`"; then
    pass "found class Calculator"
else
    fail "class Calculator" "expected 'class \`Calculator\`'"
fi

if echo "$OUTPUT" | grep -qF -- "A simple calculator."; then
    pass "found class docstring"
else
    fail "class docstring" "expected 'A simple calculator.'"
fi

if echo "$OUTPUT" | grep -qF -- "add(self, x: float, y: float) -> float"; then
    pass "found method add signature"
else
    fail "method add" "expected method signature"
fi

# Private method should be excluded
if echo "$OUTPUT" | grep -qF -- "_internal"; then
    fail "private excluded" "private method _internal should be excluded"
else
    pass "private method excluded"
fi

echo ""

# -----------------------------------------------------------------------
# Test 3: JavaScript file with JSDoc comments
# -----------------------------------------------------------------------
echo "Test 3: JavaScript file with JSDoc comments"

cat > "$TMPDIR/utils.js" << 'JS1'
/**
 * Fetch data from an API endpoint.
 * @param {string} url - The URL to fetch
 * @param {object} options - Fetch options
 * @returns {Promise}
 */
function fetchData(url, options) {
    return fetch(url, options);
}

/**
 * Format a currency value.
 * @param {number} amount - The amount
 * @param {string} currency - Currency code
 * @returns {string}
 */
const formatCurrency = (amount, currency) => {
    return `${currency} ${amount.toFixed(2)}`;
};
JS1

OUTPUT=$($EXTRACT "$TMPDIR/utils.js")

if echo "$OUTPUT" | grep -qF -- "fetchData"; then
    pass "found fetchData"
else
    fail "fetchData" "expected fetchData function"
fi

if echo "$OUTPUT" | grep -qF -- "Fetch data from an API endpoint."; then
    pass "found fetchData docstring"
else
    fail "fetchData docstring" "expected JSDoc description"
fi

if echo "$OUTPUT" | grep -qF -- "formatCurrency"; then
    pass "found formatCurrency arrow function"
else
    fail "formatCurrency" "expected formatCurrency arrow function"
fi

if echo "$OUTPUT" | grep -qF -- "url"; then
    pass "found url parameter"
else
    fail "url param" "expected url parameter"
fi

echo ""

# -----------------------------------------------------------------------
# Test 4: No documentation (still extracts signatures)
# -----------------------------------------------------------------------
echo "Test 4: No documentation (still extracts signatures)"

cat > "$TMPDIR/nodoc.py" << 'PY3'
def compute(x, y):
    return x * y

class Processor:
    def run(self, data):
        return data
PY3

OUTPUT=$($EXTRACT "$TMPDIR/nodoc.py")

if echo "$OUTPUT" | grep -qF -- "compute(x, y)"; then
    pass "found compute signature without docs"
else
    fail "compute" "expected 'compute(x, y)'"
fi

if echo "$OUTPUT" | grep -qF -- "run(self, data)"; then
    pass "found run method signature without docs"
else
    fail "run method" "expected 'run(self, data)'"
fi

echo ""

# -----------------------------------------------------------------------
# Test 5: Empty file
# -----------------------------------------------------------------------
echo "Test 5: Empty file"

cat > "$TMPDIR/empty.py" << 'PY4'
PY4

OUTPUT=$($EXTRACT "$TMPDIR/empty.py")

if echo "$OUTPUT" | grep -qF -- "No documented items found."; then
    pass "empty file returns no-items message"
else
    # It should still produce valid markdown even if nothing found
    if echo "$OUTPUT" | grep -qF -- "# API Documentation"; then
        pass "empty file produces valid markdown header"
    else
        fail "empty file" "expected valid output for empty file"
    fi
fi

echo ""

# -----------------------------------------------------------------------
# Test 6: Non-existent file
# -----------------------------------------------------------------------
echo "Test 6: Non-existent file"

if $EXTRACT "$TMPDIR/nonexistent.py" 2>/dev/null; then
    fail "non-existent file" "should have exited with error"
else
    pass "non-existent file returns error exit code"
fi

echo ""

# -----------------------------------------------------------------------
# Test 7: JSON output format
# -----------------------------------------------------------------------
echo "Test 7: JSON output format"

OUTPUT=$($EXTRACT --format=json "$TMPDIR/funcs.py")

if echo "$OUTPUT" | python3 -c "import sys,json; json.load(sys.stdin)" 2>/dev/null; then
    pass "JSON output is valid JSON"
else
    fail "valid JSON" "output is not valid JSON"
fi

if echo "$OUTPUT" | grep -qF -- '"type": "function"'; then
    pass "JSON contains function type"
else
    fail "JSON function type" "expected '\"type\": \"function\"'"
fi

if echo "$OUTPUT" | grep -qF -- '"name": "greet"'; then
    pass "JSON contains function name"
else
    fail "JSON function name" "expected '\"name\": \"greet\"'"
fi

if echo "$OUTPUT" | grep -qF -- '"docstring": "Greet someone by name."'; then
    pass "JSON contains docstring"
else
    fail "JSON docstring" "expected docstring in JSON"
fi

if echo "$OUTPUT" | grep -qF -- '"type": "int"'; then
    pass "JSON contains param type"
else
    fail "JSON param type" "expected param type in JSON"
fi

if echo "$OUTPUT" | grep -qF -- '"returns": "str"'; then
    pass "JSON contains return type"
else
    fail "JSON return type" "expected return type in JSON"
fi

echo ""

# -----------------------------------------------------------------------
# Test 8: --include-private flag
# -----------------------------------------------------------------------
echo "Test 8: --include-private flag"

OUTPUT=$($EXTRACT --include-private "$TMPDIR/myclass.py")

if echo "$OUTPUT" | grep -qF -- "_internal"; then
    pass "private method included with flag"
else
    fail "include-private" "expected _internal to be included"
fi

echo ""

# -----------------------------------------------------------------------
# Test 9: Directory scanning
# -----------------------------------------------------------------------
echo "Test 9: Directory scanning"

mkdir -p "$TMPDIR/project/src"
cat > "$TMPDIR/project/src/main.py" << 'PY5'
def main() -> None:
    """Entry point."""
    pass
PY5

cat > "$TMPDIR/project/src/helpers.js" << 'JS2'
/**
 * Check if a value is defined.
 * @param {any} val - The value to check
 * @returns {boolean}
 */
function isDefined(val) {
    return val !== undefined && val !== null;
}
JS2

OUTPUT=$($EXTRACT "$TMPDIR/project/src")

if echo "$OUTPUT" | grep -qF -- "main() -> None"; then
    pass "directory scan found Python file"
else
    fail "directory scan Python" "expected main() from Python file"
fi

if echo "$OUTPUT" | grep -qF -- "isDefined"; then
    pass "directory scan found JS file"
else
    fail "directory scan JS" "expected isDefined from JS file"
fi

echo ""

# -----------------------------------------------------------------------
# Test 10: TypeScript file with type annotations
# -----------------------------------------------------------------------
echo "Test 10: TypeScript file with type annotations"

cat > "$TMPDIR/api.ts" << 'TS1'
/**
 * Represents a user in the system.
 */
class User {
    /**
     * Create a new user.
     */
    constructor(name: string, age: number) {
        this.name = name;
        this.age = age;
    }

    /**
     * Get the user greeting.
     */
    greet(): string {
        return `Hello, ${this.name}`;
    }
}

/**
 * Fetch a user by ID.
 * @param {number} id - User ID
 * @returns {Promise}
 */
async function getUser(id: number): Promise {
    return fetch(`/users/${id}`);
}
TS1

OUTPUT=$($EXTRACT "$TMPDIR/api.ts")

if echo "$OUTPUT" | grep -qF -- "class \`User\`"; then
    pass "found TypeScript class"
else
    fail "TS class" "expected class User"
fi

if echo "$OUTPUT" | grep -qF -- "getUser"; then
    pass "found async TS function"
else
    fail "TS async function" "expected getUser"
fi

if echo "$OUTPUT" | grep -qF -- "greet()"; then
    pass "found TS method"
else
    fail "TS method" "expected greet method"
fi

echo ""

# -----------------------------------------------------------------------
# Summary
# -----------------------------------------------------------------------
echo "=== Results ==="
TOTAL=$((PASS + FAIL))
echo "  Total: $TOTAL  Passed: $PASS  Failed: $FAIL"
echo ""

if [ "$FAIL" -gt 0 ]; then
    echo "SOME TESTS FAILED"
    exit 1
else
    echo "ALL TESTS PASSED"
    exit 0
fi

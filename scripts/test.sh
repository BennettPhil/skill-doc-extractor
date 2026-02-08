#!/usr/bin/env bash
# Test contract for doc-extractor

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUN="$SCRIPT_DIR/run.py"
PASS=0; FAIL=0; TOTAL=0

assert_contains() {
  local desc="$1" needle="$2" haystack="$3"
  ((TOTAL++))
  if echo "$haystack" | grep -qiF -- "$needle"; then
    ((PASS++)); echo "  PASS: $desc"
  else
    ((FAIL++)); echo "  FAIL: $desc (missing '$needle')"
  fi
}

echo "=== Tests for doc-extractor ==="

# Test 1: Python function extraction
cat <<EOF > sample.py
def calculate_area(radius):
    """Calculates the area of a circle.
    Args:
        radius: The radius of the circle.
    """
    return 3.14 * radius ** 2
EOF

OUTPUT1=$(python3 "$RUN" sample.py)
assert_contains "python - function name" "calculate_area" "$OUTPUT1"
assert_contains "python - description" "Calculates the area of a circle" "$OUTPUT1"
assert_contains "python - params" "radius" "$OUTPUT1"

# Test 2: JSDoc extraction
cat <<EOF > sample.js
/**
 * Greets a user.
 * @param {string} name - The user's name.
 */
function greet(name) {
    console.log('Hello ' + name);
}
EOF

OUTPUT2=$(python3 "$RUN" sample.js)
assert_contains "js - function name" "greet" "$OUTPUT2"
assert_contains "js - description" "Greets a user" "$OUTPUT2"

# Test 3: Help flag
assert_contains "help flag" "usage:" "$(python3 "$RUN" --help 2>&1)"

# Cleanup
rm sample.py sample.js

echo ""
echo "=== Results: $PASS/$TOTAL passed ==="
[ "$FAIL" -eq 0 ] || { echo "BLOCKED: $FAIL test(s) failed"; exit 1; }

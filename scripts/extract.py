#!/usr/bin/env python3
"""
doc-extractor: Parse source files and generate structured API documentation
from comments, type annotations, and function signatures.

Supports Python (.py), JavaScript (.js), and TypeScript (.ts/.tsx) files.
"""

import ast
import json
import os
import re
import sys
from pathlib import Path


SUPPORTED_EXTENSIONS = {".py", ".js", ".ts", ".tsx"}


def parse_args(argv):
    """Parse command-line arguments."""
    fmt = "markdown"
    include_private = False
    paths = []

    for arg in argv:
        if arg.startswith("--format="):
            fmt = arg.split("=", 1)[1]
            if fmt not in ("markdown", "json"):
                print(f"Error: unsupported format '{fmt}'. Use 'markdown' or 'json'.", file=sys.stderr)
                sys.exit(1)
        elif arg == "--include-private":
            include_private = True
        elif arg.startswith("-"):
            print(f"Error: unknown option '{arg}'.", file=sys.stderr)
            sys.exit(1)
        else:
            paths.append(arg)

    if not paths:
        print("Error: no file paths or directories specified.", file=sys.stderr)
        sys.exit(1)

    return fmt, include_private, paths


def resolve_files(paths):
    """Resolve paths to a list of supported source files."""
    files = []
    for p in paths:
        path = Path(p)
        if path.is_file():
            if path.suffix in SUPPORTED_EXTENSIONS:
                files.append(path)
            else:
                print(f"Warning: skipping unsupported file '{path}'.", file=sys.stderr)
        elif path.is_dir():
            for root, _dirs, filenames in os.walk(path):
                for fname in sorted(filenames):
                    fpath = Path(root) / fname
                    if fpath.suffix in SUPPORTED_EXTENSIONS:
                        files.append(fpath)
        else:
            print(f"Error: path '{path}' does not exist.", file=sys.stderr)
            sys.exit(1)
    return files


def is_private(name):
    """Check if a name is private/internal (starts with _)."""
    return name.startswith("_")


# ---------------------------------------------------------------------------
# Python extraction using ast
# ---------------------------------------------------------------------------

def annotation_to_str(node):
    """Convert an AST annotation node to a string representation."""
    if node is None:
        return None
    if isinstance(node, ast.Constant):
        return repr(node.value) if isinstance(node.value, str) else str(node.value)
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        value = annotation_to_str(node.value)
        return f"{value}.{node.attr}" if value else node.attr
    if isinstance(node, ast.Subscript):
        value = annotation_to_str(node.value)
        sl = annotation_to_str(node.slice)
        return f"{value}[{sl}]"
    if isinstance(node, ast.Tuple):
        parts = [annotation_to_str(e) for e in node.elts]
        return ", ".join(p for p in parts if p)
    if isinstance(node, ast.List):
        parts = [annotation_to_str(e) for e in node.elts]
        return ", ".join(p for p in parts if p)
    # Fallback: use ast.unparse for complex nodes
    try:
        return ast.unparse(node)
    except (AttributeError, Exception):
        return None


def extract_python_params(func_node):
    """Extract parameter info from an ast.FunctionDef or ast.AsyncFunctionDef."""
    params = []
    args = func_node.args

    # Compute defaults alignment: defaults are right-aligned to positional args
    num_args = len(args.args)
    num_defaults = len(args.defaults)
    default_offset = num_args - num_defaults

    for i, arg in enumerate(args.args):
        ptype = annotation_to_str(arg.annotation)
        default = None
        di = i - default_offset
        if di >= 0 and di < len(args.defaults):
            try:
                default = ast.unparse(args.defaults[di])
            except (AttributeError, Exception):
                default = "..."
        params.append({"name": arg.arg, "type": ptype, "default": default})

    # *args
    if args.vararg:
        ptype = annotation_to_str(args.vararg.annotation)
        params.append({"name": f"*{args.vararg.arg}", "type": ptype, "default": None})

    # keyword-only
    for i, arg in enumerate(args.kwonlyargs):
        ptype = annotation_to_str(arg.annotation)
        default = None
        if i < len(args.kw_defaults) and args.kw_defaults[i] is not None:
            try:
                default = ast.unparse(args.kw_defaults[i])
            except (AttributeError, Exception):
                default = "..."
        params.append({"name": arg.arg, "type": ptype, "default": default})

    # **kwargs
    if args.kwarg:
        ptype = annotation_to_str(args.kwarg.annotation)
        params.append({"name": f"**{args.kwarg.arg}", "type": ptype, "default": None})

    return params


def extract_python(filepath, include_private):
    """Extract documentation entries from a Python file using the ast module."""
    source = filepath.read_text(encoding="utf-8", errors="replace")
    try:
        tree = ast.parse(source, filename=str(filepath))
    except SyntaxError as e:
        print(f"Warning: syntax error in '{filepath}': {e}", file=sys.stderr)
        return []

    entries = []
    fname = str(filepath)

    # Module docstring
    mod_doc = ast.get_docstring(tree)
    if mod_doc:
        entries.append({
            "file": fname,
            "type": "module_docstring",
            "name": filepath.stem,
            "params": [],
            "returns": None,
            "docstring": mod_doc,
        })

    for node in ast.iter_child_nodes(tree):
        # Top-level functions
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if not include_private and is_private(node.name):
                continue
            ret = annotation_to_str(node.returns)
            params = extract_python_params(node)
            sig = build_python_sig(node.name, params, ret)
            entries.append({
                "file": fname,
                "type": "function",
                "name": node.name,
                "signature": sig,
                "params": params,
                "returns": ret,
                "docstring": ast.get_docstring(node),
            })

        # Top-level classes
        elif isinstance(node, ast.ClassDef):
            if not include_private and is_private(node.name):
                continue
            entries.append({
                "file": fname,
                "type": "class",
                "name": node.name,
                "params": [],
                "returns": None,
                "docstring": ast.get_docstring(node),
            })
            # Methods within the class
            for item in ast.iter_child_nodes(node):
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if not include_private and is_private(item.name):
                        continue
                    ret = annotation_to_str(item.returns)
                    params = extract_python_params(item)
                    sig = build_python_sig(item.name, params, ret)
                    entries.append({
                        "file": fname,
                        "type": "method",
                        "name": f"{node.name}.{item.name}",
                        "signature": sig,
                        "params": params,
                        "returns": ret,
                        "docstring": ast.get_docstring(item),
                    })

    return entries


def build_python_sig(name, params, returns):
    """Build a human-readable signature string."""
    parts = []
    for p in params:
        s = p["name"]
        if p["type"]:
            s += f": {p['type']}"
        if p["default"]:
            s += f" = {p['default']}"
        parts.append(s)
    sig = f"{name}({', '.join(parts)})"
    if returns:
        sig += f" -> {returns}"
    return sig


# ---------------------------------------------------------------------------
# JavaScript / TypeScript extraction using regex
# ---------------------------------------------------------------------------

# Regex for JSDoc blocks (captures position and content)
JSDOC_RE = re.compile(r'/\*\*\s*(.*?)\s*\*/', re.DOTALL)

# Regex for function declarations: function name(params) or async function name(params)
FUNC_DECL_RE = re.compile(
    r'(?:export\s+)?(?:async\s+)?function\s+(\w+)\s*(?:<[^>]*>)?\s*\(([^)]*)\)(?:\s*:\s*([^\s{]+))?\s*\{'
)

# Regex for arrow functions: const name = (params) => or const name = (params): RetType =>
ARROW_FUNC_RE = re.compile(
    r'(?:export\s+)?(?:const|let|var)\s+(\w+)\s*(?::\s*\w[^=]*)?\s*=\s*(?:async\s+)?(?:<[^>]*>)?\s*\(([^)]*)\)(?:\s*:\s*([^\s=>{]+))?\s*=>'
)

# Regex for class declarations
CLASS_RE = re.compile(
    r'(?:export\s+)?class\s+(\w+)(?:\s+extends\s+(\w+))?\s*\{'
)

# Regex for class methods: name(params) or async name(params)
METHOD_RE = re.compile(
    r'^\s+(?:(?:public|private|protected|static|async|readonly)\s+)*(\w+)\s*(?:<[^>]*>)?\s*\(([^)]*)\)(?:\s*:\s*([^\s{]+))?\s*\{',
    re.MULTILINE
)


def parse_jsdoc(text):
    """Parse a JSDoc comment block into description and tags."""
    lines = text.split("\n")
    clean = []
    tags = {}
    for line in lines:
        line = line.strip()
        # Remove leading *
        if line.startswith("*"):
            line = line[1:].strip()
        if line.startswith("@param"):
            m = re.match(r'@param\s+(?:\{([^}]*)\}\s+)?(\w+)\s*(.*)', line)
            if m:
                tags.setdefault("params", []).append({
                    "type": m.group(1),
                    "name": m.group(2),
                    "desc": m.group(3).strip(),
                })
        elif line.startswith("@returns") or line.startswith("@return"):
            m = re.match(r'@returns?\s+(?:\{([^}]*)\}\s*)?(.*)', line)
            if m:
                tags["returns"] = m.group(1) or m.group(2).strip()
        elif line:
            clean.append(line)

    return " ".join(clean).strip(), tags


def parse_js_params(param_str, jsdoc_tags):
    """Parse JS/TS function parameter string into param list."""
    params = []
    if not param_str.strip():
        return params

    # Simple split on comma, but respect nested generics
    depth = 0
    current = []
    for ch in param_str:
        if ch in ("(", "<", "[", "{"):
            depth += 1
            current.append(ch)
        elif ch in (")", ">", "]", "}"):
            depth -= 1
            current.append(ch)
        elif ch == "," and depth == 0:
            params.append("".join(current).strip())
            current = []
        else:
            current.append(ch)
    if current:
        params.append("".join(current).strip())

    result = []
    jsdoc_params = {p["name"]: p for p in jsdoc_tags.get("params", [])}

    for p in params:
        p = p.strip()
        if not p:
            continue

        # Handle destructured params
        if p.startswith("{") or p.startswith("["):
            result.append({"name": p.split("=")[0].strip(), "type": None, "default": None})
            continue

        # Check for default value
        default = None
        if "=" in p:
            p, default = p.rsplit("=", 1)
            p = p.strip()
            default = default.strip()

        # Check for type annotation (TS style: name: Type)
        ptype = None
        if ":" in p:
            name, ptype = p.split(":", 1)
            name = name.strip()
            ptype = ptype.strip()
        else:
            name = p.strip()

        # Fall back to JSDoc type if no inline type
        if ptype is None and name in jsdoc_params:
            ptype = jsdoc_params[name].get("type")

        result.append({"name": name, "type": ptype, "default": default})

    return result


def find_jsdoc_for_pos(source, jsdoc_blocks, start_pos):
    """Find the JSDoc block that immediately precedes a given position.

    A JSDoc block is associated with a declaration if the only thing between
    the end of the JSDoc comment and the start of the declaration is whitespace.
    We pick the closest preceding JSDoc block.
    """
    best = None
    best_distance = None
    for end_pos, doc_text in jsdoc_blocks:
        # The JSDoc must end before the declaration starts
        if end_pos > start_pos:
            continue
        between = source[end_pos:start_pos]
        # Only whitespace/newlines allowed between the JSDoc and the declaration
        if between.strip() == "":
            distance = start_pos - end_pos
            if best_distance is None or distance < best_distance:
                best = doc_text
                best_distance = distance
    return best


def extract_js_ts(filepath, include_private):
    """Extract documentation entries from a JS/TS file using regex."""
    source = filepath.read_text(encoding="utf-8", errors="replace")
    fname = str(filepath)
    entries = []

    # Build a list of JSDoc blocks with their ending positions
    jsdoc_blocks = []
    for m in JSDOC_RE.finditer(source):
        doc_text = m.group(1)
        end_pos = m.end()
        jsdoc_blocks.append((end_pos, doc_text))

    # Extract classes first so we can associate methods
    class_ranges = []
    for m in CLASS_RE.finditer(source):
        class_name = m.group(1)
        if not include_private and is_private(class_name):
            continue
        jsdoc_raw = find_jsdoc_for_pos(source, jsdoc_blocks, m.start())
        docstring = None
        if jsdoc_raw:
            docstring, _ = parse_jsdoc(jsdoc_raw)
        # Find class body range (from opening { to matching })
        brace_start = source.index("{", m.start())
        depth = 0
        brace_end = brace_start
        for i in range(brace_start, len(source)):
            if source[i] == "{":
                depth += 1
            elif source[i] == "}":
                depth -= 1
                if depth == 0:
                    brace_end = i
                    break
        class_ranges.append((class_name, brace_start, brace_end, docstring))
        entries.append({
            "file": fname,
            "type": "class",
            "name": class_name,
            "params": [],
            "returns": None,
            "docstring": docstring,
        })

    # Extract class methods
    for class_name, brace_start, brace_end, _ in class_ranges:
        class_body = source[brace_start:brace_end + 1]
        for m in METHOD_RE.finditer(class_body):
            method_name = m.group(1)
            if not include_private and is_private(method_name):
                continue
            # Skip keywords that look like methods
            if method_name in ("if", "for", "while", "switch", "catch"):
                continue
            abs_pos = brace_start + m.start()
            jsdoc_raw = find_jsdoc_for_pos(source, jsdoc_blocks, abs_pos)
            docstring = None
            jsdoc_tags = {}
            if jsdoc_raw:
                docstring, jsdoc_tags = parse_jsdoc(jsdoc_raw)
            params = parse_js_params(m.group(2), jsdoc_tags)
            returns = m.group(3) or jsdoc_tags.get("returns")
            sig_parts = []
            for p in params:
                s = p["name"]
                if p["type"]:
                    s += f": {p['type']}"
                if p["default"]:
                    s += f" = {p['default']}"
                sig_parts.append(s)
            sig = f"{method_name}({', '.join(sig_parts)})"
            if returns:
                sig += f": {returns}"
            entries.append({
                "file": fname,
                "type": "method",
                "name": f"{class_name}.{method_name}",
                "signature": sig,
                "params": params,
                "returns": returns,
                "docstring": docstring,
            })

    # Extract top-level function declarations
    for m in FUNC_DECL_RE.finditer(source):
        func_name = m.group(1)
        if not include_private and is_private(func_name):
            continue
        # Skip if inside a class
        inside_class = False
        for _, brace_start, brace_end, _ in class_ranges:
            if brace_start < m.start() < brace_end:
                inside_class = True
                break
        if inside_class:
            continue
        jsdoc_raw = find_jsdoc_for_pos(source, jsdoc_blocks, m.start())
        docstring = None
        jsdoc_tags = {}
        if jsdoc_raw:
            docstring, jsdoc_tags = parse_jsdoc(jsdoc_raw)
        params = parse_js_params(m.group(2), jsdoc_tags)
        returns = m.group(3) or jsdoc_tags.get("returns")
        sig_parts = []
        for p in params:
            s = p["name"]
            if p["type"]:
                s += f": {p['type']}"
            if p["default"]:
                s += f" = {p['default']}"
            sig_parts.append(s)
        sig = f"{func_name}({', '.join(sig_parts)})"
        if returns:
            sig += f": {returns}"
        entries.append({
            "file": fname,
            "type": "function",
            "name": func_name,
            "signature": sig,
            "params": params,
            "returns": returns,
            "docstring": docstring,
        })

    # Extract arrow functions
    for m in ARROW_FUNC_RE.finditer(source):
        func_name = m.group(1)
        if not include_private and is_private(func_name):
            continue
        inside_class = False
        for _, brace_start, brace_end, _ in class_ranges:
            if brace_start < m.start() < brace_end:
                inside_class = True
                break
        if inside_class:
            continue
        jsdoc_raw = find_jsdoc_for_pos(source, jsdoc_blocks, m.start())
        docstring = None
        jsdoc_tags = {}
        if jsdoc_raw:
            docstring, jsdoc_tags = parse_jsdoc(jsdoc_raw)
        params = parse_js_params(m.group(2), jsdoc_tags)
        returns = m.group(3) or jsdoc_tags.get("returns")
        sig_parts = []
        for p in params:
            s = p["name"]
            if p["type"]:
                s += f": {p['type']}"
            if p["default"]:
                s += f" = {p['default']}"
            sig_parts.append(s)
        sig = f"{func_name}({', '.join(sig_parts)})"
        if returns:
            sig += f": {returns}"
        entries.append({
            "file": fname,
            "type": "function",
            "name": func_name,
            "signature": sig,
            "params": params,
            "returns": returns,
            "docstring": docstring,
        })

    return entries


# ---------------------------------------------------------------------------
# Output formatting
# ---------------------------------------------------------------------------

def format_json(all_entries):
    """Format entries as JSON."""
    # Strip 'signature' key for clean JSON output
    clean = []
    for entry in all_entries:
        e = dict(entry)
        e.pop("signature", None)
        clean.append(e)
    return json.dumps(clean, indent=2, ensure_ascii=False)


def format_markdown(all_entries):
    """Format entries as Markdown documentation."""
    if not all_entries:
        return "# API Documentation\n\nNo documented items found.\n"

    lines = ["# API Documentation", ""]

    # Group by file
    files = {}
    for entry in all_entries:
        files.setdefault(entry["file"], []).append(entry)

    for filepath, entries in files.items():
        lines.append(f"## {filepath}")
        lines.append("")

        for entry in entries:
            etype = entry["type"]

            if etype == "module_docstring":
                lines.append("### Module Docstring")
                lines.append("")
                lines.append(entry["docstring"])
                lines.append("")
                lines.append("---")
                lines.append("")

            elif etype == "function":
                sig = entry.get("signature", entry["name"])
                lines.append(f"### `{sig}`")
                lines.append("")
                if entry.get("docstring"):
                    lines.append(entry["docstring"])
                    lines.append("")
                if entry["params"]:
                    lines.append("| Parameter | Type | Default |")
                    lines.append("|-----------|------|---------|")
                    for p in entry["params"]:
                        pname = p["name"]
                        ptype = p["type"] or "-"
                        pdefault = p["default"] or "-"
                        lines.append(f"| {pname} | {ptype} | {pdefault} |")
                    lines.append("")
                if entry.get("returns"):
                    lines.append(f"**Returns:** `{entry['returns']}`")
                    lines.append("")
                lines.append("---")
                lines.append("")

            elif etype == "class":
                lines.append(f"### class `{entry['name']}`")
                lines.append("")
                if entry.get("docstring"):
                    lines.append(entry["docstring"])
                    lines.append("")

            elif etype == "method":
                sig = entry.get("signature", entry["name"])
                lines.append(f"#### `{sig}`")
                lines.append("")
                if entry.get("docstring"):
                    lines.append(entry["docstring"])
                    lines.append("")
                if entry["params"]:
                    lines.append("| Parameter | Type | Default |")
                    lines.append("|-----------|------|---------|")
                    for p in entry["params"]:
                        pname = p["name"]
                        ptype = p["type"] or "-"
                        pdefault = p["default"] or "-"
                        lines.append(f"| {pname} | {ptype} | {pdefault} |")
                    lines.append("")
                if entry.get("returns"):
                    lines.append(f"**Returns:** `{entry['returns']}`")
                    lines.append("")
                lines.append("---")
                lines.append("")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    fmt, include_private, paths = parse_args(sys.argv[1:])
    files = resolve_files(paths)

    if not files:
        print("No supported source files found.", file=sys.stderr)
        sys.exit(1)

    all_entries = []
    for f in files:
        if f.suffix == ".py":
            all_entries.extend(extract_python(f, include_private))
        elif f.suffix in (".js", ".ts", ".tsx"):
            all_entries.extend(extract_js_ts(f, include_private))

    if fmt == "json":
        print(format_json(all_entries))
    else:
        print(format_markdown(all_entries))


if __name__ == "__main__":
    main()

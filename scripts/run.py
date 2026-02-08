#!/usr/bin/env python3

import sys
import re
import argparse
import os

def extract_docs(file_path):
    with open(file_path, 'r') as f:
        content = f.read()
        
    ext = os.path.splitext(file_path)[1]
    docs = []
    
    if ext == '.py':
        # Simple Python regex
        matches = re.finditer(r'def\s+(\w+)\s*\(([^)]*)\):(?:\s*"""(.*?)""")?', content, re.DOTALL)
        for m in matches:
            docs.append({
                "name": m.group(1),
                "params": m.group(2),
                "description": m.group(3).strip() if m.group(3) else "No description"
            })
    elif ext == '.js':
        # Simple JSDoc + function regex
        matches = re.finditer(r'/\*\*(.*?)\*/\s*function\s+(\w+)\s*\(([^)]*)\)', content, re.DOTALL)
        for m in matches:
            docs.append({
                "name": m.group(2),
                "params": m.group(3),
                "description": m.group(1).strip()
            })
            
    return docs

def main():
    parser = argparse.ArgumentParser(description="Code Documentation Extractor")
    parser.add_argument("file", help="Source file to extract documentation from")
    
    args = parser.parse_args()
    
    if not os.path.exists(args.file):
        print(f"Error: File '{args.file}' not found.", file=sys.stderr)
        sys.exit(2)
        
    docs = extract_docs(args.file)
    
    print(f"# API Documentation for {os.path.basename(args.file)}")
    for d in docs:
        print(f"\n## {d['name']}({d['params']})")
        print(d['description'])

if __name__ == "__main__":
    main()

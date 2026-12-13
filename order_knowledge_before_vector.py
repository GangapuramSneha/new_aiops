"""Retrieve a local runbook by keyword overlap, then follow its document reference."""

import re
from pathlib import Path

ROOT = Path(__file__).with_name("knowledge")


def terms(text):
    return set(re.findall(r"[a-z0-9_]+", text.lower()))


def retrieve_order_knowledge(evidence, directory=ROOT):
    logs = " ".join(line for line in evidence if line.startswith("[L"))
    query = terms(logs) - {"a", "an", "the", "is", "in", "for", "from", "of", "to", "and"}
    candidates = []
    for path in sorted(directory.glob("*_runbook.md")):
        if path.is_symlink():
            continue
        content = path.read_text(encoding="utf-8-sig")[:4000]
        score = len(query & terms(content))
        if score:
            candidates.append((score, path, content))
    if not candidates:
        return []
    _, path, content = max(candidates, key=lambda candidate: candidate[0])
    documents = [{"hop": 1, "document": path.name, "content": content}]
    reference = re.search(r"^Reference:\s*([\w-]+\.md)\s*$", content, re.MULTILINE)
    if reference:
        guide = directory / reference.group(1)
        if guide != path and not guide.is_symlink() and guide.is_file():
            documents.append({
                "hop": 2, "document": guide.name,
                "content": guide.read_text(encoding="utf-8-sig")[:4000],
            })
    return documents

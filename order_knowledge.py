"""Hybrid semantic and keyword-based multi-hop retrieval."""

import logging
import re
from pathlib import Path

ROOT = Path(__file__).with_name("knowledge")

MIN_SIMILARITY = 0.60

logger = logging.getLogger(__name__)


def terms(text):

    return set(
        re.findall(r"[a-z0-9_]+", text.lower())
    )


def retrieve_by_keyword(logs, directory):

    query = terms(logs) - {
        "a", "an", "the", "is", "in",
        "for", "from", "of", "to", "and"
    }

    candidates = []

    for path in sorted(
        directory.glob("*_runbook.md")
    ):

        if path.is_symlink():
            continue

        content = path.read_text(
            encoding="utf-8-sig"
        )[:4000]

        score = len(query & terms(content))

        if score:
            candidates.append(
                (score, path, content)
            )

    if not candidates:
        return None

    score, path, content = max(
        candidates,
        key=lambda candidate: candidate[0]
    )

    return {
        "hop": 1,
        "document": path.name,
        "content": content,
        "retrieval_method": "keyword_fallback",
        "keyword_score": score
    }


def retrieve_by_semantic_search(logs, directory):

    from vector_store import search_knowledge

    matches = search_knowledge(
        logs,
        top_k=1
    )

    if not matches:
        return None

    match = matches[0]

    if match["similarity"] < MIN_SIMILARITY:
        return None

    filename = match["document"]

    if Path(filename).name != filename:
        return None

    path = directory / filename

    if path.is_symlink() or not path.is_file():
        return None

    content = path.read_text(
        encoding="utf-8-sig"
    )[:4000]

    # Reject stale indexed content.
    if content != match["content"]:
        return None

    return {
        "hop": 1,
        "document": filename,
        "content": content,
        "retrieval_method": "semantic_search",
        "similarity": match["similarity"],
        "distance": match["distance"]
    }


def retrieve_order_knowledge(evidence, directory=ROOT):

    directory = Path(directory)

    logs = " ".join(
        line for line in evidence
        if line.startswith("[L")
    )

    if not logs.strip():
        return []

    first_hop = None

    # Hop 1: Semantic retrieval
    # Custom directories retain keyword retrieval.
    if directory.resolve() == ROOT.resolve():

        try:
            first_hop = retrieve_by_semantic_search(
                logs,
                directory
            )

        except Exception:
            logger.exception(
                "Semantic retrieval failed. "
                "Using keyword fallback."
            )

    # Fallback to original keyword retrieval.
    if first_hop is None:

        first_hop = retrieve_by_keyword(
            logs,
            directory
        )

    if first_hop is None:
        return []

    documents = [first_hop]

    # Hop 2: Follow the document reference.
    reference = re.search(
        r"^Reference:\s*([\w-]+\.md)\s*$",
        first_hop["content"],
        re.MULTILINE
    )

    if reference:

        guide = directory / reference.group(1)

        if (
            guide.name != first_hop["document"]
            and not guide.is_symlink()
            and guide.is_file()
        ):

            documents.append({
                "hop": 2,
                "document": guide.name,
                "content": guide.read_text(
                    encoding="utf-8-sig"
                )[:4000],
                "retrieval_method": "document_reference"
            })

    return documents
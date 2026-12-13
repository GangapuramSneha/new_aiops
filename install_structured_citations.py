from pathlib import Path

ROOT = Path(__file__).resolve().parent


def replace_once(source, old, new):
    if source.count(old) != 1:
        raise SystemExit(f"Could not match the installed code near: {old.splitlines()[0]}")
    return source.replace(old, new)


def main():
    paths = [ROOT / name for name in ("backend.py", "app.py", "telemetry_grounding.py")]
    backend, app, grounding = [p.read_text(encoding="utf-8-sig") for p in paths]
    if "from structured_telemetry_citations import" in backend:
        print("Structured citations already installed.")
        return
    backend = "from structured_telemetry_citations import apply_structured_citations\n" + backend
    backend = replace_once(backend,
        '"Cite [M1] and at least one supplied failure log in hypothesis. "',
        '"Also return an evidence_ids JSON array of strings containing M1 and at least one supplied failure log ID. "'
        '\n            "Use bare IDs, for example [\\\"M1\\\", \\\"L1\\\"]. "')
    backend = replace_once(backend,
        '    If telemetry is available, explain how it supports the hypothesis\n    and cite only evidence IDs present in the supplied telemetry.',
        '    If telemetry is available, explain how it supports the hypothesis.\n    Use only evidence IDs present in the supplied telemetry.')
    backend = replace_once(backend, '        validate_failure_hypothesis(investigation)',
        '        apply_structured_citations(investigation, data.get("evidence_ids"))')
    backend = replace_once(backend, 'import observed_http_500_count, validate_failure_hypothesis',
        'import observed_http_500_count')
    grounding = replace_once(grounding, '    citations = _citation_ids(hypothesis)',
        '    citations = set(result["evidence_ids"])')
    grounding = replace_once(grounding, 'from investigation_evaluation import _citation_ids\n\n\n', '')
    grounding = replace_once(grounding, 'The model draft must describe that finding and cite its log.',
        'The model draft must describe that finding and reference its log.')
    app = replace_once(app, '    validation = result.get("citation_validation")',
        '''    if result.get("evidence_ids"):
        st.caption("Matched evidence IDs: " + ", ".join(f"[{item}]" for item in result["evidence_ids"]))
    validation = result.get("citation_validation")''')
    app = replace_once(app, "Missing from hypothesis: ", "Missing required references: ")
    for path, source in zip(paths, (backend, app, grounding)):
        compile(source, str(path), "exec")
    for path, source in zip(paths, (backend, app, grounding)):
        path.with_suffix(".py.before_structured_citations").write_bytes(path.read_bytes())
        path.write_text(source, encoding="utf-8")
    print("Structured citations installed.")


if __name__ == "__main__":
    main()

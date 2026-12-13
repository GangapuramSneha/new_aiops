"""Apply the grounding update to the installed local telemetry workflow."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent


def replace_once(source, old, new):
    if source.count(old) != 1:
        raise SystemExit(f"Could not match the installed code near: {old.splitlines()[0]}")
    return source.replace(old, new)


def main():
    backend_path = ROOT / "backend.py"
    app_path = ROOT / "app.py"
    backend = backend_path.read_text(encoding="utf-8-sig")
    app = app_path.read_text(encoding="utf-8-sig")
    if "from telemetry_grounding import" in backend and 'result.get("grounding_review")' in app:
        print("Telemetry guardrail already installed.")
        return
    if "read_order_evidence()" not in backend:
        raise SystemExit("Install the local order telemetry update first.")

    backend = "from telemetry_grounding import observed_http_500_count, validate_failure_hypothesis\n" + backend
    backend = replace_once(backend, '        if not evidence:\n            raise HTTPException(404, "No order telemetry in the last 30 minutes. Send test requests first.")', '''        if not evidence:
            raise HTTPException(404, "No order telemetry in the last 30 minutes. Send test requests first.")
        try:
            failure_count = observed_http_500_count(evidence)
        except ValueError as error:
            raise HTTPException(503, str(error)) from error
        if failure_count == 0:
            investigation = {
                "hypothesis": "Root cause undetermined. No HTTP 500 responses were observed in this window [M1].",
                "next_check": "Check telemetry for a window that overlaps the reported failure.",
                "metrics": {"latency_seconds": 0.0},
                "evidence": evidence,
                "evidence_source": "local order test service",
                "model_used": False,
                "citation_validation": validate_citations("", {
                    "hypothesis": "No observed failure [M1]",
                    "next_check": "",
                    "evidence": evidence,
                }),
            }
            save_investigation(incident_id, scenario, investigation)
            return investigation''')
    backend = replace_once(backend, '    prompt = f"""\n    Analyze this incident report.', '''    if is_local:
        citation_instruction = (
            "Cite [M1] and at least one supplied failure log in hypothesis. "
            "An unset environment variable is absent. Describe that as unset or missing."
        )

    prompt = f"""
    Analyze this incident report.''')
    backend = replace_once(backend, '    save_investigation(incident_id, scenario, investigation)\n    return investigation', '''    if is_local:
        validate_failure_hypothesis(investigation)
    save_investigation(incident_id, scenario, investigation)
    return investigation''')
    app = replace_once(app, 'def show_citation_validation(result):\n', '''def show_citation_validation(result):
    if result.get("model_used") is False:
        st.caption("Based on request counts. Ollama was skipped.")
        return
    if result.get("grounding_review"):
        st.warning("Diagnosis needs review. " + result["grounding_review"])
''')
    app = replace_once(app, '    elif validation and validation["status"] == "pass":', '    elif validation and validation["status"] == "pass" and not result.get("grounding_review"):')
    for value in ("analysis", "saved"):
        label = '"Model latency:",\n' + (" " * (20 if value == "analysis" else 24))
        old = label + f'f\'{{{value}["metrics"]["latency_seconds"]:.2f}} seconds\','
        app = replace_once(app, old, label + f'f\'{{{value}["metrics"]["latency_seconds"]:.2f}} seconds\'\n' + (" " * (20 if value == "analysis" else 24)) + f'if {value}.get("model_used", True) else "Not run",')
    for path, source in ((backend_path, backend), (app_path, app)):
        compile(source, str(path), "exec")
    for path, source in ((backend_path, backend), (app_path, app)):
        path.with_suffix(".py.before_guardrail").write_bytes(path.read_bytes())
        path.write_text(source, encoding="utf-8")
    print("Telemetry guardrail installed.")


if __name__ == "__main__":
    main()

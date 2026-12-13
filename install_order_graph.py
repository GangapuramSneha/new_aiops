"""Patch the original project after the telemetry JSON schema update."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent


def replace(source, old, new):
    if source.count(old) != 1:
        raise SystemExit(f"Could not match installed code near: {old.splitlines()[0]}")
    return source.replace(old, new)


def main():
    backend_path = ROOT / "backend.py"
    app_path = ROOT / "app.py"
    backend = backend_path.read_text(encoding="utf-8-sig")
    app = app_path.read_text(encoding="utf-8-sig")
    if "from order_investigation_graph import run_order_graph" in backend:
        print("Order LangGraph integration already installed.")
        return
    if "telemetry_response_schema" not in backend:
        raise SystemExit("Install the telemetry JSON schema update first.")
    from order_investigation_graph import run_order_graph

    backend = replace(backend, "SCENARIO as LOCAL_TELEMETRY, read_order_evidence",
                      "SCENARIO as LOCAL_TELEMETRY")
    start = backend.index("    if is_local:\n        try:\n            evidence = read_order_evidence()")
    end = backend.index('        if not evidence:', start)
    backend = backend[:start] + '''    if is_local:
        from order_investigation_graph import run_order_graph

        try:
            return run_order_graph(
                lambda evidence: generate_investigation(incident, scenario, evidence, True),
                lambda result, data: validate_investigation(scenario, result, data, True),
                lambda result: save_investigation(incident_id, scenario, result),
            )
        except HTTPException:
            raise
        except (OSError, RuntimeError, ValueError, KeyError, TypeError, ExceptionGroup) as error:
            raise HTTPException(503, "Order MCP workflow failed. Check the backend log.") from error

    investigation, data = generate_investigation(
        incident, scenario, service_evidence.get(scenario, []), False
    )
    validate_investigation(scenario, investigation, data, False)
    save_investigation(incident_id, scenario, investigation)
    return investigation


def generate_investigation(incident, scenario, evidence, is_local):
    if is_local:
'''+backend[end:]
    backend = replace(backend, '''            save_investigation(incident_id, scenario, investigation)
            return investigation
    else:
        evidence = service_evidence.get(scenario, [])
    evidence_source = "local order test service" if is_local else "simulated telemetry"''',
    '''            return investigation, None

    evidence_source = "local order test service via MCP" if is_local else "simulated telemetry"''')
    backend = replace(backend, '''    investigation["citation_validation"] = validate_citations(scenario, investigation)
    if is_local:
        apply_structured_citations(investigation, data.get("evidence_ids"))
    save_investigation(incident_id, scenario, investigation)
    return investigation''',
    '''    return investigation, data


def validate_investigation(scenario, investigation, data, is_local):
    if data is None:
        return
    investigation["citation_validation"] = validate_citations(scenario, investigation)
    if is_local:
        apply_structured_citations(investigation, data.get("evidence_ids"))''')
    app = replace(app, 'def show_citation_validation(result):\n', '''def show_citation_validation(result):
    trace = result.get("workflow_trace")
    if trace:
        st.caption(f'{trace["engine"]} · MCP tool: {trace["tool"]} · Window end: {trace["window_end_utc"]}')
''')
    for path, source in ((backend_path, backend), (app_path, app)):
        compile(source, str(path), "exec")
    for path, source in ((backend_path, backend), (app_path, app)):
        path.with_suffix(".py.before_order_graph").write_bytes(path.read_bytes())
        path.write_text(source, encoding="utf-8")
    print("Order LangGraph integration installed.")


if __name__ == "__main__":
    main()

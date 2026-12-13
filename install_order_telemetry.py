"""Apply the telemetry integration to the existing auth-workflow files."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent


def replace_once(source, old, new):
    if source.count(old) != 1:
        raise SystemExit(f"Could not match the existing code near: {old.splitlines()[0]}")
    return source.replace(old, new)


def main():
    backend_path = ROOT / "backend.py"
    app_path = ROOT / "app.py"
    backend = backend_path.read_text(encoding="utf-8-sig")
    app = app_path.read_text(encoding="utf-8-sig")
    if "from order_telemetry import" in backend and "from order_telemetry import" in app:
        print("Telemetry integration is already installed.")
        return

    backend = "from order_telemetry import SCENARIO as LOCAL_TELEMETRY, read_order_evidence\n" + backend
    backend = replace_once(backend, "    if scenario and scenario not in service_evidence:", """    is_local = scenario == LOCAL_TELEMETRY and incident["service"] == "order-service"
    if scenario and scenario not in service_evidence and not is_local:""")
    backend = replace_once(backend, "    evidence = service_evidence.get(scenario, [])", """    if is_local:
        try:
            evidence = read_order_evidence()
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise HTTPException(503, "Local order telemetry could not be read.") from error
        if not evidence:
            raise HTTPException(404, "No order telemetry in the last 30 minutes. Send test requests first.")
    else:
        evidence = service_evidence.get(scenario, [])
    evidence_source = "local order test service" if is_local else "simulated telemetry"
    if not evidence:
        evidence_source = "incident report only" """.rstrip())
    backend = replace_once(backend, "    Simulated telemetry:", "    Evidence source: {evidence_source}")
    backend = replace_once(backend, '        "evidence": evidence,','        "evidence": evidence,\n        "evidence_source": evidence_source,')
    app = "from order_telemetry import LABEL as LOCAL_TELEMETRY_LABEL, SCENARIO as LOCAL_TELEMETRY\n" + app
    app = replace_once(app, '                    "missing_config": "Simulated: missing configuration",',
        '                    "missing_config": "Simulated: missing configuration",\n'
        '                    LOCAL_TELEMETRY: LOCAL_TELEMETRY_LABEL,')
    heading = 'st.caption("Supporting evidence · simulated telemetry")'
    for result in ("analysis", "saved"):
        old = heading + f'\n                    for item in {result}["evidence"]:'
        if old not in app:
            old = heading + f'\n                        for item in {result}["evidence"]:'
        app = replace_once(app, old, old.replace(heading,
            f'st.caption(f\'Supporting evidence · {{{result}.get("evidence_source", "simulated telemetry")}}\')'))
    for path, source in ((backend_path, backend), (app_path, app)):
        compile(source, str(path), "exec")
    for path, source in ((backend_path, backend), (app_path, app)):
        path.with_suffix(".py.before_telemetry").write_bytes(path.read_bytes())
        path.write_text(source, encoding="utf-8")
    print("Telemetry integration installed. Original files saved with .before_telemetry suffix.")


if __name__ == "__main__":
    main()

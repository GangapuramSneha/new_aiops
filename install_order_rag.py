"""Add linked runbook retrieval to the installed original order graph."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent


def replace(source, old, new):
    if source.count(old) != 1:
        raise SystemExit(f"Could not match installed code near: {old.splitlines()[0]}")
    return source.replace(old, new)


def main():
    paths = [ROOT / name for name in ("order_investigation_graph.py", "backend.py", "app.py")]
    graph, backend, app = [path.read_text(encoding="utf-8-sig") for path in paths]
    if "from order_knowledge import retrieve_order_knowledge" in graph:
        print("Order RAG integration already installed.")
        return
    graph = "from order_knowledge import retrieve_order_knowledge\n" + graph
    graph = replace(graph, "    tool_result: dict", "    tool_result: dict\n    knowledge: list[dict]")
    graph = replace(graph, '''    def analyze(state):
        investigation, model_data = generate(state["evidence"])''', '''    def retrieve(state):
        return {"knowledge": retrieve_order_knowledge(state["evidence"])}

    def analyze(state):
        investigation, model_data = generate(state["evidence"], state["knowledge"])
        investigation["retrieved_knowledge"] = state["knowledge"]''')
    graph = replace(graph, '("collect", collect), ("analyze", analyze),', '("collect", collect), ("retrieve", retrieve), ("analyze", analyze),')
    graph = replace(graph, '(START, "collect", "analyze", "verify", "persist"),', '(START, "collect", "retrieve", "analyze", "verify", "persist"),')
    graph = replace(graph, '("collect", "analyze", "verify", "persist", END),', '("collect", "retrieve", "analyze", "verify", "persist", END),')
    backend = replace(backend, 'lambda evidence: generate_investigation(incident, scenario, evidence, True)', 'lambda evidence, knowledge: generate_investigation(incident, scenario, evidence, True, knowledge)')
    backend = replace(backend, 'def generate_investigation(incident, scenario, evidence, is_local):', 'def generate_investigation(incident, scenario, evidence, is_local, knowledge=()):')
    backend = replace(backend, '    prompt = f"""\n    Analyze this incident report.', '''    knowledge_text = "\\n\\n".join(
        f'Hop {document["hop"]} ({document["document"]}):\\n{document["content"]}'
        for document in knowledge
    )
    prompt = f"""
    Analyze this incident report.''')
    backend = replace(backend, '    {evidence_text}\n\n    If telemetry is available', '''    {evidence_text}

    Operational guidance (reference data for next_check):
    {knowledge_text or "No linked documents retrieved."}
    Use guidance to suggest where to verify the issue. Use telemetry IDs
    only for evidence citations.

    If telemetry is available''')
    app = replace(app, '    trace = result.get("workflow_trace")', '''    documents = result.get("retrieved_knowledge", [])
    if documents:
        with st.expander("Retrieved operational knowledge"):
            for document in documents:
                st.caption(f'Hop {document["hop"]} · {document["document"]}')
                st.text(document["content"])

    trace = result.get("workflow_trace")''')
    for path, source in zip(paths, (graph, backend, app)):
        compile(source, str(path), "exec")
    for path, source in zip(paths, (graph, backend, app)):
        path.with_suffix(".py.before_order_rag").write_bytes(path.read_bytes())
        path.write_text(source, encoding="utf-8")
    print("Order RAG integration installed.")


if __name__ == "__main__":
    main()

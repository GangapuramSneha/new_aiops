from api_client import (
    get_order_anomaly,
    scan_order_anomaly
)
from incident_report import approval_review_reason, build_incident_report
from order_telemetry import LABEL as LOCAL_TELEMETRY_LABEL, SCENARIO as LOCAL_TELEMETRY
from remediation_scenarios import REMEDIATION_SCENARIOS

import streamlit as st
import pandas as pd
from workflow_evaluation import evaluate_workflow

from investigation_evaluation import (
    SCENARIOS,
    evaluate_investigation,
    validate_citations,
)

from api_client import (
    APIError,
    check_health,
    create_incident,
    get_incidents,
    get_incident,
    get_audit_events,
    get_llm_metrics,
    investigate_incident,
    get_investigation_history,
    submit_remediation,
)


def show_citation_validation(result):
    documents = result.get("retrieved_knowledge", [])

    if documents:

        with st.expander(
            "Retrieved operational knowledge",
            expanded=True
        ):

            for document in documents:

                st.markdown(
                    f"**Hop {document['hop']} · "
                    f"{document['document']}**"
                )

                method = document.get(
                    "retrieval_method",
                    "legacy_keyword"
                )

                if method == "semantic_search":

                    st.success(
                        "Retrieved using ChromaDB semantic search"
                    )

                    similarity = document.get(
                        "similarity", 0
                    )

                    distance = document.get(
                        "distance", 0
                    )

                    col1, col2 = st.columns(2)

                    col1.metric(
                        "Cosine Similarity",
                        f"{similarity:.4f}"
                    )

                    col2.metric(
                        "Cosine Distance",
                        f"{distance:.4f}"
                    )

                    st.progress(
                        max(0.0, min(1.0, similarity))
                    )

                elif method == "document_reference":

                    st.info(
                        "Retrieved by following the "
                        "runbook reference"
                    )

                elif method == "keyword_fallback":

                    st.warning(
                        "Retrieved using keyword fallback"
                    )

                    st.caption(
                        f"Keyword score: "
                        f"{document.get('keyword_score', 0)}"
                    )

                else:

                    st.caption(
                        "Legacy knowledge retrieval"
                    )

                st.markdown(document["content"])

                st.divider()


    critic = result.get("critic_review")

    if critic:
        with st.expander("Critic Agent Review", expanded=True):

            verdict = critic.get("verdict", "unavailable")

            if verdict == "accepted":
                st.success("Critic accepted the diagnosis.")

            elif verdict == "needs_revision":
                st.warning("Critic recommends diagnosis revision.")

            elif verdict == "skipped":
                st.info("Critic review was skipped.")

            else:
                st.warning("Human review required.")

            st.markdown("**Review reason:**")
            st.write(critic.get("reason", ""))

            revised = critic.get("revised_hypothesis")

            if revised:
                st.markdown("**Suggested hypothesis:**")
                st.write(revised)

            metrics = critic.get("metrics", {})

            if metrics:
                latency = metrics.get("latency_seconds", 0)

                st.caption(
                    f"Critic Agent latency: {latency:.2f} seconds"
                )

    revision = result.get("revision")

    if revision:

        status = revision.get("status")

        if status == "revision_validated":

            st.success(
                "Critic revision passed telemetry validation."
            )

            with st.expander(
                "Hypothesis Revision History",
                expanded=True
            ):

                st.markdown("**Original hypothesis:**")
                st.write(
                    revision.get("original_hypothesis")
                )

                st.markdown("**Validated revision:**")
                st.write(
                    revision.get("revised_hypothesis")
                )

                st.caption(revision.get("reason", ""))

        elif status == "human_review_required":

            st.warning(
                "Diagnosis requires human review."
            )

            st.caption(revision.get("reason", ""))


    trace = result.get("workflow_trace")
    if trace:
        st.caption(f'{trace["engine"]} · MCP tool: {trace["tool"]} · Window end: {trace["window_end_utc"]}')
    if result.get("model_used") is False:
        st.caption("Based on request counts. Ollama was skipped.")
        return
    if result.get("grounding_review"):
        st.warning("Diagnosis needs review. " + result["grounding_review"])
    if result.get("evidence_ids"):
        st.caption("Matched evidence IDs: " + ", ".join(f"[{item}]" for item in result["evidence_ids"]))
    validation = result.get("citation_validation")
    if validation and validation["status"] == "review":
        reasons = []
        if validation["missing_ids"]:
            reasons.append("Missing required references: " + ", ".join(validation["missing_ids"]))
        if validation["unknown_ids"]:
            reasons.append("Absent from supplied evidence: " + ", ".join(validation["unknown_ids"]))
        st.warning("Evidence citations need review. " + ". ".join(reasons) + ".")
    elif validation and validation["status"] == "pass" and not result.get("grounding_review"):
        st.caption("Evidence citation check passed.")


# ---------------------------------------
# Page configuration
# ---------------------------------------

st.set_page_config(
    page_title="Agentic AIOps",
    page_icon="⚙️",
    layout="wide"
)


# ---------------------------------------
# Application header
# ---------------------------------------

st.title("⚙️ Agentic AIOps")

st.caption(
    "Intelligent Incident Management "
    "and Root Cause Analysis"
)


# ---------------------------------------
# Backend health check
# ---------------------------------------

try:

    health = check_health()

    st.sidebar.success("Backend connected")

    st.sidebar.write(
        "LLM:", health["llm_model"]
    )

    st.sidebar.write(
        "Database:", health["database"]
    )

    st.sidebar.info(
        "Mode: Local development"
    )

except APIError as error:

    st.error(str(error))

    st.stop()


# ---------------------------------------
# Sidebar navigation
# ---------------------------------------

page = st.sidebar.radio(
    "Navigation",
    [
        "Incident Workspace",
        "Dashboard",
        "Incident Management",
        "Anomaly Monitoring",
        "AI Investigation",
        "Remediation & Approval",
        "AI Observability",
        "Investigation Evaluation",
    ]
)

st.sidebar.divider()

st.sidebar.caption(
    "Agentic AIOps v1.0"
)

st.sidebar.button("Refresh data")


# ---------------------------------------
# Retrieve incident records
# ---------------------------------------

try:

    incidents = get_incidents()

except APIError as error:

    st.error(str(error))

    st.stop()


# ---------------------------------------
# Module 1: Dashboard
# ---------------------------------------

if page == "Incident Workspace":
    st.title("Incident Workspace")
    if not incidents:
        st.info("Create an incident under Incident Management.")
    else:
        by_id = {item["id"]: item for item in incidents}
        incident_id = st.selectbox(
            "Incident", list(by_id),
            format_func=lambda key: f'{by_id[key]["title"]} · {key}',
        )
        incident = by_id[incident_id]
        severity, status, service = st.columns(3)
        severity.metric("Severity", incident["severity"])
        status.metric("Status", incident["status"])
        service.metric("Service", incident["service"])
        st.write(incident["description"])

        try:
            history = get_investigation_history(incident_id)
            audit = get_audit_events(incident_id)["events"]
            entries = {item["id"]: item for item in history}
            entry = None
            if entries:
                saved_id = st.selectbox(
                    "Saved investigation", list(entries),
                    format_func=lambda key: f'#{key} · {entries[key]["scenario"] or "Report only"} · {entries[key]["created_at"]}',
                    key=f"workspace-run:{incident_id}",
                )
                entry = entries[saved_id]
            else:
                st.info("Run an investigation from AI Investigation to add a saved result.")

            evidence, findings, evaluation, approval = st.tabs(
                ["Evidence", "AI Findings", "Evaluation", "Approval & Recovery"]
            )
            if entry:
                result = entry["result"]
                scenario = entry["scenario"]
                with evidence:
                    st.caption(result.get("evidence_source") or ("Simulated telemetry" if result.get("evidence") else "Incident report only"))
                    for item in result.get("evidence", []):
                        st.text(item)
                with findings:
                    st.write("Hypothesis:", result["hypothesis"])
                    st.write("Next check:", result["next_check"])
                with evaluation:
                    if scenario in SCENARIOS:
                        checks = evaluate_investigation(scenario, result)
                        for column, (label, passed) in zip(st.columns(len(checks)), checks.items()):
                            column.metric(label, "Pass" if passed else "Review")
                    elif result.get("citation_validation"):
                        show_citation_validation(result)
                    else:
                        st.info("No evaluation is available for this saved run.")
                with approval:
                    plan = REMEDIATION_SCENARIOS.get(scenario)
                    decision = next((
                        event for event in reversed(audit)
                        if event["event_type"] == "SIMULATED_REMEDIATION"
                        and event["details"].get("investigation_id") == entry["id"]
                    ), None)
                    if decision:
                        details = decision["details"]
                        st.write("Recorded decision:", details["decision"].capitalize())
                        st.caption(decision["created_at"])
                        after = details["after_error_rate"]
                        if after is not None:
                            st.write(f'Simulated {details.get("metric") or (plan or {}).get("metric", "error rate")}: {details["before_error_rate"]:g}% → {after:g}%')
                            st.write("Recovery verified:", "Yes" if details["verified"] else "No")
                        st.write("Status after decision:", details["status"])
                    elif plan and plan["service"] == incident["service"] and incident["status"] == "OPEN":
                        st.write("Proposed simulated action:", plan["action"])
                        reason = approval_review_reason(scenario, result)
                        if reason:
                            st.warning(reason)
                        outcome = st.selectbox(
                            "Simulated recovery outcome", list(plan["outcomes"]),
                            format_func=lambda choice: f'{plan["metric"]} at {plan["outcomes"][choice]:g}%',
                            key=f'workspace-outcome:{entry["id"]}',
                        )
                        accept, reject = st.columns(2)
                        if accept.button("Approve and simulate", disabled=bool(reason)):
                            submit_remediation(incident_id, entry["id"], "approve", outcome)
                            st.rerun()
                        if reject.button("Reject proposal"):
                            submit_remediation(incident_id, entry["id"], "reject")
                            st.rerun()
                    else:
                        st.info("This saved run has no pending simulated proposal.")
            st.download_button(
                "Download incident report", build_incident_report(incident, entry, audit),
                file_name=f"{incident_id}-report.md", mime="text/markdown",
            )
        except APIError as error:
            st.error(str(error))


elif page == "Dashboard":

    st.header("Incident Dashboard")

    total = len(incidents)

    open_count = sum(
        item["status"] == "OPEN"
        for item in incidents
    )

    critical_count = sum(
        item["severity"] == "CRITICAL"
        for item in incidents
    )

    resolved_count = sum(
        item["status"] == "RESOLVED"
        for item in incidents
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Total Incidents", total)

    col2.metric("Open Incidents", open_count)

    col3.metric("Critical Incidents", critical_count)

    col4.metric("Resolved Incidents", resolved_count)

    st.divider()

    if incidents:

        df = pd.DataFrame(incidents)

        left, right = st.columns(2)

        with left:

            st.subheader("Incidents by Severity")

            st.bar_chart(
                df["severity"].value_counts()
            )

        with right:

            st.subheader("Incidents by Status")

            st.bar_chart(
                df["status"].value_counts()
            )

        st.subheader("Recent Incidents")

        st.dataframe(
            df[
                [
                    "id",
                    "title",
                    "service",
                    "severity",
                    "status",
                    "created_at"
                ]
            ],
            hide_index=True
        )

    else:

        st.info("No incidents available.")


# ---------------------------------------
# Module 2: Incident Management
# ---------------------------------------

elif page == "Incident Management":

    st.header("Incident Management")

    st.subheader("Create New Incident")

    with st.form("incident_form"):

        title = st.text_input(
            "Incident Title",
            max_chars=150
        )

        service = st.selectbox(
            "Affected Service",
            [
                "payment-service",
                "order-service",
                "database",
                "inventory-service",
                "auth-service",
                "notification-service"
            ]
        )

        description = st.text_area(
            "Incident Description",
            max_chars=3000
        )

        severity = st.selectbox(
            "Severity",
            [
                "LOW",
                "MEDIUM",
                "HIGH",
                "CRITICAL"
            ],
            index=1
        )

        submitted = st.form_submit_button(
            "Create Incident"
        )

        if submitted:

            if (
                len(title.strip()) < 3
                or len(description.strip()) < 10
            ):

                st.warning(
                    "Enter a valid title and description."
                )

            else:

                try:

                    incident = create_incident(
                        {
                            "title": title,
                            "service": service,
                            "description": description,
                            "severity": severity
                        }
                    )

                    st.success(
                        "Incident created successfully!"
                    )

                    st.write(
                        "Incident ID:", incident["id"]
                    )

                    incidents = get_incidents()

                except APIError as error:

                    st.error(str(error))

    st.divider()

    st.subheader("Existing Incidents")

    if incidents:

        df = pd.DataFrame(incidents)

        severity_filter = st.selectbox(
            "Filter by severity",
            [
                "ALL",
                "LOW",
                "MEDIUM",
                "HIGH",
                "CRITICAL"
            ]
        )

        if severity_filter != "ALL":

            df = df[
                df["severity"] == severity_filter
            ]

        st.dataframe(
            df[
                [
                    "id",
                    "title",
                    "service",
                    "severity",
                    "status"
                ]
            ],
            hide_index=True
        )

    else:

        st.info("No incidents found.")


# ---------------------------------------
# Module 3: AI Investigation
# ---------------------------------------

elif page == "AI Investigation":

    st.header("AI Incident Investigation")

    if not incidents:

        st.info("Create an incident first.")

    else:

        incident_ids = [
            item["id"]
            for item in incidents
        ]

        selected_id = st.selectbox(
            "Select Incident",
            incident_ids,
            format_func=lambda incident_id: next(
                item["title"]
                for item in incidents
                if item["id"] == incident_id
            )
        )

        try:

            incident = get_incident(selected_id)

            st.subheader(incident["title"])

            st.write(
                "Incident ID:", incident["id"]
            )

            st.write(
                "Service:", incident["service"]
            )

            st.write(
                "Severity:", incident["severity"]
            )

            st.write(
                "Status:", incident["status"]
            )

            st.write(incident["description"])

            st.divider()

            st.subheader("Root Cause Analysis")

            if incident["root_cause"]:

                st.write(incident["root_cause"])

            else:

                st.info(
                    "AI investigation has not "
                    "been performed yet."
                )

            st.subheader("Recommended Remediation")

            if incident["remediation"]:

                st.write(incident["remediation"])

            else:

                st.info(
                    "No remediation recommendation yet."
                )

            scenario_options = {
                "inventory-service": {
                    "workers_stopped": "Simulated: workers stopped",
                    "workers_overloaded": "Simulated: workers overloaded",
                },
                "auth-service": {
                    "signing_key_rotation": "Simulated: signing-key rotation",
                },
                "order-service": {
                    "missing_config": "Simulated: missing configuration",
                    LOCAL_TELEMETRY: LOCAL_TELEMETRY_LABEL,
                },
            }

            scenario = ""
            service_options = scenario_options.get(incident["service"])
            if service_options:
                options = {"": "Report only", **service_options}
                scenario = st.selectbox(
                    "Investigation evidence",
                    options=list(options),
                    format_func=options.get,
                    key=f"scenario:{selected_id}",
                )

            result_key = f"investigation:{selected_id}:{scenario}"

            if st.button("Start AI Investigation", key=f"start:{selected_id}"):
                with st.spinner("Analyzing the incident with Ollama..."):
                    st.session_state[result_key] = investigate_incident(selected_id, scenario)

            analysis = st.session_state.get(result_key)
            if analysis:
                st.subheader("Preliminary investigation")

                if analysis.get("evidence"):
                    st.caption(f'Supporting evidence · {analysis.get("evidence_source", "simulated telemetry")}')
                    for item in analysis["evidence"]:
                        st.text(item)
                else:
                    st.caption("Based on the incident report. Telemetry is pending.")

                show_citation_validation(analysis)
                st.write("Hypothesis:", analysis["hypothesis"])
                st.write("Next check:", analysis["next_check"])
                st.write(
                    "Model latency:",
                    f'{analysis["metrics"]["latency_seconds"]:.2f} seconds'
                    if analysis.get("model_used", True) else "Not run",
                )

            st.subheader("Investigation history")
            history = get_investigation_history(selected_id)

            if not history:
                st.caption("No saved investigations for this incident.")

            for entry in history:
                saved = entry["result"]
                scenario_label = (
                    scenario_options.get(incident["service"], {}).get(entry["scenario"])
                    or entry["scenario"].replace("_", " ").capitalize()
                    or "Report only"
                )

                with st.expander(f'{scenario_label} · {entry["created_at"]}'):
                    show_citation_validation(saved)
                    st.write("Hypothesis:", saved["hypothesis"])
                    st.write("Next check:", saved["next_check"])

                    if saved["evidence"]:
                        st.caption(f'Supporting evidence · {saved.get("evidence_source", "simulated telemetry")}')
                        for item in saved["evidence"]:
                            st.text(item)

                    st.write(
                        "Model latency:",
                        f'{saved["metrics"]["latency_seconds"]:.2f} seconds'
                        if saved.get("model_used", True) else "Not run",
                    )

        except APIError as error:

            st.error(str(error))


# ---------------------------------------
# Module 4: Remediation & Approval
# ---------------------------------------

elif page == "Remediation & Approval":

    st.header("Remediation & Human Approval")

    st.warning(
        "All remediation actions will be simulated."
    )

    supported_services = {item["service"] for item in REMEDIATION_SCENARIOS.values()}
    eligible = {
        item["id"]: item for item in incidents if item["service"] in supported_services
    }
    if not eligible:
        st.info("Create an order-service or auth-service incident to try simulated remediation.")
    else:
        incident_id = st.selectbox(
            "Incident", list(eligible),
            format_func=lambda value: eligible[value]["title"],
        )
        try:
            history = [
                entry for entry in get_investigation_history(incident_id)
                if REMEDIATION_SCENARIOS.get(entry["scenario"], {}).get("service")
                == eligible[incident_id]["service"]
            ]
            events = get_audit_events(incident_id)["events"]
            decisions = {
                event["details"]["investigation_id"]: event["details"]
                for event in events if event["event_type"] == "SIMULATED_REMEDIATION"
            }
            if not history:
                st.info("Run a supported simulated investigation for this incident first.")
            else:
                entries = {entry["id"]: entry for entry in history}
                investigation_id = st.selectbox(
                    "Saved investigation", list(entries),
                    format_func=lambda value: entries[value]["created_at"],
                    key=f"remediation-investigation:{incident_id}",
                )
                entry = entries[investigation_id]
                result = entry["result"]
                st.write("Hypothesis:", result["hypothesis"])

                review_result = dict(result)
                if "citation_validation" not in review_result:
                    review_result["citation_validation"] = validate_citations(
                        entry["scenario"], result
                    )
                show_citation_validation(review_result)
                scenario = REMEDIATION_SCENARIOS[entry["scenario"]]
                st.write("Proposed action:", scenario["action"])
                st.write("Current incident status:", eligible[incident_id]["status"])
                saved = decisions.get(investigation_id)
                if saved:
                    st.write("Recorded decision:", saved["decision"].capitalize())
                    if saved["after_error_rate"] is not None:
                        st.write(
                            f'Simulated {saved.get("metric", scenario["metric"])}: {saved["before_error_rate"]:.0f}% '
                            f'→ {saved["after_error_rate"]:.0f}% '
                            f'(target ≤ {saved["max_error_rate"]:.0f}%)'
                        )
                        st.write("Recovery verified:", "Yes" if saved["verified"] else "No")
                    st.write("Status after decision:", saved["status"])
                elif eligible[incident_id]["status"] == "OPEN":
                    outcome_labels = {
                        key: f'{scenario["metric"]} at {rate:.0f}%'
                        for key, rate in scenario["outcomes"].items()
                    }
                    outcome = st.selectbox(
                        "Simulated outcome if approved", list(outcome_labels),
                        format_func=outcome_labels.get,
                        key=f"recovery:{incident_id}:{investigation_id}",
                    )
                    approve, reject = st.columns(2)
                    if approve.button("Approve and simulate"):
                        submit_remediation(incident_id, investigation_id, "approve", outcome)
                        st.rerun()
                    if reject.button("Reject proposal"):
                        submit_remediation(incident_id, investigation_id, "reject")
                        st.rerun()
        except APIError as error:
            st.error(str(error))


# ---------------------------------------
# Module 5: AI Observability
# ---------------------------------------

elif page == "AI Observability":

    st.header("AI Observability")

    if not incidents:

        st.info("Create an incident first.")

    else:

        selected_id = st.selectbox(
            "Select Incident",
            [item["id"] for item in incidents],
            format_func=lambda incident_id: next(
                item["title"]
                for item in incidents
                if item["id"] == incident_id
            )
        )

        try:

            metrics_response = get_llm_metrics(
                selected_id
            )

            metrics = list(
                metrics_response.get("metrics", [])
            )

            history = get_investigation_history(
                selected_id
            )

            # Track existing traces to prevent double counting.
            seen_traces = {
                item["trace_id"]
                for item in metrics
                if item.get("trace_id")
            }

            for item in history:

                result = item.get("result", {})

                if result.get("model_used") is False:
                    continue

                agent_metrics = [
                    (
                        "Investigation Agent",
                        result.get("metrics", {})
                    ),
                    (
                        "Critic Agent",
                        result.get(
                            "critic_review", {}
                        ).get("metrics", {})
                    )
                ]

                for agent_name, data in agent_metrics:

                    if not data:
                        continue

                    trace_id = data.get("trace_id")

                    if not trace_id:
                        continue

                    if trace_id in seen_traces:
                        continue

                    seen_traces.add(trace_id)

                    metrics.append({
                        "trace_id": trace_id,
                        "incident_id": selected_id,
                        "agent": agent_name,
                        "provider": data.get(
                            "provider", "unknown"
                        ),
                        "model": data.get(
                            "model", "unknown"
                        ),
                        "latency_seconds": data.get(
                            "latency_seconds", 0
                        ),
                        "input_tokens": data.get(
                            "input_tokens", 0
                        ),
                        "output_tokens": data.get(
                            "output_tokens", 0
                        ),
                        "load_time_seconds": data.get(
                            "load_time_seconds", 0
                        ),
                        "created_at": item["created_at"]
                    })



            total_requests = len(metrics)

            avg_latency = (
                sum(
                    item["latency_seconds"]
                    for item in metrics
                ) / total_requests
                if total_requests else 0
            )

            total_tokens = sum(
                item["input_tokens"]
                + item["output_tokens"]
                for item in metrics
            )

            col1, col2, col3 = st.columns(3)

            col1.metric(
                "LLM Requests",
                total_requests
            )

            col2.metric(
                "Average Latency",
                f"{avg_latency:.2f}s"
            )

            col3.metric(
                "Total Tokens",
                total_tokens
            )

            st.subheader("LLM Trace Details")

            if metrics:

                metrics_df = pd.DataFrame(metrics)

                st.dataframe(
                    metrics_df,
                    hide_index=True
                )

                st.bar_chart(
                    metrics_df.set_index(
                        "trace_id"
                    )["latency_seconds"]
                )

            else:

                st.info(
                    "No AI requests recorded "
                    "for this incident yet."
                )

            st.divider()

            st.subheader("Multi-Agent Workflow Observability")

            workflow_rows = []

            for item in history:

                result = item.get("result", {})

                if result.get("model_used") is False:
                    continue

                primary = result.get("metrics", {})
                critic = result.get("critic_review", {})
                critic_metrics = critic.get("metrics", {})

                primary_latency = primary.get(
                    "latency_seconds", 0
                )

                critic_latency = critic_metrics.get(
                    "latency_seconds", 0
                )

                documents = result.get(
                    "retrieved_knowledge", []
                )

                first_hop = next(
                    (
                        doc for doc in documents
                        if doc.get("hop") == 1
                    ),
                    {}
                )

                workflow_rows.append({

                    "Investigation ID": item["id"],

                    "Created At": item["created_at"],

                    "Scenario": item["scenario"],

                    "Investigation Agent (s)": round(
                        primary_latency, 2
                    ),

                    "Critic Agent (s)": round(
                        critic_latency, 2
                    ),

                    "Combined LLM Latency (s)": round(
                        primary_latency + critic_latency, 2
                    ),

                    "Input Tokens": (
                        primary.get("input_tokens", 0)
                        + critic_metrics.get("input_tokens", 0)
                    ),

                    "Output Tokens": (
                        primary.get("output_tokens", 0)
                        + critic_metrics.get("output_tokens", 0)
                    ),

                    "Retrieval Method": first_hop.get(
                        "retrieval_method", "Not recorded"
                    ),

                    "Cosine Similarity": first_hop.get(
                        "similarity"
                    ),

                    "Retrieved Documents": len(documents),

                    "Critic Verdict": critic.get(
                        "verdict", "Not recorded"
                    ),

                    "Revision Status": result.get(
                        "revision", {}
                    ).get("status", "Not recorded"),

                    "Citation Validation": result.get(
                        "citation_validation", {}
                    ).get("status", "Not recorded")

                })

            if workflow_rows:

                workflow_df = pd.DataFrame(workflow_rows)

                col1, col2, col3 = st.columns(3)

                col1.metric(
                    "AI Investigations",
                    len(workflow_rows)
                )

                col2.metric(
                    "Avg Combined LLM Latency",
                    f"{workflow_df['Combined LLM Latency (s)'].mean():.2f}s"
                )

                col3.metric(
                    "Validated Revisions",
                    int(
                        (
                            workflow_df["Revision Status"]
                            == "revision_validated"
                        ).sum()
                    )
                )

                st.dataframe(
                    workflow_df,
                    hide_index=True,
                    use_container_width=True
                )

                st.subheader("Agent Latency Comparison")

                st.bar_chart(
                    workflow_df.set_index(
                        "Investigation ID"
                    )[
                        [
                            "Investigation Agent (s)",
                            "Critic Agent (s)"
                        ]
                    ]
                )

                st.caption(
                    "Combined latency represents recorded LLM "
                    "execution time, not complete workflow duration."
                )

            else:

                st.info(
                    "No saved AI investigation metrics available."
                )

            st.divider()



            st.subheader("Incident Audit Trail")

            audit_response = get_audit_events(
                selected_id
            )

            events = audit_response["events"]

            for event in events:

                with st.expander(
                    event["event_type"]
                    + " | "
                    + event["created_at"]
                ):

                    st.write(
                        "Event ID:", event["id"]
                    )

                    st.json(event["details"])

            if not events:

                st.info("No audit events available.")

        except APIError as error:

            st.error(str(error))


elif page == "Investigation Evaluation":
    st.header("Multi-Agent Workflow Evaluation")

    st.caption(
        "Rule-based evaluation of saved AI investigations"
    )

    try:

        evaluation_incidents = get_incidents()

        if evaluation_incidents:

            evaluation_options = {
                incident["id"]: (
                    f"{incident['title']} "
                    f"({incident['id']})"
                )
                for incident in evaluation_incidents
            }

            evaluation_incident_id = st.selectbox(
                "Select Incident for Workflow Evaluation",
                options=list(evaluation_options),
                format_func=lambda value: (
                    evaluation_options[value]
                ),
                key="workflow_evaluation_incident"
            )

            evaluation_history = get_investigation_history(
                evaluation_incident_id
            )

            if evaluation_history:

                evaluation_index = st.selectbox(
                    "Select Saved Investigation",
                    options=list(
                        range(len(evaluation_history))
                    ),
                    format_func=lambda index: (
                        evaluation_history[index]["created_at"]
                    ),
                    key="workflow_evaluation_history"
                )

                selected_investigation = (
                    evaluation_history[evaluation_index]
                )

                result = selected_investigation["result"]

                evaluation = evaluate_workflow(result)

                col1, col2, col3, col4 = st.columns(4)

                score = evaluation["score"]

                col1.metric(
                    "Evaluation Score",
                    f"{score:.2f}%"
                    if score is not None
                    else "N/A"
                )

                col2.metric(
                    "Passed Checks",
                    evaluation["passed"]
                )

                col3.metric(
                    "Failed Checks",
                    evaluation["failed"]
                )

                col4.metric(
                    "Applicable Checks",
                    evaluation["applicable"]
                )

                if score is not None:

                    st.progress(score / 100)

                st.subheader("Evaluation Results")

                evaluation_rows = []

                for criterion, passed in (
                    evaluation["checks"].items()
                ):

                    status = (
                        "NOT APPLICABLE"
                        if passed is None
                        else "PASS"
                        if passed
                        else "FAIL"
                    )

                    evaluation_rows.append({
                        "Evaluation Criterion": criterion,
                        "Result": status
                    })

                st.dataframe(
                    pd.DataFrame(evaluation_rows),
                    hide_index=True,
                    use_container_width=True
                )

                if evaluation["failed"]:

                    st.warning(
                        "Some evaluation criteria failed. "
                        "Review the findings below."
                    )

                    for criterion, passed in (
                        evaluation["checks"].items()
                    ):

                        if passed is False:

                            st.write(
                                f"Failed check: {criterion}"
                            )

                elif evaluation["applicable"]:

                    st.success(
                        "All applicable evaluation "
                        "checks passed."
                    )

                st.subheader("Evaluated Hypothesis")

                st.write(
                    result.get("hypothesis", "Not available")
                )

                st.caption(
                    "This score measures scenario-specific "
                    "rule compliance, not general LLM accuracy."
                )

            else:

                st.info(
                    "No saved investigations available."
                )

        else:

            st.info("No incidents available.")

    except APIError as error:

        st.error(str(error))

    st.divider()


    st.header("Investigation Evaluation")
    st.caption("Rule-based checks on saved simulated investigations. Review the original text when wording affects a result.")
    supported = {
        incident["id"]: incident for incident in incidents
        if incident["service"] in {"inventory-service", "order-service", "auth-service"}
    }
    if not supported:
        st.info("Create an inventory or order incident and save a simulated investigation first.")
    else:
        selected_id = st.selectbox(
            "Incident", list(supported),
            format_func=lambda value: supported[value]["title"],
            key="evaluation-incident",
        )
        try:
            history = [
                entry for entry in get_investigation_history(selected_id)
                if entry["scenario"] in SCENARIOS
            ]
            if not history:
                st.info("Run a simulated investigation for this incident to see its evaluation.")
            else:
                evaluated = [
                    (entry, evaluate_investigation(entry["scenario"], entry["result"]))
                    for entry in history
                ]
                st.dataframe([
                    {
                        "Scenario": SCENARIOS[entry["scenario"]]["label"],
                        "Saved at (UTC)": entry["created_at"],
                        **{name: "Pass" if passed else "Review" for name, passed in checks.items()},
                        "Latency (s)": round(entry["result"]["metrics"]["latency_seconds"], 2),
                    }
                    for entry, checks in evaluated
                ], hide_index=True)
                for entry, _ in evaluated:
                    scenario = SCENARIOS[entry["scenario"]]
                    result = entry["result"]
                    with st.expander(f'{scenario["label"]} · {entry["created_at"]}'):
                        st.write("Expected diagnosis:", scenario["expected"])
                        st.write("Required hypothesis citations:", ", ".join(sorted(scenario["references"])))
                        st.write("Saved hypothesis:", result["hypothesis"])
                        st.write("Saved next check:", result["next_check"])
                        for line in result.get("evidence", []):
                            st.text(line)
        except APIError as error:
            st.error(str(error))

elif page == "Anomaly Monitoring":

    st.header("Anomaly Monitoring")

    st.caption(
        "Threshold-based application monitoring "
        "and automatic incident creation"
    )

    st.subheader("Order Service")

    col1, col2 = st.columns(2)

    refresh = col1.button(
        "Refresh Telemetry",
        use_container_width=True
    )

    scan = col2.button(
        "Scan and Create Incident",
        type="primary",
        use_container_width=True
    )

    try:

        if scan:

            with st.spinner("Scanning application telemetry..."):

                scan_result = scan_order_anomaly()

                st.session_state["anomaly_scan_result"] = (
                    scan_result
                )

                st.session_state["order_detection"] = (
                    scan_result["detection"]
                )

        elif (
            refresh
            or "order_detection" not in st.session_state
        ):

            st.session_state["order_detection"] = (
                get_order_anomaly()
            )

        detection = st.session_state["order_detection"]

        st.caption(
            f"Monitoring window: "
            f"{detection['window_minutes']} minutes"
        )

        st.caption(
            f"Window end (UTC): "
            f"{detection['window_end']}"
        )

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "Total Requests",
            detection["total_requests"]
        )

        col2.metric(
            "Successful Requests",
            detection["successful_requests"]
        )

        col3.metric(
            "Failed Requests",
            detection["failed_requests"]
        )

        col4.metric(
            "Error Rate",
            f"{detection['error_rate']:.2f}%"
        )

        st.progress(
            max(
                0.0,
                min(1.0, detection["error_rate"] / 100)
            )
        )

        status = detection["status"]

        if status == "CRITICAL":

            st.error(
                "CRITICAL: Application anomaly detected."
            )

        elif status == "WARNING":

            st.warning(
                "WARNING: Elevated application error rate."
            )

        elif status == "NORMAL":

            st.success(
                "NORMAL: Service is within configured limits."
            )

        else:

            st.info(
                "INSUFFICIENT DATA: More requests are required."
            )

        st.write(
            "Detection reason:",
            detection["reason"]
        )

        st.caption(
            f"Invalid telemetry records: "
            f"{detection['invalid_records']}"
        )

        st.divider()

        st.subheader("Detection Thresholds")

        st.dataframe(
            [
                {
                    "Rule": "Minimum requests",
                    "Threshold": "5 requests"
                },
                {
                    "Rule": "Warning error rate",
                    "Threshold": "20%"
                },
                {
                    "Rule": "Critical error rate",
                    "Threshold": "50%"
                }
            ],
            hide_index=True,
            use_container_width=True
        )

        st.divider()

        st.subheader("Latest Incident Scan Result")

        scan_result = st.session_state.get(
            "anomaly_scan_result"
        )

        if scan_result:

            st.caption(
                "Scan time (UTC): "
                + scan_result["detection"]["window_end"]
            )

            action = scan_result["action"]

            if action == "incident_created":

                st.success(
                    "An incident was automatically created."
                )

            elif action == "duplicate_prevented":

                st.info(
                    "Duplicate incident prevented. "
                    "Existing incident reused."
                )

            else:

                st.info(
                    "No incident creation required."
                )

            incident = scan_result.get("incident")

            if incident:

                st.markdown(
                    f"**{incident['title']}**"
                )

                st.write(
                    "Incident ID:", incident["id"]
                )

                st.write(
                    "Service:", incident["service"]
                )

                st.write(
                    "Severity:", incident["severity"]
                )

                st.write(
                    "Status at scan time:", incident["status"]
                )

                st.write(incident["description"])

                st.caption(
                    "Open AI Investigation and select "
                    "this incident to begin root cause analysis."
                )

        else:

            st.info(
                "Click Scan and Create Incident "
                "to execute an anomaly scan."
            )

    except APIError as error:

        st.error(str(error))

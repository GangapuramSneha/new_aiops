from incident_report import approval_review_reason
from remediation_scenarios import REMEDIATION_SCENARIOS

import sqlite3
import json
import uuid
import re
from datetime import datetime, timezone
from contextlib import contextmanager
from config import DATABASE_PATH


def current_time():
    return datetime.now(timezone.utc).isoformat()


# ---------------------------------------
# Database connection
# ---------------------------------------

@contextmanager
def get_connection():

    connection = sqlite3.connect(
        str(DATABASE_PATH),
        timeout=10
    )

    connection.row_factory = sqlite3.Row

    connection.execute(
        "PRAGMA foreign_keys = ON"
    )

    try:

        yield connection

        connection.commit()

    except Exception:

        connection.rollback()
        raise

    finally:

        connection.close()


# ---------------------------------------
# Initialize database tables
# ---------------------------------------

def init_db():

    with get_connection() as connection:

        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS incidents (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                service TEXT NOT NULL,
                description TEXT NOT NULL,
                severity TEXT NOT NULL,
                status TEXT NOT NULL,
                root_cause TEXT,
                remediation TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS investigations (
                id INTEGER PRIMARY KEY,
                incident_id TEXT NOT NULL,
                scenario TEXT NOT NULL,
                result_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (incident_id) REFERENCES incidents(id)
            );

            CREATE TABLE IF NOT EXISTS audit_events (
                id TEXT PRIMARY KEY,
                incident_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                details TEXT NOT NULL,
                created_at TEXT NOT NULL,

                FOREIGN KEY (incident_id)
                REFERENCES incidents(id)
            );

            CREATE TABLE IF NOT EXISTS llm_metrics (
                trace_id TEXT PRIMARY KEY,
                incident_id TEXT NOT NULL,
                provider TEXT NOT NULL,
                model TEXT NOT NULL,
                latency_seconds REAL NOT NULL,
                input_tokens INTEGER NOT NULL,
                output_tokens INTEGER NOT NULL,
                load_time_seconds REAL NOT NULL,
                created_at TEXT NOT NULL,

                FOREIGN KEY (incident_id)
                REFERENCES incidents(id)
            );
            """
        )

    print("Database initialized successfully")


# ---------------------------------------
# Internal audit helper
# ---------------------------------------

def _insert_audit(
    connection,
    incident_id,
    event_type,
    details
):

    connection.execute(
        """
        INSERT INTO audit_events (
            id,
            incident_id,
            event_type,
            details,
            created_at
        )
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            str(uuid.uuid4()),
            incident_id,
            event_type,
            json.dumps(details),
            current_time()
        )
    )


# ---------------------------------------
# Create incident
# ---------------------------------------

def create_incident(
    title,
    service,
    description,
    severity
):

    incident_id = "INC-" + uuid.uuid4().hex.upper()

    now = current_time()

    with get_connection() as connection:

        connection.execute(
            """
            INSERT INTO incidents (
                id,
                title,
                service,
                description,
                severity,
                status,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                incident_id,
                title,
                service,
                description,
                severity,
                "OPEN",
                now,
                now
            )
        )

        _insert_audit(
            connection,
            incident_id,
            "INCIDENT_CREATED",
            {
                "service": service,
                "severity": severity,
                "status": "OPEN"
            }
        )

    return get_incident(incident_id)


# ---------------------------------------
# Retrieve all incidents
# ---------------------------------------

def list_incidents():

    with get_connection() as connection:

        rows = connection.execute(
            """
            SELECT * FROM incidents
            ORDER BY created_at DESC
            """
        ).fetchall()

        return [dict(row) for row in rows]


# ---------------------------------------
# Retrieve a specific incident
# ---------------------------------------

def get_incident(incident_id):

    with get_connection() as connection:

        row = connection.execute(
            """
            SELECT * FROM incidents
            WHERE id = ?
            """,
            (incident_id,)
        ).fetchone()

        return dict(row) if row else None


# ---------------------------------------
# Retrieve incident audit history
# ---------------------------------------

def get_audit_events(incident_id):

    with get_connection() as connection:

        rows = connection.execute(
            """
            SELECT * FROM audit_events
            WHERE incident_id = ?
            ORDER BY created_at ASC
            """,
            (incident_id,)
        ).fetchall()

        events = []

        for row in rows:

            event = dict(row)

            event["details"] = json.loads(
                event["details"]
            )

            events.append(event)

        return events


# ---------------------------------------
# Store LLM observability metrics
# ---------------------------------------

def save_llm_metrics(incident_id, metrics):

    with get_connection() as connection:

        connection.execute(
            """
            INSERT INTO llm_metrics (
                trace_id,
                incident_id,
                provider,
                model,
                latency_seconds,
                input_tokens,
                output_tokens,
                load_time_seconds,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                metrics["trace_id"],
                incident_id,
                metrics["provider"],
                metrics["model"],
                metrics["latency_seconds"],
                metrics["input_tokens"],
                metrics["output_tokens"],
                metrics["load_time_seconds"],
                current_time()
            )
        )


# ---------------------------------------
# Retrieve LLM metrics
# ---------------------------------------

def get_llm_metrics(incident_id):

    with get_connection() as connection:

        rows = connection.execute(
            """
            SELECT * FROM llm_metrics
            WHERE incident_id = ?
            ORDER BY created_at DESC
            """,
            (incident_id,)
        ).fetchall()

        return [dict(row) for row in rows]

def save_investigation(incident_id, scenario, result):
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO investigations (
                incident_id, scenario, result_json, created_at
            )
            VALUES (?, ?, ?, ?)
            """,
            (incident_id, scenario, json.dumps(result), current_time()),
        )


def list_investigations(incident_id):
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT id, scenario, result_json, created_at
            FROM investigations
            WHERE incident_id = ?
            ORDER BY id DESC
            """,
            (incident_id,),
        ).fetchall()

    return [
        {
            "id": row["id"],
            "scenario": row["scenario"],
            "created_at": row["created_at"],
            "result": json.loads(row["result_json"]),
        }
        for row in rows
    ]

def record_simulated_remediation(incident_id, investigation_id, decision, recovery):
    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        incident = connection.execute(
            """
            SELECT incidents.status, incidents.service, investigations.scenario, investigations.result_json
            FROM incidents JOIN investigations
                ON investigations.incident_id = incidents.id
            WHERE incidents.id = ? AND investigations.id = ?
            """,
            (incident_id, investigation_id),
        ).fetchone()
        if incident is None:
            raise LookupError("Eligible saved investigation not found")

        scenario = REMEDIATION_SCENARIOS.get(incident["scenario"])
        if not scenario or scenario["service"] != incident["service"]:
            raise LookupError("Eligible saved investigation not found")

        previous = connection.execute(
            """
            SELECT details FROM audit_events
            WHERE incident_id = ? AND event_type = 'SIMULATED_REMEDIATION'
                AND json_extract(details, '$.investigation_id') = ?
            """,
            (incident_id, investigation_id),
        ).fetchone()
        if previous is not None:
            details = json.loads(previous["details"])
            if (details["decision"], details["recovery"]) != (decision, recovery):
                raise ValueError("This investigation already has a recorded decision")
            return details

        if incident["status"] != "OPEN":
            raise ValueError("Only open incidents can receive a remediation decision")

        if decision == "approve":
            reason = approval_review_reason(
                incident["scenario"], json.loads(incident["result_json"])
            )
            if reason:
                raise ValueError(reason)

        before_rate = scenario["before"]

        if incident["scenario"] == "local_order_telemetry":

            investigation = json.loads(
                incident["result_json"]
            )

            summary = next(
                (
                    line for line in investigation.get("evidence", [])
                    if line.startswith("[M1]")
                ),
                ""
            )

            match = re.search(
                r"(\d+) HTTP 500 responses out of (\d+) order requests",
                summary
            )

            if not match:
                raise ValueError(
                    "Valid telemetry metrics are required."
                )

            failed, total = map(int, match.groups())

            if total <= 0 or failed < 0 or failed > total:
                raise ValueError(
                    "Invalid telemetry request counts."
                )

            before_rate = round(
                failed / total * 100,
                2
            )


        after = scenario["outcomes"].get(recovery)
        verified = after is not None and after <= scenario["threshold"]
        status = "RESOLVED" if verified else "OPEN"
        details = {
            "investigation_id": investigation_id,
            "action": scenario["action"],
            "metric": scenario["metric"],
            "decision": decision,
            "recovery": recovery,
            "simulated": True,
            "before_error_rate": before_rate,
            "after_error_rate": after,
            "max_error_rate": scenario["threshold"],
            "verified": verified,
            "status": status,
        }
        connection.execute(
            "UPDATE incidents SET status = ?, updated_at = ? WHERE id = ?",
            (status, current_time(), incident_id),
        )
        _insert_audit(connection, incident_id, "SIMULATED_REMEDIATION", details)
        return details

def create_anomaly_incident(detection):

    if not detection["anomaly_detected"]:

        return {
            "action": "no_incident_required",
            "incident": None
        }

    title = "Automatic anomaly: Order service high error rate"

    service = detection["service"]
    severity = detection["severity"]

    description = (
        "Automatically detected application anomaly. "
        f"Monitoring window: {detection['window_minutes']} minutes. "
        f"Total requests: {detection['total_requests']}. "
        f"Failed requests: {detection['failed_requests']}. "
        f"Error rate: {detection['error_rate']}%. "
        f"Detection status: {detection['status']}. "
        "Investigate application telemetry to identify "
        "the possible root cause."
    )

    with get_connection() as connection:

        # Prevent concurrent requests from creating duplicates.
        connection.execute("BEGIN IMMEDIATE")

        existing = connection.execute(
            """
            SELECT * FROM incidents
            WHERE service = ?
            AND title = ?
            AND status NOT IN (
                'RESOLVED', 'REJECTED', 'FAILED'
            )
            ORDER BY created_at DESC
            LIMIT 1
            """,
            (service, title)
        ).fetchone()

        if existing:

            return {
                "action": "duplicate_prevented",
                "incident": dict(existing)
            }

        incident_id = "INC-" + uuid.uuid4().hex.upper()

        now = current_time()

        connection.execute(
            """
            INSERT INTO incidents (
                id,
                title,
                service,
                description,
                severity,
                status,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                incident_id,
                title,
                service,
                description,
                severity,
                "OPEN",
                now,
                now
            )
        )

        _insert_audit(
            connection,
            incident_id,
            "INCIDENT_CREATED",
            {
                "source": "anomaly_detector",
                "service": service,
                "severity": severity,
                "status": "OPEN"
            }
        )

        _insert_audit(
            connection,
            incident_id,
            "ANOMALY_DETECTED",
            detection
        )

        incident = connection.execute(
            "SELECT * FROM incidents WHERE id = ?",
            (incident_id,)
        ).fetchone()

        return {
            "action": "incident_created",
            "incident": dict(incident)
        }
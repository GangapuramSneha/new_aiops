"""Continuous anomaly monitoring for Agentic AIOps."""

import time
from datetime import datetime

import requests


SCAN_URL = (
    "http://127.0.0.1:8000"
    "/monitoring/order/scan"
)

SCAN_INTERVAL = 30

def investigate_new_incident(incident_id):

    print("\nStarting automatic AI investigation...")
    print("Incident ID:", incident_id)

    url = (
        "http://127.0.0.1:8000"
        f"/incidents/{incident_id}/investigate"
    )

    response = requests.post(
        url,
        params={
            "scenario": "local_order_telemetry"
        },
        timeout=300
    )

    response.raise_for_status()

    result = response.json()

    print("Automatic AI investigation completed.")

    print(
        "Hypothesis:",
        result.get("hypothesis")
    )

    print(
        "Next check:",
        result.get("next_check")
    )

    print(
        "Citation validation:",
        result.get("citation_validation")
    )

    return result



def scan_once():

    response = requests.post(
        SCAN_URL,
        timeout=15
    )

    response.raise_for_status()

    result = response.json()

    detection = result["detection"]
    action = result["action"]

    timestamp = datetime.now().astimezone().isoformat(
        timespec="seconds"
    )

    print(f"\n[{timestamp}] Monitoring scan")

    print("Service:", detection["service"])
    print("Total requests:", detection["total_requests"])
    print("Failed requests:", detection["failed_requests"])
    print("Error rate:", detection["error_rate"], "%")
    print("Detection status:", detection["status"])
    print("Action:", action)

    incident = result.get("incident")

    if incident:

        print("Incident ID:", incident["id"])
        print("Incident severity:", incident["severity"])
        print("Incident status:", incident["status"])

    if action == "incident_created" and incident:

        try:

            investigate_new_incident(
                incident["id"]
            )

        except (
            requests.RequestException,
            ValueError,
            KeyError
        ) as error:

            print(
                "Automatic investigation failed:",
                error
            )

            print(
                "Incident remains available "
                "for manual investigation."
            )


    return result


def run_monitoring():

    print("=" * 60)
    print("AGENTIC AIOPS - CONTINUOUS MONITORING")
    print("=" * 60)

    print("Service: order-service")
    print("Scan interval:", SCAN_INTERVAL, "seconds")
    print("Press CTRL+C to stop monitoring.")

    try:

        while True:

            try:

                scan_once()

            except (
                requests.RequestException,
                ValueError,
                KeyError
            ) as error:

                print("Monitoring scan failed:", error)

            time.sleep(SCAN_INTERVAL)

    except KeyboardInterrupt:

        print("\nMonitoring stopped safely.")


if __name__ == "__main__":

    run_monitoring()
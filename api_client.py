
import os
import requests


BASE_URL = os.getenv(
    "BACKEND_URL",
    "http://127.0.0.1:8000"
).rstrip("/")


class APIError(RuntimeError):
    pass


def request_api(method, endpoint, data=None, *, timeout=15):

    url = BASE_URL + endpoint

    try:

        response = requests.request(
            method=method,
            url=url,
            json=data,
            timeout=timeout
        )

    except requests.exceptions.ConnectionError as error:

        raise APIError(
            "Unable to connect to FastAPI. "
            "Check whether the backend is running."
        ) from error

    except requests.exceptions.RequestException as error:

        raise APIError(str(error)) from error

    if not response.ok:

        raise APIError(
            f"HTTP {response.status_code}: "
            f"{response.text}"
        )

    try:

        return response.json()

    except ValueError as error:

        raise APIError(
            "Backend returned invalid JSON"
        ) from error


def check_health():

    return request_api(
        "GET",
        "/health"
    )


def create_incident(data):

    return request_api(
        "POST",
        "/incidents",
        data
    )


def get_incidents():

    return request_api(
        "GET",
        "/incidents"
    )


def get_incident(incident_id):

    return request_api(
        "GET",
        f"/incidents/{incident_id}"
    )


def get_audit_events(incident_id):

    return request_api(
        "GET",
        f"/incidents/{incident_id}/audit"
    )


def get_llm_metrics(incident_id):

    return request_api(
        "GET",
        f"/incidents/{incident_id}/metrics"
    )

def investigate_incident(incident_id, scenario=""):
    return request_api(
        "POST",
        f"/incidents/{incident_id}/investigate?scenario={scenario}",
        timeout=300,
    )


def get_investigation_history(incident_id):
    return request_api("GET", f"/incidents/{incident_id}/investigations")


def submit_remediation(incident_id, investigation_id, decision, recovery=None):
    endpoint = (
        f"/incidents/{incident_id}/investigations/{investigation_id}/remediation"
        f"?decision={decision}"
    )
    if recovery is not None:
        endpoint += f"&recovery={recovery}"
    return request_api("POST", endpoint)

def get_order_anomaly():

    return request_api(
        "GET",
        "/monitoring/order/anomaly"
    )


def scan_order_anomaly():

    return request_api(
        "POST",
        "/monitoring/order/scan"
    )
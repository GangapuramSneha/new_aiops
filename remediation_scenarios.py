"""Simulated actions and recovery metrics."""

REMEDIATION_SCENARIOS = {

    "missing_config": {
        "service": "order-service",
        "action": "Restore ORDER_RULES_REGION in the simulated v2.4 deployment",
        "metric": "HTTP 500 rate",
        "before": 38.0,
        "threshold": 2.0,
        "outcomes": {
            "healthy": 1.0,
            "still_failing": 24.0
        },
    },

    "signing_key_rotation": {
        "service": "auth-service",
        "action": "Refresh the simulated token verifier's public signing keys",
        "metric": "HTTP 401 rate",
        "before": 35.0,
        "threshold": 2.0,
        "outcomes": {
            "healthy": 1.0,
            "still_failing": 18.0
        },
    },

    "local_order_telemetry": {
        "service": "order-service",
        "action": "Restore the approved ORDER_RULES_REGION environment variable in a simulated deployment",
        "metric": "HTTP 500 rate",
        "before": None,
        "threshold": 2.0,
        "outcomes": {
            "healthy": 0.0,
            "still_failing": 50.0
        },
    },
}
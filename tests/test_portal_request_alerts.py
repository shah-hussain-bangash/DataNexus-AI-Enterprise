import unittest

from scripts.check_portal_request_alerts import evaluate


def row(successes, errors, fast, medium, slow):
    return {
        "requests": successes + errors,
        "status_classes": {"2xx": successes, "5xx": errors},
        "latency_bucket_counts": [fast, medium, slow],
    }


def snapshot(sequence, routes, instance="fixture"):
    return {
        "scope": "single_api_process_since_start",
        "process_instance_id": instance,
        "snapshot_sequence": sequence,
        "latency_upper_bounds_ms": [100, 250],
        "routes": routes,
    }


class PortalRequestAlertsTests(unittest.TestCase):
    def assess(self, before, after):
        return evaluate(before, after, min_requests=10, error_percent=10,
                        slow_percent=20, slow_over_ms=250)

    def test_uses_deltas_and_independent_thresholds(self):
        before = snapshot(1, {"/reports": row(80, 20, 80, 10, 10)})
        after = snapshot(2, {
            "/reports": row(89, 21, 83, 15, 12),
            "/health": row(10, 0, 10, 0, 0),
            "/sparse": row(0, 1, 0, 0, 1),
        })
        result = self.assess(before, after)
        self.assertEqual(result["status"], "alert")
        self.assertEqual(result["routes"]["/reports"], {
            "status": "alert", "requests": 10, "http_5xx": 1, "slow_requests": 2,
            "alerts": ["http_5xx_rate", "slow_request_rate"],
        })
        self.assertEqual(result["routes"]["/health"]["status"], "ok")
        self.assertEqual(result["routes"]["/sparse"]["status"], "insufficient_traffic")

    def test_rejects_restarts_out_of_order_and_inconsistent_counters(self):
        before = snapshot(2, {"/health": row(20, 0, 20, 0, 0)})
        invalid = [
            snapshot(3, {}, instance="restarted"),
            snapshot(1, {}),
            snapshot(3, {}),
            snapshot(3, {"/health": row(19, 1, 20, 0, 0)}),
            snapshot(3, {"/health": row(20, 0, 19, 0, 0)}),
        ]
        for after in invalid:
            with self.subTest(after=after), self.assertRaises(ValueError):
                self.assess(before, after)

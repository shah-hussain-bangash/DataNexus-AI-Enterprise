from importlib import util
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


@unittest.skipUnless(util.find_spec("fastapi") and util.find_spec("httpx"), "requires FastAPI and httpx")
class PortalRequestMetricsTests(unittest.TestCase):
    def test_admin_snapshot_uses_route_templates_and_excludes_scrapes(self):
        from fastapi.testclient import TestClient

        api = Path(__file__).resolve().parents[1] / "apps" / "api"
        with patch.object(sys, "path", [str(api), *sys.path]):
            spec = util.spec_from_file_location("request_metrics_test_main", api / "main.py")
            portal = util.module_from_spec(spec)
            spec.loader.exec_module(portal)
            from auth import require_user
            from request_metrics import METRICS_PATH

        @portal.app.get("/test-failure")
        def failure():
            raise RuntimeError("failure fixture")

        with patch.dict(os.environ, {"DATANEXUS_AUDIT_REQUIRED": "false"}), TestClient(
            portal.app, raise_server_exceptions=False
        ) as client:
            self.assertEqual(client.get(METRICS_PATH).status_code, 401)
            self.assertEqual(client.get("/health?value=private-query").status_code, 200)
            self.assertEqual(client.get("/private-unmatched-path").status_code, 404)
            self.assertEqual(client.get("/api/v1/mta/review-requests/private-request-id").status_code, 401)
            self.assertEqual(client.get("/test-failure").status_code, 500)
            user = {"username": "viewer_identity", "tenant_id": "demo", "role": "mta_reviewer"}
            portal.app.dependency_overrides[require_user] = lambda: user
            self.assertEqual(client.get(METRICS_PATH).status_code, 403)
            user["role"] = "admin"
            response = client.get(METRICS_PATH)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers["cache-control"], "no-store")
            for value in ("private-query", "private-unmatched-path", "private-request-id", "viewer_identity"):
                self.assertNotIn(value, response.text)
            routes = response.json()["routes"]
            self.assertEqual(routes["/health"]["status_classes"], {"2xx": 1})
            self.assertEqual(routes["__unmatched__"]["status_classes"], {"4xx": 1})
            self.assertEqual(routes["/test-failure"]["status_classes"], {"5xx": 1})
            self.assertEqual(routes["/api/v1/mta/review-requests/{request_id}"]["requests"], 1)
            self.assertNotIn(METRICS_PATH, routes)
            for route in routes.values():
                self.assertEqual(sum(route["latency_bucket_counts"]), route["requests"])
            later = client.get(METRICS_PATH).json()
            self.assertEqual(later["routes"], routes)
            self.assertEqual(later["process_instance_id"], response.json()["process_instance_id"])
            self.assertEqual(later["snapshot_sequence"], response.json()["snapshot_sequence"] + 1)

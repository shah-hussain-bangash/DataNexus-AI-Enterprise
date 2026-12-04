"""UI refresh contract: visual changes must preserve functional routes."""
import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
class PortalVisualRefreshTests(unittest.TestCase):
    def test_command_center_content_and_real_data_bindings(self):
        code = (ROOT / "apps/web/app/page.tsx").read_text(encoding="utf-8")
        self.assertIn("Aviation intelligence", code)
        for term in ("hero-radar-rings", "hero-satellite", "overview?.workspace?.tenant_id", "/api/portal/overview", "/api/portal/events", "signOut", "EventTable"):
            self.assertIn(term, code)
    def test_sign_in_form_remains_functional(self):
        code = (ROOT / "apps/web/app/sign-in/page.tsx").read_text(encoding="utf-8")
        for term in ("/api/auth/login", "onSubmit={submit}", "type={visible ? \"text\" : \"password\"}",
                     'htmlFor="entry-username"', 'htmlFor="entry-password"', 'role="alert"'):
            self.assertIn(term, code)

    def test_sign_in_has_local_artwork_and_all_eight_domains(self):
        page = (ROOT / "apps/web/app/sign-in/page.tsx").read_text(encoding="utf-8")
        asset = "images/datanexus-signin-flow.webp"
        self.assertIn(f'src="/{asset}"', page)
        self.assertTrue((ROOT / "apps/web/public" / asset).is_file())
        self.assertIn('alt="Data from transportation, cities, and power grids', page)
        for domain in ("Aviation", "Urban Mobility", "Weather & Climate", "Seismic Activity",
                       "Coastal Water Levels", "River & Watershed", "Dubai Property", "Energy Grid"):
            self.assertIn(domain, page)

    def test_approved_design_is_functional_and_image_led(self):
        page = (ROOT / "apps/web/app/page.tsx").read_text(encoding="utf-8")
        signin = (ROOT / "apps/web/app/sign-in/page.tsx").read_text(encoding="utf-8")
        css = (ROOT / "apps/web/app/globals.css").read_text(encoding="utf-8")
        auth_css = (ROOT / "apps/web/app/sign-in/sign-in.css").read_text(encoding="utf-8")
        for term in ("aviation-feature-strip", "aviation-feature-engine", "setPage(\"aviation\")", "setPage(\"pipelines\")", "/api/portal/overview"):
            self.assertIn(term, page)
        for term in ('onClick={() => void signIn("demo")}', "Launch live demo", "dn-entry-project-illustration"):
            self.assertIn(term, signin)
        self.assertIn(".aviation-feature-strip", css)
        self.assertIn(".dn-entry-demo", auth_css)

    def test_reference_design_sections_and_live_data_bindings(self):
        page = (ROOT / "apps/web/app/page.tsx").read_text(encoding="utf-8")
        css = (ROOT / "apps/web/app/globals.css").read_text(encoding="utf-8")
        for term in ("datanexus-gallery", "datanexus-pipeline-ribbon", "summary.total_events", "Not monitored", "Not operational"):
            self.assertIn(term, page)
        self.assertIn(".datanexus-gallery-panel", css)

    def test_refresh_responsive_styles(self):
        css = (ROOT / "apps/web/app/globals.css").read_text(encoding="utf-8")
        sign = (ROOT / "apps/web/app/sign-in/sign-in.css").read_text(encoding="utf-8")
        self.assertIn(".hero-radar-rings", css)
        self.assertIn(".hero-secondary", css)
        self.assertIn("@media(max-width:590px)", css)
        self.assertIn(".dn-entry-access", sign)
        self.assertIn("@media (max-width: 960px)", sign)
        self.assertIn("@media (max-width: 760px)", sign)
if __name__ == "__main__":
    unittest.main()

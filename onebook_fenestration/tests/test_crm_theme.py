import unittest
from types import SimpleNamespace

from onebook_fenestration.crm.theme import CRM_SIDEBAR_STYLE_ID, inject_crm_sidebar_theme


class FakeResponse:
	def __init__(
		self,
		body: str,
		status_code: int = 200,
		content_type: str = "text/html; charset=utf-8",
		direct_passthrough: bool = False,
		is_streamed: bool = False,
	):
		self._body = body
		self.status_code = status_code
		self.content_type = content_type
		self.direct_passthrough = direct_passthrough
		self.is_streamed = is_streamed

	def get_data(self, as_text: bool = False):
		return self._body if as_text else self._body.encode("utf-8")

	def set_data(self, data: str):
		self._body = data


class TestCrmSidebarTheme(unittest.TestCase):
	def test_injects_on_crm_routes_with_light_dark_and_banner_tokens(self):
		for path in ("/crm", "/crm/deals", "/crm/leads/CRM-LEAD-0001"):
			resp = FakeResponse("<html><head><title>CRM</title></head><body></body></html>")
			inject_crm_sidebar_theme(response=resp, request=SimpleNamespace(path=path))
			html = resp.get_data(as_text=True)
			self.assertIn(f'<style id="{CRM_SIDEBAR_STYLE_ID}">', html)
			# Light mode Plum tokens
			self.assertIn("--surface-sidebar: #5a3a50", html)
			self.assertIn("--outline-gray-1: #5a3a50", html)
			self.assertIn("--ink-gray-6: #e2cbd9", html)
			self.assertIn("--ink-gray-9: #ffffff", html)
			self.assertIn("--surface-elevation-3: #7a5270", html)
			self.assertIn("--ink-gray-8: #ffffff", html)
			self.assertIn("--surface-base: #66435b", html)
			self.assertIn("--surface-elevation-2: #704b65", html)
			# Dark mode Plum tokens
			self.assertIn("--surface-sidebar: #221620", html)
			self.assertIn("--outline-gray-1: #3a2536", html)
			self.assertIn("--ink-gray-6: #d0b6c8", html)
			self.assertIn("--ink-gray-9: #f8edf4", html)
			self.assertIn("--surface-elevation-3: #4b2f45", html)
			self.assertIn("--surface-base: #2f1e2b", html)
			self.assertIn("--ink-red-5: #fecaca", html)
			self.assertIn("[data-slot='sidebar-label'] hr", html)
			self.assertIn("border-top-color: var(--ink-gray-3) !important;", html)
			self.assertIn("--focus-outline-default:", html)
			self.assertIn("nav[data-slot='sidebar']", html)
			self.assertTrue(html.endswith("</head><body></body></html>"))

	def test_skips_idempotently_and_non_crm_non_html_or_streamed_responses(self):
		already = FakeResponse(f'<html><head><style id="{CRM_SIDEBAR_STYLE_ID}"></style></head><body></body></html>')
		inject_crm_sidebar_theme(response=already, request=SimpleNamespace(path="/crm/deals"))
		self.assertEqual(already.get_data(as_text=True).count(CRM_SIDEBAR_STYLE_ID), 1)

		for path, status, ctype, passthrough, streamed in (
			("/fenestration", 200, "text/html", False, False),
			("/app", 200, "text/html", False, False),
			("/crm-other", 200, "text/html", False, False),
			("/crm/deals", 302, "text/html", False, False),
			("/crm/deals", 200, "application/json", False, False),
			("/crm/deals", 200, "text/html", True, False),
			("/crm/deals", 200, "text/html", False, True),
		):
			raw = "<html><head></head><body></body></html>"
			resp = FakeResponse(
				raw,
				status_code=status,
				content_type=ctype,
				direct_passthrough=passthrough,
				is_streamed=streamed,
			)
			inject_crm_sidebar_theme(response=resp, request=SimpleNamespace(path=path))
			self.assertEqual(resp.get_data(as_text=True), raw)

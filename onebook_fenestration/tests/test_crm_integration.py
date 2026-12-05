"""Tests for onebook_fenestration's Frappe CRM extensions (Priority, sorting, Quick Filters, Deal quotation)."""

import json
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from onebook_fenestration.crm import doc_api, lead, quotation, scripts
from onebook_fenestration.setup import crm as crm_setup


class TestCRMIntegration(FrappeTestCase):
	def test_validate_lead_priority_sets_rank_and_rejects_missing_or_invalid(self):
		with patch.object(lead.frappe.db, "has_column", return_value=True):
			doc = frappe._dict(priority="High", flags={})
			lead.validate_lead_priority(doc)
			self.assertEqual(doc.priority, "High")
			self.assertEqual(doc.priority_rank, 1)

			doc_med = frappe._dict(priority=" Medium ", flags={})
			lead.validate_lead_priority(doc_med)
			self.assertEqual(doc_med.priority, "Medium")
			self.assertEqual(doc_med.priority_rank, 2)

			doc_low = frappe._dict(priority="Low", flags={})
			lead.validate_lead_priority(doc_low)
			self.assertEqual(doc_low.priority_rank, 3)

			with self.assertRaises(frappe.MandatoryError):
				lead.validate_lead_priority(frappe._dict(priority="", flags={}))

			with self.assertRaises(frappe.ValidationError):
				lead.validate_lead_priority(frappe._dict(priority="Urgent", flags={}))

			ignored = frappe._dict(priority="", flags={"ignore_mandatory": True})
			lead.validate_lead_priority(ignored)
			self.assertEqual(ignored.priority_rank, 4)

	def test_validate_deal_and_task_priority(self):
		with patch.object(lead.frappe.db, "has_column", return_value=True):
			deal_blank = frappe._dict(priority="")
			lead.validate_deal_priority(deal_blank)
			self.assertEqual(deal_blank.priority, "Medium")
			self.assertEqual(deal_blank.priority_rank, 2)

			deal_high = frappe._dict(priority="High")
			lead.validate_deal_priority(deal_high)
			self.assertEqual(deal_high.priority_rank, 1)

			with self.assertRaises(frappe.ValidationError):
				lead.validate_deal_priority(frappe._dict(priority="Critical"))

			task_low = frappe._dict(priority="Low")
			lead.sync_task_priority_rank(task_low)
			self.assertEqual(task_low.priority_rank, 3)

			task_empty = frappe._dict(priority="")
			lead.sync_task_priority_rank(task_empty)
			self.assertEqual(task_empty.priority_rank, 4)

	def test_normalize_order_by_translates_priority_semantically_across_doctypes(self):
		with patch.object(doc_api.frappe.db, "has_column", return_value=True):
			for dt in ("CRM Lead", "CRM Deal", "CRM Task"):
				self.assertEqual(
					doc_api.normalize_order_by(dt, ""),
					"priority_rank asc, modified desc",
				)
				self.assertEqual(
					doc_api.normalize_order_by(dt, "priority desc"),
					"priority_rank desc, modified desc",
				)
				self.assertEqual(
					doc_api.normalize_order_by(dt, "`priority` asc, creation desc"),
					"priority_rank asc, creation desc, modified desc",
				)
				self.assertEqual(
					doc_api.normalize_order_by(dt, "creation desc"),
					"creation desc",
				)

			self.assertEqual(
				doc_api.normalize_order_by("CRM Organization", ""),
				"modified desc",
			)
			self.assertEqual(
				doc_api.normalize_order_by("CRM Organization", "priority asc"),
				"priority asc",
			)

	def test_resolve_partner_type_precedence(self):
		deal = frappe._dict(fen_partner_type="Fabrication Partner")
		self.assertEqual(quotation.resolve_partner_type(deal), "Fabrication Partner")
		self.assertEqual(quotation.resolve_partner_type(deal, override="Own Client"), "Own Client")
		self.assertEqual(quotation.resolve_partner_type(frappe._dict()), "Dealer")

		deal_no_type = frappe._dict(name="DEAL-99")
		with (
			patch.object(quotation.frappe.db, "has_column", return_value=True),
			patch.object(quotation.frappe.db, "get_value", return_value="Own Client"),
		):
			self.assertEqual(
				quotation.resolve_partner_type(deal_no_type, customer="CUST-DEALER-DEFAULT"),
				"Own Client",
			)

	def test_crm_deal_form_script_uses_project_flow_not_direct_deal_quotation(self):
		self.assertFalse(hasattr(quotation, "create_quotation_from_deal"))
		self.assertFalse(hasattr(quotation, "get_deal_quotation_preview"))
		self.assertFalse(hasattr(quotation, "get_item_quotation_defaults"))
		self.assertNotIn("create_quotation_from_deal", scripts.DEAL_QUOTATION_FORM_SCRIPT)
		self.assertNotIn("get_deal_quotation_preview", scripts.DEAL_QUOTATION_FORM_SCRIPT)
		self.assertNotIn("get_item_quotation_defaults", scripts.DEAL_QUOTATION_FORM_SCRIPT)
		self.assertIn("Create New Project", scripts.DEAL_QUOTATION_FORM_SCRIPT)
		self.assertIn("/fenestration/projects?new=1&crm_deal=", scripts.DEAL_QUOTATION_FORM_SCRIPT)
		self.assertIn("get_deal_projects", scripts.DEAL_QUOTATION_FORM_SCRIPT)
		self.assertIn("get_deal_quotations", scripts.DEAL_QUOTATION_FORM_SCRIPT)
		self.assertIn("Open Designs", scripts.DEAL_QUOTATION_FORM_SCRIPT)
		self.assertIn("var(--surface-base", scripts.DEAL_QUOTATION_FORM_SCRIPT)
		self.assertIn("var(--surface-gray-10", scripts.DEAL_QUOTATION_FORM_SCRIPT)
		self.assertIn("makeArrowVNode", scripts.DEAL_QUOTATION_FORM_SCRIPT)
		self.assertIn("isDataTabHeading", scripts.DEAL_QUOTATION_FORM_SCRIPT)
		self.assertIn("window.__fenCurrentDealId = null", scripts.LIST_UI_ENHANCER_SCRIPT)
		self.assertIn("window.__fenCurrentDealId = null", scripts.LEAD_FORM_UI_SCRIPT)

	def test_deal_prefill_and_linked_quotations_without_crm_deal_id(self):
		self.assertEqual(quotation.get_deal_quotations(""), [])
		self.assertEqual(quotation.get_deal_projects(""), [])

	def test_get_deal_quotations_sanitizes_foreign_projects_and_fallback_columns(self):
		linked_projects = [
			{"name": "FP 1", "project_title": "Project One", "quotation": "QTN-1", "fen_partner_type": "Own Client"}
		]
		quote_rows = [
			{"name": "QTN-1", "fen_project": "FP-FOREIGN", "status": "Open", "grand_total": 1000, "rounded_total": 1000},
			{"name": "QTN-1", "fen_project": "FP-FOREIGN", "status": "Open", "grand_total": 1000, "rounded_total": 1000},
			{"name": "QTN-OTHER", "fen_project": "FP-FOREIGN", "status": "Draft", "grand_total": 500},
		]
		with (
			patch.object(quotation.frappe.db, "exists", return_value=True),
			patch.object(quotation.frappe, "has_permission", return_value=True),
			patch.object(quotation.frappe.db, "has_column", side_effect=lambda dt, col: not (dt == "Quotation" and col == "fen_project")),
			patch.object(quotation.frappe, "get_list", side_effect=[linked_projects, quote_rows]),
			patch("onebook_fenestration.fenestration.pipeline._aggregate_design_stats", return_value={"FP 1": {"design_count": 3, "window_qty": 9}}),
		):
			rows = quotation.get_deal_quotations("DEAL-1")
			self.assertEqual(len(rows), 1)
			self.assertEqual(rows[0]["name"], "QTN-1")
			self.assertEqual(rows[0]["fen_project"], "FP 1")
			self.assertEqual(rows[0]["url"], "/fenestration/projects/FP%201")
			self.assertEqual(rows[0]["design_count"], 3)

	def test_get_deal_project_prefill_defaults_to_own_client_and_sync_guards_missing_column(self):
		deal_row = frappe._dict(name="DEAL-7", organization="Acme Homes", lead_name="", status="Qualification", territory="West")
		with (
			patch.object(quotation.frappe.db, "exists", return_value=True),
			patch.object(quotation.frappe, "has_permission", return_value=True),
			patch.object(quotation.frappe.db, "has_column", return_value=False),
			patch.object(quotation.frappe.db, "get_value", return_value=deal_row),
			patch.object(quotation, "format_deal_address", return_value=""),
			patch.object(quotation, "resolve_customer_for_deal", return_value=None),
		):
			prefill = quotation.get_deal_project_prefill("DEAL-7")
			self.assertEqual(prefill["fen_partner_type"], "Own Client")
			self.assertEqual(prefill["project_title"], "Acme Homes")
			self.assertEqual(prefill["site_address"], "West")

		cust_doc = frappe._dict(name="CUST-1", crm_deal="DEAL-7")
		with (
			patch.object(quotation.frappe.db, "exists", return_value=True),
			patch.object(quotation.frappe.db, "has_column", return_value=False),
			patch.object(quotation.frappe.db, "get_value", return_value=frappe._dict(name="DEAL-7")),
			patch.object(quotation, "sync_customer_partner_type") as sync_cust,
			patch.object(quotation, "sync_projects_from_deal") as sync_proj,
		):
			quotation.sync_customer_partner_type_on_insert(cust_doc)
			sync_cust.assert_called_once()
			sync_proj.assert_called_once_with("DEAL-7", customer="CUST-1")

	def test_sync_crm_customizations_noops_safely_when_crm_not_installed(self):
		with patch.object(crm_setup.frappe.db, "exists", return_value=None):
			crm_setup.sync_crm_customizations()

	def test_lead_quick_entry_places_priority_in_organization_third_column_after_industry(self):
		layout = [
			{
				"name": "organization_section",
				"columns": [
					{"name": "col1", "fields": ["organization", "territory", "fen_partner_type"]},
					{"name": "col2", "fields": ["website", "annual_revenue", "company_description"]},
					{"name": "col3", "fields": ["no_of_employees", "industry", "linkedin"]},
				],
			},
			{
				"name": "lead_section",
				"columns": [
					{"name": "col4", "fields": ["status", "priority"]},
					{"name": "col5", "fields": ["lead_owner"]},
				],
			},
		]
		self.assertTrue(crm_setup._place_priority_in_lead_quick_entry(layout))
		self.assertEqual(
			layout[0]["columns"][2]["fields"],
			["no_of_employees", "industry", "priority", "linkedin"],
		)
		self.assertEqual(layout[1]["columns"][0]["fields"], ["status"])
		# Idempotent on repeated sync
		self.assertFalse(crm_setup._place_priority_in_lead_quick_entry(layout))

	def test_lead_and_deal_quick_entry_place_partner_type_and_priority_in_details(self):
		# Fresh CRM Lead-Quick Entry default (neither priority nor fen_partner_type yet)
		lead_layout = [
			{
				"name": "organization_section",
				"columns": [
					{"name": "col1", "fields": ["organization", "territory"]},
					{"name": "col2", "fields": ["website", "annual_revenue", "company_description"]},
					{"name": "col3", "fields": ["no_of_employees", "industry", "linkedin"]},
				],
			},
			{
				"name": "lead_section",
				"columns": [
					{"name": "col4", "fields": ["status"]},
					{"name": "col5", "fields": ["lead_owner"]},
				],
			},
		]
		self.assertTrue(crm_setup._place_priority_in_lead_quick_entry(lead_layout))
		self.assertTrue(crm_setup._place_partner_type_in_lead_quick_entry(lead_layout))
		self.assertEqual(lead_layout[0]["columns"][0]["fields"], ["organization", "territory", "fen_partner_type"])
		self.assertEqual(lead_layout[0]["columns"][2]["fields"], ["no_of_employees", "industry", "priority", "linkedin"])
		self.assertFalse(crm_setup._place_priority_in_lead_quick_entry(lead_layout))
		self.assertFalse(crm_setup._place_partner_type_in_lead_quick_entry(lead_layout))

		# Existing CRM Deal-Quick Entry with priority & fen_partner_type mistakenly under deal_section (status)
		deal_layout = [
			{
				"name": "organization_section",
				"hidden": True,
				"editable": False,
				"columns": [
					{"name": "column_GpMP", "fields": ["organization"]},
					{"name": "column_FPTn", "fields": []},
				],
			},
			{
				"name": "organization_details_section",
				"editable": False,
				"columns": [
					{"name": "column_S3tQ", "fields": ["organization_name", "territory"]},
					{"name": "column_KqV1", "fields": ["website", "annual_revenue", "company_description"]},
					{"name": "column_1r67", "fields": ["no_of_employees", "industry", "linkedin"]},
				],
			},
			{
				"name": "deal_section",
				"columns": [
					{"name": "column_mdps", "fields": ["status", "priority", "fen_partner_type"]},
					{"name": "column_H40H", "fields": ["deal_owner"]},
				],
			},
		]
		self.assertTrue(crm_setup._place_fields_in_deal_quick_entry(deal_layout))
		self.assertEqual(
			deal_layout[1]["columns"][0]["fields"],
			["organization_name", "territory", "fen_partner_type"],
		)
		self.assertEqual(
			deal_layout[1]["columns"][2]["fields"],
			["no_of_employees", "industry", "priority", "linkedin"],
		)
		self.assertEqual(
			deal_layout[0]["columns"][0]["fields"],
			["organization", "fen_partner_type"],
		)
		self.assertEqual(deal_layout[0]["columns"][1]["fields"], ["priority"])
		self.assertEqual(deal_layout[2]["columns"][0]["fields"], ["status"])
		# Idempotent on repeated sync
		self.assertFalse(crm_setup._place_fields_in_deal_quick_entry(deal_layout))

		# Tab-wrapped fresh Deal layout + custom admin placement preservation
		tab_wrapped_deal = [{"name": "first_tab", "sections": [
			{"name": "organization_details_section", "columns": [
				{"name": "c1", "fields": ["organization_name"]},
				{"name": "c2", "fields": ["website"]},
				{"name": "c3", "fields": ["no_of_employees"]},
			]},
			{"name": "deal_section", "columns": [{"name": "c4", "fields": ["status"]}]},
		]}]
		self.assertTrue(crm_setup._place_fields_in_deal_quick_entry(tab_wrapped_deal))
		secs = tab_wrapped_deal[0]["sections"]
		self.assertIn("fen_partner_type", secs[0]["columns"][0]["fields"])
		self.assertIn("priority", secs[0]["columns"][2]["fields"])

		custom_deal = [
			{
				"name": "organization_details_section",
				"columns": [{"name": "c1", "fields": ["organization_name", "territory"]}, {"name": "c3", "fields": ["industry"]}],
			},
			{"name": "custom_section", "columns": [{"name": "c9", "fields": ["priority", "fen_partner_type"]}]},
			{"name": "deal_section", "columns": [{"name": "c4", "fields": ["status"]}]},
		]
		self.assertFalse(crm_setup._place_fields_in_deal_quick_entry(custom_deal))

	def test_live_crm_priority_views_quick_filters_and_scripts_when_crm_installed(self):
		if not frappe.db.exists("DocType", "CRM Lead"):
			self.skipTest("Frappe CRM is not installed on this site")

		from frappe.model.base_document import get_controller

		for dt in ("CRM Lead", "CRM Deal"):
			for layout_type in ("Quick Entry", "Side Panel", "Data Fields"):
				raw_layout = frappe.db.get_value(
					"CRM Fields Layout", {"dt": dt, "type": layout_type}, "layout"
				)
				if raw_layout:
					parsed = json.loads(raw_layout)
					present = {
						crm_setup._field_name(f)
						for col in crm_setup._iter_columns(parsed)
						for f in (col.get("fields") or [])
					}
					self.assertIn("priority", present)
					self.assertIn("fen_partner_type", present)

		deal_qe = json.loads(frappe.db.get_value("CRM Fields Layout", "CRM Deal-Quick Entry", "layout"))
		deal_sec = crm_setup._find_section(deal_qe, "deal_section")
		deal_sec_fields = [crm_setup._field_name(f) for c in deal_sec["columns"] for f in c["fields"]]
		self.assertNotIn("priority", deal_sec_fields)
		self.assertNotIn("fen_partner_type", deal_sec_fields)
		org_det = crm_setup._find_section(deal_qe, "organization_details_section")
		org_det_fields = [crm_setup._field_name(f) for c in org_det["columns"] for f in c["fields"]]
		self.assertIn("priority", org_det_fields)
		self.assertIn("fen_partner_type", org_det_fields)

		for dt in ("CRM Lead", "CRM Deal"):
			meta = frappe.get_meta(dt)
			self.assertIsNotNone(meta.get_field("priority"))
			self.assertIsNotNone(meta.get_field("priority_rank"))
			self.assertIsNotNone(meta.get_field("fen_partner_type"))

			controller = get_controller(dt)
			list_data = controller.default_list_data()
			col_keys = [c.get("key") for c in list_data.get("columns", []) if isinstance(c, dict)]
			self.assertIn("priority", col_keys)
			self.assertIn("priority", list_data.get("rows", []))

			kanban = controller.default_kanban_settings()
			kanban_fields = json.loads(kanban.get("kanban_fields") or "[]")
			self.assertIn("priority", kanban_fields)

			qf_name = frappe.db.exists("CRM Global Settings", {"dt": dt, "type": "Quick Filters"})
			if qf_name:
				qf = json.loads(frappe.db.get_value("CRM Global Settings", qf_name, "json") or "[]")
				self.assertIn("priority", qf)

		self.assertEqual(frappe.get_meta("CRM Lead").get_field("priority").reqd, 1)
		self.assertIsNotNone(frappe.get_meta("CRM Task").get_field("priority_rank"))

		for dt in ("CRM Lead", "CRM Deal", "CRM Task"):
			std_view = frappe.db.get_value(
				"CRM View Settings",
				{"dt": dt, "is_standard": 1, "type": "list"},
				["name", "order_by"],
				as_dict=True,
			)
			self.assertIsNotNone(std_view, f"Missing standard list view for {dt}")
			self.assertEqual(std_view.order_by, "priority asc")

		for script_name in (
			scripts.DEAL_QUOTATION_SCRIPT_NAME,
			scripts.LEAD_LIST_UI_SCRIPT_NAME,
			scripts.DEAL_LIST_UI_SCRIPT_NAME,
			scripts.TASK_LIST_UI_SCRIPT_NAME,
			scripts.LEAD_FORM_UI_SCRIPT_NAME,
		):
			self.assertTrue(frappe.db.exists("CRM Form Script", script_name))
			self.assertEqual(frappe.db.get_value("CRM Form Script", script_name, "enabled"), 1)

		res = doc_api.get_data("CRM Lead", filters={}, order_by="priority asc")
		ranks = [lead.PRIORITY_RANKS.get(r.get("priority"), 4) for r in res.get("data", [])]
		self.assertEqual(ranks, sorted(ranks))

import json
import unittest
from datetime import datetime
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from onebook_fenestration.api.project import make_quotation as api_make_quotation
from onebook_fenestration.fenestration.quotation import (
	design_hash,
	make_quotation,
	quote_status,
	reprice_project,
)
from onebook_fenestration.fenestration.quote_party import company_address
from onebook_fenestration.series_studio.importer import import_snapshot_json
from onebook_fenestration.tests.test_snapshot import load

PRICE_LIST = "Fen Test Cost"
COMPANY = "Hilux System Windows Pvt Ltd"
IN_STATE_CUSTOMER = "Fen Test Customer"
OUT_STATE_CUSTOMER = "Fen Test Customer KA"
SEZ_CUSTOMER = "Fen Test Customer SEZ"
OVERSEAS_CUSTOMER = "Fen Test Customer US"
OFFICE_CUSTOMER = "Fen Test Customer Office"
SHIP_CUSTOMER = "Fen Test Customer Ship"
IN_STATE = "Output GST In-state - Hilux"
OUT_STATE = "Output GST Out-state - Hilux"


def gstin_with_check_digit(first_14):
	code_points = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
	factor, total = 1, 0
	for char in first_14:
		digit = factor * code_points.find(char)
		total += digit // 36 + digit % 36
		factor = 2 if factor == 1 else 1
	return first_14 + code_points[(36 - total % 36) % 36]


SEZ_GSTIN = gstin_with_check_digit("33AAACF1234K1Z")


class TestQuotation(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		if not frappe.db.exists("DocType", "GST Settings") or not frappe.db.exists("Company", COMPANY):
			raise unittest.SkipTest(f"Requires {COMPANY!r} and india_compliance GST Settings fixtures")
		cls.version = import_snapshot_json("CS400", load("cs400_snapshot.json"), "CS400 Economical Casement")
		cls.set_up_prices()
		cls.project = frappe.get_doc(
			{"doctype": "Fenestration Project", "project_title": "Quote Test"}
		).insert()
		cls.designs = [cls.make_design(ref) for ref in ("W01", "W02")]
		cls.set_up_parties()

	@classmethod
	def set_up_prices(cls):
		if not frappe.db.exists("Price List", PRICE_LIST):
			frappe.get_doc(
				{
					"doctype": "Price List",
					"price_list_name": PRICE_LIST,
					"currency": "INR",
					"buying": 1,
					"enabled": 1,
				}
			).insert()
		for code in ("E104156", "E104159", "E104160", "H401"):
			if not frappe.db.exists("Item Price", {"price_list": PRICE_LIST, "item_code": code}):
				frappe.get_doc(
					{
						"doctype": "Item Price",
						"price_list": PRICE_LIST,
						"item_code": code,
						"price_list_rate": 300,
					}
				).insert()
		frappe.db.set_single_value("Fenestration Settings", "cost_price_list", PRICE_LIST)

	@classmethod
	def set_up_parties(cls):
		"""A company address (india_compliance needs one on every quotation) and test customers."""
		if not frappe.db.exists("DocType", "GST Settings") or not frappe.db.exists("Company", COMPANY):
			raise unittest.SkipTest(f"Requires {COMPANY!r} and india_compliance GST Settings fixtures")
		if not company_address(COMPANY):
			cls.make_address(
				"Fen Test Office", "Tamil Nadu", "639001", "Company", COMPANY, gstin="33AAHCH3108G1Z0"
			)
		cls.make_customer(IN_STATE_CUSTOMER)
		cls.make_customer(OUT_STATE_CUSTOMER)
		cls.make_address("Fen Test KA", "Karnataka", "560001", "Customer", OUT_STATE_CUSTOMER)
		cls.make_customer(SEZ_CUSTOMER, "SEZ", gstin=SEZ_GSTIN)
		cls.make_address(
			"Fen Test SEZ",
			"Tamil Nadu",
			"600001",
			"Customer",
			SEZ_CUSTOMER,
			gstin=SEZ_GSTIN,
			gst_category="SEZ",
		)
		cls.make_customer(OVERSEAS_CUSTOMER, "Overseas")
		cls.make_address(
			"Fen Test US",
			"California",
			"94105",
			"Customer",
			OVERSEAS_CUSTOMER,
			country="United States",
			gst_state=None,
			gst_category="Overseas",
		)
		cls.make_customer(OFFICE_CUSTOMER)
		cls.make_address(
			"Fen Test Office KA", "Karnataka", "560001", "Customer", OFFICE_CUSTOMER, address_type="Office"
		)
		cls.make_customer(SHIP_CUSTOMER)
		cls.make_address("Fen Test Bill TN", "Tamil Nadu", "600001", "Customer", SHIP_CUSTOMER)
		cls.make_address(
			"Fen Test Ship KA",
			"Karnataka",
			"560001",
			"Customer",
			SHIP_CUSTOMER,
			address_type="Shipping",
			is_primary_address=0,
			is_shipping_address=1,
		)

	@staticmethod
	def make_customer(name, gst_category="Unregistered", gstin=None):
		if not frappe.db.exists("Customer", name):
			frappe.get_doc(
				{
					"doctype": "Customer",
					"customer_name": name,
					"customer_type": "Company",
					"gst_category": gst_category,
					"gstin": gstin,
				}
			).insert()

	@staticmethod
	def make_address(title, state, pincode, link_doctype, link_name, gstin=None, **extra):
		address = {
			"doctype": "Address",
			"address_title": title,
			"address_type": "Billing",
			"address_line1": "1 Test Street",
			"city": "Test City",
			"state": state,
			"gst_state": state,
			"pincode": pincode,
			"country": "India",
			"gstin": gstin,
			"is_primary_address": 1,
			"is_your_company_address": int(link_doctype == "Company"),
			"links": [{"link_doctype": link_doctype, "link_name": link_name}],
		}
		return frappe.get_doc({**address, **extra}).insert()

	@classmethod
	def make_quote_project(cls, customer=IN_STATE_CUSTOMER, refs=("W01", "W02"), transport=0):
		project = frappe.get_doc(
			{
				"doctype": "Fenestration Project",
				"project_title": "Quote Build Test",
				"customer": customer,
				"company": COMPANY,
				"transport_charges": transport,
			}
		).insert()
		designs = [cls.make_design(ref, project.name) for ref in refs]
		# The fixture prices only a few items; mark the designs fully priced so the quotable gate passes.
		for design in designs:
			design.db_set("pricing_warning_count", 0)
		return project, designs

	@classmethod
	def make_design(cls, design_ref, project=None):
		return frappe.get_doc(
			{
				"doctype": "Window Design",
				"project": project or cls.project.name,
				"design_ref": design_ref,
				"qty": 1,
				"series_version": cls.version,
				"design_json": json.dumps(load("w01.json")),
			}
		).insert()

	@classmethod
	def tearDownClass(cls):
		frappe.cache.hdel("fen_snapshot", cls.version)
		super().tearDownClass()

	def test_price_stamp_present(self):
		stamp = json.loads(self.designs[0].pricing_json)
		self.assertEqual(stamp["price_list"], PRICE_LIST)
		self.assertTrue(stamp["priced_on"])

	def test_reprice_project_picks_up_new_item_price(self):
		item_price = {"price_list": PRICE_LIST, "item_code": "E104156"}
		old = frappe.db.get_value("Window Design", self.designs[0].name, "unit_price")
		frappe.db.set_value("Item Price", item_price, "price_list_rate", 999)
		doc = frappe.get_doc("Window Design", self.designs[0].name)
		doc.location = "Kitchen"
		doc.save()
		self.assertEqual(doc.unit_price, old)
		result = reprice_project(self.project.name)
		self.assertEqual(result, {"repriced": 2, "failed": []})
		for design in self.designs:
			self.assertNotEqual(frappe.db.get_value("Window Design", design.name, "unit_price"), old)

	def test_reprice_requires_write(self):
		frappe.set_user("Guest")
		try:
			self.assertRaises(frappe.PermissionError, reprice_project, self.project.name)
		finally:
			frappe.set_user("Administrator")

	def test_make_quotation_lines_and_totals(self):
		project, designs = self.make_quote_project(transport=1000)
		quotation = frappe.get_doc("Quotation", make_quotation(project.name))
		self.assertEqual(len(quotation.items), 3)
		self.assertEqual(quotation.fen_project, project.name)
		self.assertEqual(quotation.taxes_and_charges, "Output GST In-state - Hilux")
		lines = {row.fen_window_design: row for row in quotation.items if row.fen_window_design}
		for design in designs:
			design.reload()
			self.assertEqual(lines[design.name].item_code, "FEN-WINDOW")
			self.assertEqual(lines[design.name].rate, design.unit_price)
			self.assertEqual(lines[design.name].qty, design.qty)
		first = lines[designs[0].name]
		self.assertEqual(first.item_name, "W01 — 2 sash")
		self.assertEqual(
			first.description,
			"915 × 1220 mm · CS400 · Grey · 6 MM CLEAR TOUGHNED GLASS · 12.013 sq.ft",  # noqa: RUF001
		)
		self.assertEqual(quotation.tc_name, "Hilux Standard Terms")
		self.assertIn("90% advance", quotation.terms)
		transport = [row for row in quotation.items if row.item_code == "FEN-TRANSPORT"]
		self.assertEqual([(row.qty, row.rate) for row in transport], [(1, 1000)])
		heads = " ".join(row.account_head for row in quotation.taxes)
		self.assertIn("CGST", heads)
		self.assertIn("SGST", heads)
		self.assertNotIn("IGST", heads)
		self.assertAlmostEqual(
			quotation.grand_total, quotation.net_total + quotation.total_taxes_and_charges, places=2
		)
		self.assertEqual(
			frappe.db.get_value("Fenestration Project", project.name, "quotation"), quotation.name
		)
		status = quote_status(project.name)
		self.assertEqual(status["quotation"], quotation.name)
		self.assertEqual(status["docstatus"], 0)
		self.assertEqual(status["grand_total"], quotation.grand_total)

	def test_out_of_state_uses_igst(self):
		project, _designs = self.make_quote_project(customer=OUT_STATE_CUSTOMER, refs=("W01",))
		quotation = frappe.get_doc("Quotation", make_quotation(project.name))
		self.assertEqual(quotation.taxes_and_charges, "Output GST Out-state - Hilux")
		heads = " ".join(row.account_head for row in quotation.taxes)
		self.assertIn("IGST", heads)
		self.assertNotIn("CGST", heads)

	def test_make_quotation_refuses_unpriced_designs(self):
		project, designs = self.make_quote_project()
		frappe.db.set_value("Window Design", designs[1].name, "pricing_warning_count", 1)
		out = api_make_quotation(project.name)
		self.assertIs(out["ok"], False)
		self.assertIn("W02", out["message"])
		self.assertNotIn("W01", out["message"])
		self.assertFalse(frappe.db.get_value("Fenestration Project", project.name, "quotation"))

	def test_remake_updates_draft_in_place(self):
		project, designs = self.make_quote_project()
		first = make_quotation(project.name)
		frappe.delete_doc("Window Design", designs[1].name)
		second = make_quotation(project.name)
		self.assertEqual(first, second)
		quotation = frappe.get_doc("Quotation", second)
		self.assertEqual([row.fen_window_design for row in quotation.items], [designs[0].name])

	def test_submitted_quotation_not_modified(self):
		project, _designs = self.make_quote_project()
		first = frappe.get_doc("Quotation", make_quotation(project.name))
		first.submit()
		second = make_quotation(project.name)
		self.assertNotEqual(second, first.name)
		self.assertEqual(frappe.db.get_value("Fenestration Project", project.name, "quotation"), second)
		self.assertEqual(frappe.db.get_value("Quotation", first.name, "grand_total"), first.grand_total)
		self.assertEqual(frappe.db.get_value("Quotation", first.name, "docstatus"), 1)

	def test_no_customer_refused(self):
		project, _designs = self.make_quote_project(customer=None)
		out = api_make_quotation(project.name)
		self.assertEqual(out, {"ok": False, "message": "Set a customer on the project"})

	def enable_overseas(self):
		frappe.db.set_single_value("GST Settings", "enable_overseas_transactions", 1)
		frappe.clear_document_cache("GST Settings", "GST Settings")
		self.addCleanup(frappe.clear_document_cache, "GST Settings", "GST Settings")
		self.addCleanup(frappe.db.set_single_value, "GST Settings", "enable_overseas_transactions", 0)

	def quote(self, customer=IN_STATE_CUSTOMER, refs=("W01",)):
		project, _designs = self.make_quote_project(customer=customer, refs=refs)
		return frappe.get_doc("Quotation", make_quotation(project.name))

	def test_requote_after_customer_change_refreshes_gst(self):
		project, _designs = self.make_quote_project(refs=("W01",))
		first = make_quotation(project.name)
		project.reload()
		project.customer = OUT_STATE_CUSTOMER
		project.save()
		quotation = frappe.get_doc("Quotation", make_quotation(project.name))
		ka_address = frappe.db.get_value("Address", {"address_title": "Fen Test KA"})
		self.assertEqual(quotation.name, first)
		self.assertEqual(quotation.party_name, OUT_STATE_CUSTOMER)
		self.assertEqual(quotation.customer_name, OUT_STATE_CUSTOMER)
		self.assertEqual(quotation.taxes_and_charges, OUT_STATE)
		self.assertEqual(quotation.place_of_supply, "29-Karnataka")
		self.assertEqual(quotation.customer_address, ka_address)
		self.assertIn("Karnataka", quotation.address_display)
		self.assertIn("IGST", " ".join(row.account_head for row in quotation.taxes))

	def test_sez_customer_in_state_uses_out_state(self):
		self.enable_overseas()
		quotation = self.quote(SEZ_CUSTOMER)
		self.assertEqual(quotation.taxes_and_charges, OUT_STATE)
		self.assertEqual(quotation.is_export_with_gst, 1)
		self.assertIn("IGST", " ".join(row.account_head for row in quotation.taxes))

	def test_overseas_customer_uses_out_state(self):
		self.enable_overseas()
		quotation = self.quote(OVERSEAS_CUSTOMER)
		self.assertEqual(quotation.taxes_and_charges, OUT_STATE)
		self.assertEqual(quotation.place_of_supply, "96-Other Countries")

	def test_primary_address_of_any_type_counts_as_billing(self):
		self.assertEqual(self.quote(OFFICE_CUSTOMER).taxes_and_charges, OUT_STATE)

	def test_shipping_address_basis(self):
		self.assertEqual(self.quote(SHIP_CUSTOMER).taxes_and_charges, IN_STATE)
		frappe.db.set_single_value(
			"Accounts Settings", "determine_address_tax_category_from", "Shipping Address"
		)
		frappe.clear_document_cache("Accounts Settings", "Accounts Settings")
		try:
			self.assertEqual(self.quote(SHIP_CUSTOMER).taxes_and_charges, OUT_STATE)
		finally:
			frappe.db.set_single_value(
				"Accounts Settings", "determine_address_tax_category_from", "Billing Address"
			)
			frappe.clear_document_cache("Accounts Settings", "Accounts Settings")

	def test_pricing_rule_does_not_change_design_rate(self):
		frappe.get_doc(
			{
				"doctype": "Pricing Rule",
				"title": "Fen Test Window Discount",
				"apply_on": "Item Code",
				"items": [{"item_code": "FEN-WINDOW"}],
				"selling": 1,
				"company": COMPANY,
				"rate_or_discount": "Discount Percentage",
				"discount_percentage": 10,
			}
		).insert()
		project, designs = self.make_quote_project(refs=("W01",))
		quotation = frappe.get_doc("Quotation", make_quotation(project.name))
		self.assertEqual(quotation.ignore_pricing_rule, 1)
		self.assertEqual(
			quotation.items[0].rate, frappe.db.get_value("Window Design", designs[0].name, "unit_price")
		)
		self.assertFalse(quotation.items[0].discount_percentage)

	def test_error_and_missing_price_message(self):
		project, designs = self.make_quote_project()
		frappe.db.set_value("Window Design", designs[0].name, "error_count", 1)
		frappe.db.set_value(
			"Window Design", designs[1].name, {"pricing_warning_count": 2, "pricing_json": None}
		)
		out = api_make_quotation(project.name)
		self.assertEqual(
			out,
			{"ok": False, "message": "Fix these designs before quoting: W01 (errors), W02 (missing prices)"},
		)

	def test_no_designs_refused(self):
		project, _designs = self.make_quote_project(refs=())
		self.assertEqual(
			api_make_quotation(project.name), {"ok": False, "message": "Add at least one window design"}
		)

	def test_no_company_refused(self):
		project, _designs = self.make_quote_project()
		project.db_set("company", None)
		with patch("onebook_fenestration.fenestration.quotation.default_company", return_value=None):
			out = api_make_quotation(project.name)
		self.assertEqual(out, {"ok": False, "message": "Set a company on the project"})

	def test_no_company_address_refused(self):
		project, _designs = self.make_quote_project()
		with patch("onebook_fenestration.fenestration.quotation.company_address", return_value=None):
			out = api_make_quotation(project.name)
		self.assertEqual(
			out, {"ok": False, "message": "Add your company address (with GSTIN) before quoting"}
		)

	def test_gate_message_names_missing_items(self):
		project, designs = self.make_quote_project()
		pricing = {
			"issues": [
				{"code": "no_rate", "message": "G21 (Fen Test Cost): no rate"},
				{"code": "no_rate", "message": "G23 (Fen Test Cost): no rate"},
			]
		}
		frappe.db.set_value(
			"Window Design",
			designs[1].name,
			{"pricing_warning_count": 2, "pricing_json": json.dumps(pricing)},
		)
		out = api_make_quotation(project.name)
		self.assertIn("W02 (missing prices: G21, G23)", out["message"])

	def test_gate_refuses_missing_glazing_gasket(self):
		project, designs = self.make_quote_project()
		issues = [
			{
				"severity": "warn",
				"code": "no_glazing_gasket",
				"message": "F1-S1: no glazing gasket rule for glass 8LAM",
			},
			{
				"severity": "warn",
				"code": "no_glazing_gasket",
				"message": "F1-S2: no glazing gasket rule for glass 8LAM",
			},
			{
				"severity": "warn",
				"code": "no_glazing_gasket",
				"message": "F1-F3: no glazing gasket rule for glass 10TG",
			},
		]
		frappe.db.set_value("Window Design", designs[1].name, "result_json", json.dumps({"issues": issues}))
		out = api_make_quotation(project.name)
		self.assertEqual(
			out,
			{
				"ok": False,
				"message": "Fix these designs before quoting: W02 (missing glazing gasket for glass 8LAM, 10TG)",
			},
		)

	def test_status_reports_rounded_total(self):
		quotation = self.quote()
		self.assertEqual(
			quote_status(quotation.fen_project)["rounded_total"],
			quotation.rounded_total or quotation.grand_total,
		)
		frappe.db.set_value("Quotation", quotation.name, "rounded_total", 4321)
		self.assertEqual(quote_status(quotation.fen_project)["rounded_total"], 4321)
		frappe.db.set_value("Quotation", quotation.name, "rounded_total", 0)
		self.assertEqual(quote_status(quotation.fen_project)["rounded_total"], quotation.grand_total)

	def test_quotation_currency_pinned_to_company_currency(self):
		name = "Fen Test Customer USD"
		if not frappe.db.exists("Customer", name):
			frappe.get_doc(
				{
					"doctype": "Customer",
					"customer_name": name,
					"customer_type": "Company",
					"gst_category": "Unregistered",
					"default_currency": "USD",
				}
			).insert()
		project, designs = self.make_quote_project(customer=name, refs=("W01",))
		quotation = frappe.get_doc("Quotation", make_quotation(project.name))
		self.assertEqual(quotation.currency, "INR")
		self.assertEqual(quotation.conversion_rate, 1)
		self.assertEqual(quotation.plc_conversion_rate, 1)
		self.assertEqual(
			quotation.items[0].rate, frappe.db.get_value("Window Design", designs[0].name, "unit_price")
		)
		quotation.db_set({"currency": "USD", "conversion_rate": 83})
		again = frappe.get_doc("Quotation", make_quotation(project.name))
		self.assertEqual((again.currency, again.conversion_rate), ("INR", 1))

	def stale_quote(self, transport=0):
		project, designs = self.make_quote_project(refs=("W01", "W02"), transport=transport)
		make_quotation(project.name)
		return project, designs

	def test_fresh_quote_is_not_stale(self):
		project, designs = self.stale_quote(transport=500)
		stale = quote_status(project.name)["stale"]
		self.assertEqual(
			stale,
			{"changed": [], "added": [], "removed": [], "transport_changed": False, "order_changed": False},
		)
		self.assertFalse(quote_status(project.name)["is_stale"])
		line = frappe.get_all("Quotation Item", {"fen_window_design": designs[0].name}, "fen_design_hash")
		self.assertEqual(len(line[0].fen_design_hash), 16)

	def test_reordered_designs_marks_quote_stale(self):
		from onebook_fenestration.api.project import save_design_order

		project, designs = self.stale_quote()
		save_design_order(project.name, [designs[1].name, designs[0].name])
		status = quote_status(project.name)
		self.assertTrue(status["stale"]["order_changed"])
		self.assertTrue(status["is_stale"])

	def test_no_quotation_has_no_stale_info(self):
		project, _designs = self.make_quote_project()
		self.assertEqual(quote_status(project.name), {"quotation": None})

	def test_edited_design_is_changed(self):
		project, designs = self.stale_quote()
		spec = load("w01.json")
		spec["width"] = 1000
		doc = frappe.get_doc("Window Design", designs[0].name)
		doc.design_json = json.dumps(spec)
		doc.save()
		status = quote_status(project.name)
		self.assertEqual(status["stale"]["changed"], ["W01"])
		self.assertTrue(status["is_stale"])

	def test_added_design_is_listed(self):
		project, _designs = self.stale_quote()
		self.make_design("W09", project.name)
		self.assertEqual(quote_status(project.name)["stale"]["added"], ["W09"])

	def test_deleted_design_is_removed(self):
		project, designs = self.stale_quote()
		frappe.delete_doc("Window Design", designs[1].name)
		stale = quote_status(project.name)["stale"]
		self.assertEqual(len(stale["removed"]), 1)
		self.assertIn("W02", stale["removed"][0])
		self.assertEqual(stale["changed"], [])

	def test_superseded_design_counts_as_removed_not_added(self):
		project, designs = self.stale_quote()
		copy = self.make_design("W01-R1", project.name)
		designs[0].db_set("superseded_by", copy.name)
		stale = quote_status(project.name)["stale"]
		self.assertEqual(stale["added"], ["W01-R1"])
		self.assertEqual(len(stale["removed"]), 1)
		self.assertIn("W01", stale["removed"][0])
		self.assertEqual(stale["changed"], [])

	def test_superseded_design_change_is_not_reported(self):
		project, designs = self.stale_quote()
		copy = self.make_design("W09", project.name)
		designs[0].db_set("superseded_by", copy.name)
		designs[0].db_set("unit_price", 1)  # a change the quotation would otherwise flag
		self.assertEqual(quote_status(project.name)["stale"]["changed"], [])

	def test_transport_change_is_flagged(self):
		project, _designs = self.stale_quote(transport=500)
		frappe.db.set_value("Fenestration Project", project.name, "transport_charges", 900)
		status = quote_status(project.name)
		self.assertTrue(status["stale"]["transport_changed"])
		self.assertTrue(status["is_stale"])

	def test_design_hash_is_stable_and_sensitive(self):
		design = frappe._dict(
			design_json=json.dumps({"a": 1, "b": 2}),
			series_version="V",
			finish="F",
			price_structure="P",
			unit_price=10,
		)
		same = frappe._dict(design, design_json=json.dumps({"b": 2, "a": 1}))
		self.assertEqual(design_hash(design), design_hash(same))
		self.assertNotEqual(design_hash(design), design_hash(frappe._dict(design, unit_price=11)))

	def test_priced_on_is_iso_with_t(self):
		stamp = json.loads(frappe.db.get_value("Window Design", self.designs[0].name, "pricing_json"))
		self.assertIn("T", stamp["priced_on"])
		datetime.fromisoformat(stamp["priced_on"])

	def test_deal_backed_quotation_uses_crm_deal_without_customer_and_uses_lead_name_fallback(self):
		if not frappe.db.exists("DocType", "CRM Deal"):
			self.skipTest("Frappe CRM is not installed on this site")
		lead = frappe.get_doc(
			{
				"doctype": "CRM Lead",
				"first_name": "Meera",
				"lead_name": "Miss Meera",
				"status": "New",
				"priority": "Medium",
			}
		).insert(ignore_permissions=True, ignore_mandatory=True)
		deal = frappe.get_doc(
			{
				"doctype": "CRM Deal",
				"lead": lead.name,
				"lead_name": "Miss Meera",
				"deal_owner": "Administrator",
			}
		).insert(ignore_permissions=True, ignore_mandatory=True)
		project, _designs = self.make_quote_project(customer=None, refs=("W01",))
		project.db_set("crm_deal", deal.name)

		pre_status = quote_status(project.name)
		self.assertIsNone(pre_status["quotation"])
		self.assertEqual(pre_status["deal_display_name"], "Miss Meera")
		self.assertEqual(pre_status["deal_lead_name"], "Miss Meera")

		q_name = make_quotation(project.name)
		quotation = frappe.get_doc("Quotation", q_name)
		self.assertEqual(quotation.quotation_to, "CRM Deal")
		self.assertEqual(quotation.party_name, deal.name)
		self.assertEqual(quotation.customer_name, "Miss Meera")
		self.assertEqual(quotation.fen_deal_name, "Miss Meera")

		post_status = quote_status(project.name)
		self.assertEqual(post_status["quotation"], q_name)
		self.assertEqual(post_status["deal_display_name"], "Miss Meera")
		self.assertEqual(quotation.contact_display, "Miss Meera")

		quotation.submit()
		quotation.reload()
		self.assertEqual(quotation.customer_name, "Miss Meera")
		self.assertEqual(quotation.get_title(), "Miss Meera")

		from unittest.mock import patch
		from onebook_fenestration.fenestration.pipeline import make_sales_order_from_project

		with patch(
			"crm.fcrm.doctype.erpnext_crm_settings.erpnext_crm_settings.check_customer_for_deal",
			return_value=None,
		):
			so_res = make_sales_order_from_project(project.name)
			self.assertFalse(so_res["ok"])
			self.assertIn("Customer", so_res["message"])

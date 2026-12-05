import json

import frappe
from frappe.tests import IntegrationTestCase

from onebook_fenestration.api.design import copy_design
from onebook_fenestration.api.project import (
	delete_project,
	duplicate_project,
	get_project_defaults,
	next_duplicate_label,
	update_project_defaults,
)
from onebook_fenestration.fenestration.quotation import make_quotation
from onebook_fenestration.series_studio.importer import import_snapshot_json
from onebook_fenestration.tests import test_quotation
from onebook_fenestration.tests.test_snapshot import load

FIXTURE_DESIGN = load("w01.json")

HELPERS = ("set_up_prices", "set_up_parties", "make_design")
STATIC_HELPERS = ("make_customer", "make_address")


class TestProjectActions(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		for name in HELPERS:
			setattr(cls, name, classmethod(getattr(test_quotation.TestQuotation, name).__func__))
		for name in STATIC_HELPERS:
			setattr(cls, name, staticmethod(getattr(test_quotation.TestQuotation, name)))
		cls.version = import_snapshot_json("CS400", load("cs400_snapshot.json"), "CS400 Economical Casement")
		cls.set_up_prices()
		cls.set_up_parties()

	@classmethod
	def tearDownClass(cls):
		frappe.cache.hdel("fen_snapshot", cls.version)
		super().tearDownClass()

	def test_next_duplicate_label_edge_cases(self):
		self.assertEqual(next_duplicate_label("Villa Rose", ["Villa Rose"]), "Villa Rose (1)")
		self.assertEqual(
			next_duplicate_label("Villa Rose", ["Villa Rose", "Villa Rose (1)"]),
			"Villa Rose (2)",
		)
		# Re-duplicating an already numbered copy advances instead of stacking "(1) (1)"
		self.assertEqual(
			next_duplicate_label("Villa Rose (1)", ["Villa Rose", "Villa Rose (1)"]),
			"Villa Rose (2)",
		)
		self.assertEqual(
			next_duplicate_label("Villa Rose (1)", ["Villa Rose (1)", "Villa Rose (2)"]),
			"Villa Rose (3)",
		)
		# Gap-skipping and case-insensitive collision check
		self.assertEqual(
			next_duplicate_label("Villa Rose", ["Villa Rose", "villa rose (1)", "Villa Rose (3)"]),
			"Villa Rose (2)",
		)
		# Non-numeric parens preserved; bare "(1)" not stripped to empty; long titles truncated <= 140
		self.assertEqual(next_duplicate_label("Tower (East)", ["Tower (East)"]), "Tower (East) (1)")
		self.assertEqual(next_duplicate_label("(1)", ["(1)"]), "(1) (1)")
		self.assertEqual(next_duplicate_label("  Sunset Villa  ", []), "Sunset Villa (1)")
		long_title = "A" * 140
		numbered = next_duplicate_label(long_title, [long_title])
		self.assertLessEqual(len(numbered), 140)
		self.assertTrue(numbered.endswith(" (1)"))

	def test_duplicate_project_numbering_and_active_designs(self):
		proj = frappe.get_doc(
			{
				"doctype": "Fenestration Project",
				"project_title": "Duplicate Horizon",
				"default_series_version": self.version,
				"site_address": "MG Road",
				"transport_charges": 2500,
			}
		).insert()
		d1 = frappe.get_doc(
			{
				"doctype": "Window Design",
				"project": proj.name,
				"design_ref": "W01",
				"design_name": "Living Fixed",
				"qty": 2,
				"floor": "Ground",
				"location": "Hall",
				"series_version": self.version,
				"design_json": json.dumps(FIXTURE_DESIGN),
			}
		).insert()
		# Supersede d1 with d1_rev; duplicate_project must copy only the active revision (W01-R1).
		copy_design(d1.name)

		first = duplicate_project(proj.name)
		self.assertEqual(first["project_title"], "Duplicate Horizon (1)")
		self.assertEqual(first["designs_copied"], 1)
		first_doc = frappe.get_doc("Fenestration Project", first["name"])
		self.assertEqual(first_doc.site_address, "MG Road")
		self.assertEqual(first_doc.transport_charges, 2500)
		first_designs = frappe.get_all("Window Design", {"project": first["name"]}, ["design_ref", "qty"])
		self.assertEqual(len(first_designs), 1)
		self.assertEqual(first_designs[0]["design_ref"], "W01-R1")
		self.assertEqual(first_designs[0]["qty"], 2)

		second = duplicate_project(proj.name)
		self.assertEqual(second["project_title"], "Duplicate Horizon (2)")

		third = duplicate_project(first["name"])
		self.assertEqual(third["project_title"], "Duplicate Horizon (3)")

	def test_duplicate_shared_locked_project_resets_workflow_state(self):
		customer = frappe.get_all("Customer", pluck="name", limit=1)[0]
		proj = frappe.get_doc(
			{
				"doctype": "Fenestration Project",
				"project_title": "Locked Export Copy",
				"customer": customer,
				"default_series_version": self.version,
			}
		).insert()
		frappe.get_doc(
			{
				"doctype": "Window Design",
				"project": proj.name,
				"design_ref": "W01",
				"qty": 1,
				"series_version": self.version,
				"design_json": json.dumps(FIXTURE_DESIGN),
			}
		).insert()
		proj.db_set(
			{
				"fen_shared_with_hilux": 1,
				"fen_shared_on": "2026-01-01 10:00:00",
				"fen_shared_by": "Administrator",
				"fen_design_locked": 1,
				"fen_manufacturing_status": "Accepted for Manufacturing",
				"fen_share_notes": "Urgent dispatch",
			}
		)

		dup = duplicate_project(proj.name)
		dup_doc = frappe.get_doc("Fenestration Project", dup["name"])
		self.assertEqual(dup_doc.project_title, "Locked Export Copy (1)")
		self.assertEqual(dup_doc.customer, customer)
		self.assertEqual(dup_doc.fen_shared_with_hilux, 0)
		self.assertIsNone(dup_doc.fen_shared_on)
		self.assertIsNone(dup_doc.fen_shared_by)
		self.assertEqual(dup_doc.fen_design_locked, 0)
		self.assertEqual(dup_doc.fen_manufacturing_status, "Private Draft")
		self.assertFalse(dup_doc.quotation)
		self.assertFalse(dup_doc.fen_share_notes)
		self.assertEqual(dup["designs_copied"], 1)
		copied_design = frappe.get_all(
			"Window Design",
			filters={"project": dup["name"]},
			fields=["superseded_by"],
		)[0]
		self.assertIsNone(copied_design.superseded_by)

	def test_duplicate_zero_designs_and_legacy_no_deal(self):
		proj = frappe.get_doc(
			{
				"doctype": "Fenestration Project",
				"project_title": "Legacy Empty Project",
				"default_series_version": self.version,
			}
		).insert()
		prev_in_test = frappe.flags.in_test
		try:
			frappe.flags.in_test = False
			dup = duplicate_project(proj.name)
		finally:
			frappe.flags.in_test = prev_in_test
		self.assertTrue(dup["ok"])
		self.assertEqual(dup["designs_copied"], 0)
		dup_doc = frappe.get_doc("Fenestration Project", dup["name"])
		self.assertFalse(dup_doc.crm_deal)

	def test_duplicate_project_requires_permissions_and_rolls_back_on_error(self):
		proj = frappe.get_doc(
			{
				"doctype": "Fenestration Project",
				"project_title": "Perm Rollback Guard",
				"default_series_version": self.version,
			}
		).insert()
		frappe.get_doc(
			{
				"doctype": "Window Design",
				"project": proj.name,
				"design_ref": "W01",
				"qty": 1,
				"series_version": self.version,
				"design_json": json.dumps(FIXTURE_DESIGN),
			}
		).insert()

		user = frappe.get_doc(
			{
				"doctype": "User",
				"email": "fen_readonly_dup@example.com",
				"first_name": "ReadOnly",
				"user_type": "System User",
				"roles": [{"role": "Manufacturing User"}],
			}
		).insert(ignore_permissions=True)
		try:
			frappe.set_user(user.name)
			with self.assertRaises(frappe.PermissionError):
				duplicate_project(proj.name)
		finally:
			frappe.set_user("Administrator")

		# Simulate invalid design data causing mid-loop failure: savepoint must leave no orphan project.
		frappe.db.set_value(
			"Window Design",
			frappe.get_all("Window Design", filters={"project": proj.name}, pluck="name")[0],
			"design_json",
			'{"width": 0, "height": 0}',
		)
		before_count = frappe.db.count("Fenestration Project", {"project_title": "Perm Rollback Guard (1)"})
		with self.assertRaises(Exception):
			duplicate_project(proj.name)
		self.assertEqual(
			frappe.db.count("Fenestration Project", {"project_title": "Perm Rollback Guard (1)"}),
			before_count,
		)

	def test_delete_project_removes_designs_with_superseding_links(self):
		proj = frappe.get_doc(
			{
				"doctype": "Fenestration Project",
				"project_title": "Cleanup Test",
				"default_series_version": self.version,
			}
		).insert()
		d1 = frappe.get_doc(
			{
				"doctype": "Window Design",
				"project": proj.name,
				"design_ref": "W01",
				"qty": 1,
				"series_version": self.version,
				"design_json": json.dumps(FIXTURE_DESIGN),
			}
		).insert()
		d2_name = copy_design(d1.name)

		res = delete_project(proj.name)
		self.assertEqual(res, {"ok": True, "name": proj.name})
		self.assertFalse(frappe.db.exists("Fenestration Project", proj.name))
		self.assertFalse(frappe.db.exists("Window Design", d1.name))
		self.assertFalse(frappe.db.exists("Window Design", d2_name))

	def test_delete_project_blocks_locked_or_quoted_projects(self):
		customer = frappe.get_all("Customer", pluck="name", limit=1)[0]
		proj = frappe.get_doc(
			{
				"doctype": "Fenestration Project",
				"project_title": "Quoted Guard",
				"customer": customer,
				"default_series_version": self.version,
			}
		).insert()
		frappe.get_doc(
			{
				"doctype": "Window Design",
				"project": proj.name,
				"design_ref": "W01",
				"qty": 1,
				"series_version": self.version,
				"design_json": json.dumps(FIXTURE_DESIGN),
			}
		).insert()
		quote_name = make_quotation(proj.name)
		with self.assertRaises(frappe.ValidationError):
			delete_project(proj.name)
		# Even after cancelling the quotation, linked docs must block project deletion cleanly.
		quote_doc = frappe.get_doc("Quotation", quote_name)
		quote_doc.submit()
		quote_doc.cancel()
		with self.assertRaises(frappe.ValidationError):
			delete_project(proj.name)
		self.assertTrue(frappe.db.exists("Fenestration Project", proj.name))

		proj2 = frappe.get_doc(
			{
				"doctype": "Fenestration Project",
				"project_title": "Locked Guard",
				"default_series_version": self.version,
			}
		).insert()
		proj2.db_set("fen_design_locked", 1)
		with self.assertRaises(frappe.ValidationError):
			delete_project(proj2.name)

	def test_delete_project_requires_delete_permission(self):
		proj = frappe.get_doc(
			{
				"doctype": "Fenestration Project",
				"project_title": "Permission Guard",
				"default_series_version": self.version,
			}
		).insert()
		user = frappe.get_doc(
			{
				"doctype": "User",
				"email": "fen_sales_only@example.com",
				"first_name": "SalesOnly",
				"user_type": "System User",
				"roles": [{"role": "Sales User"}],
			}
		).insert(ignore_permissions=True)
		try:
			frappe.set_user(user.name)
			with self.assertRaises(frappe.PermissionError):
				delete_project(proj.name)
		finally:
			frappe.set_user("Administrator")

	def test_save_design_order_persists_and_preserves_on_duplicate(self):
		from onebook_fenestration.api.project import save_design_order

		proj = frappe.get_doc(
			{
				"doctype": "Fenestration Project",
				"project_title": "Order Test",
				"default_series_version": self.version,
			}
		).insert()
		d1 = frappe.get_doc(
			{
				"doctype": "Window Design",
				"project": proj.name,
				"design_ref": "W01",
				"qty": 1,
				"series_version": self.version,
				"design_json": json.dumps(FIXTURE_DESIGN),
			}
		).insert()
		d2 = frappe.get_doc(
			{
				"doctype": "Window Design",
				"project": proj.name,
				"design_ref": "W02",
				"qty": 1,
				"series_version": self.version,
				"design_json": json.dumps(FIXTURE_DESIGN),
			}
		).insert()

		res = save_design_order(
			proj.name,
			[
				{"name": d2.name, "design_order": 1},
				{"name": d1.name, "design_order": 2},
			],
		)
		self.assertEqual(res, {"ok": True, "updated": 2})
		self.assertEqual(frappe.db.get_value("Window Design", d2.name, "design_order"), 1)
		self.assertEqual(frappe.db.get_value("Window Design", d1.name, "design_order"), 2)

		dup = duplicate_project(proj.name)
		self.assertTrue(dup["ok"])
		copied_rows = frappe.get_all(
			"Window Design",
			filters={"project": dup["name"]},
			fields=["design_ref", "design_order"],
			order_by="design_order asc",
		)
		self.assertEqual([(r.design_ref, r.design_order) for r in copied_rows], [("W02", 1), ("W01", 2)])

		# Partial list must append omitted active designs without design_order collision
		res_partial = save_design_order(proj.name, [d1.name])
		self.assertEqual(res_partial, {"ok": True, "updated": 1})
		self.assertEqual(frappe.db.get_value("Window Design", d1.name, "design_order"), 1)
		self.assertEqual(frappe.db.get_value("Window Design", d2.name, "design_order"), 2)

		with self.assertRaises(frappe.ValidationError):
			save_design_order(proj.name, [])
		with self.assertRaises(frappe.ValidationError):
			save_design_order(proj.name, ["NON-EXISTENT-DESIGN"])

		# Locked project cannot be reordered
		proj.db_set("fen_design_locked", 1)
		with self.assertRaises(frappe.ValidationError):
			save_design_order(proj.name, [d2.name, d1.name])

	def test_duplicate_project_crm_deal_handling(self):
		if not frappe.db.exists("DocType", "CRM Deal"):
			self.skipTest("CRM Deal DocType is not installed")
		deal = frappe.get_doc({"doctype": "CRM Deal", "deal_owner": "Administrator"}).insert(
			ignore_mandatory=True
		)
		proj = frappe.get_doc(
			{
				"doctype": "Fenestration Project",
				"project_title": "Deal Linked Project",
				"crm_deal": deal.name,
				"default_series_version": self.version,
			}
		).insert(ignore_permissions=True)
		dup = duplicate_project(proj.name)
		self.assertEqual(frappe.db.get_value("Fenestration Project", dup["name"], "crm_deal"), deal.name)
		# Deleted deal on source must fail clearly
		frappe.db.set_value("Fenestration Project", proj.name, "crm_deal", "CRM-DEAL-MISSING-99999")
		with self.assertRaises(frappe.ValidationError):
			duplicate_project(proj.name)

	def test_project_defaults_and_thickness_validation(self):
		if not frappe.db.exists("Profile Finish", "TEST-GREY"):
			frappe.get_doc(
				{
					"doctype": "Profile Finish",
					"finish_code": "TEST-GREY",
					"finish_name": "Test Grey",
					"finish_type": "Powder Coat",
					"color": "#8a8f98",
				}
			).insert(ignore_permissions=True)
		if not frappe.db.exists("Supplier", "Test Glass Co"):
			supplier_group = (
				"Glass"
				if frappe.db.exists("Supplier Group", "Glass")
				else frappe.get_all("Supplier Group", pluck="name", limit=1)[0]
			)
			frappe.get_doc(
				{
					"doctype": "Supplier",
					"supplier_name": "Test Glass Co",
					"supplier_group": supplier_group,
				}
			).insert(ignore_permissions=True)
		glasses = frappe.get_all(
			"Fenestration Glass",
			filters={"thickness_mm": (">", 0)},
			fields=["name", "thickness_mm"],
			limit=5,
		)
		self.assertTrue(glasses, "Expected at least one Fenestration Glass with thickness_mm > 0")
		glass_a = glasses[0]
		other_glass = next(
			(g for g in glasses if abs(float(g["thickness_mm"]) - float(glass_a["thickness_mm"])) > 0.1),
			None,
		)

		proj = frappe.get_doc(
			{
				"doctype": "Fenestration Project",
				"project_title": "Project Defaults Spec",
				"default_series_version": self.version,
			}
		).insert(ignore_permissions=True)

		saved = update_project_defaults(
			project=proj.name,
			default_finish="TEST-GREY",
			default_glass_supplier="Test Glass Co",
			default_glass_thickness=glass_a["thickness_mm"],
			default_glass=glass_a["name"],
		)
		self.assertEqual(saved["default_finish"], "TEST-GREY")
		self.assertEqual(saved["default_glass_supplier"], "Test Glass Co")
		self.assertEqual(saved["default_glass"], glass_a["name"])
		self.assertAlmostEqual(float(saved["default_glass_thickness"]), float(glass_a["thickness_mm"]))

		got = get_project_defaults(proj.name)
		self.assertEqual(got["default_finish"], "TEST-GREY")
		self.assertEqual(got["default_glass"], glass_a["name"])

		dup = duplicate_project(proj.name)
		dup_got = get_project_defaults(dup["name"])
		self.assertEqual(dup_got["default_finish"], "TEST-GREY")
		self.assertEqual(dup_got["default_glass_supplier"], "Test Glass Co")
		self.assertEqual(dup_got["default_glass"], glass_a["name"])

		# Mismatched thickness and glass raises ValidationError
		mismatch_thk = float(glass_a["thickness_mm"]) + 2.0
		with self.assertRaises(frappe.ValidationError):
			update_project_defaults(
				project=proj.name,
				default_glass_thickness=mismatch_thk,
				default_glass=glass_a["name"],
			)

		# Changing thickness alone (default_glass omitted) clears incompatible stored default_glass
		if other_glass:
			partial_changed = update_project_defaults(
				project=proj.name,
				default_glass_thickness=other_glass["thickness_mm"],
			)
			self.assertEqual(partial_changed["default_glass"], "")
			update_project_defaults(
				project=proj.name,
				default_glass_thickness=glass_a["thickness_mm"],
				default_glass=glass_a["name"],
			)

		# Clearing thickness alone (default_glass omitted) clears stored default_glass cleanly
		cleared = update_project_defaults(
			project=proj.name,
			default_glass_thickness="",
		)
		self.assertIsNone(cleared["default_glass_thickness"])
		self.assertEqual(cleared["default_glass"], "")
		self.assertEqual(cleared["default_finish"], "TEST-GREY")



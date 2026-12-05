import json

import frappe
from frappe.tests import IntegrationTestCase

from onebook_fenestration.api.settings import (
	create_price_structure,
	delete_price_structure,
	get_global_settings,
	list_price_structures,
	preview_price_structure,
	save_global_settings,
	save_price_structure,
)
from onebook_fenestration.setup.install import after_migrate


class TestSettingsAndPriceStructure(IntegrationTestCase):
	def setUp(self):
		after_migrate()

	def test_global_settings_read_and_write(self):
		initial = get_global_settings()
		self.assertTrue(initial["ok"])
		self.assertIn("default_price_structure", initial["settings"])
		self.assertGreaterEqual(initial["summary"]["price_structures_count"], 1)

		updated = save_global_settings(
			json.dumps(
				{
					"cut_kerf_mm": 8.5,
					"bar_trim_mm": 25.0,
					"min_rest_mm": 450.0,
				}
			)
		)
		self.assertTrue(updated["ok"])
		self.assertEqual(updated["settings"]["cut_kerf_mm"], 8.5)
		self.assertEqual(updated["settings"]["bar_trim_mm"], 25.0)
		self.assertEqual(updated["settings"]["min_rest_mm"], 450.0)

		bad = save_global_settings({"cut_kerf_mm": -1})
		self.assertFalse(bad["ok"])

	def test_create_edit_preview_rename_rollback_and_delete(self):
		created = create_price_structure("Test Dealer Tier", template="dealer_price", is_default=0)
		self.assertTrue(created["ok"])
		ps = created["structure"]
		self.assertEqual(ps["structure_name"], "Test Dealer Tier")
		self.assertTrue(any(not h["include_in_total"] for h in ps["heads"]))
		self.assertTrue(any(h["key"] == "dealer_margin" for h in ps["heads"]))

		# Rename paired with invalid head MUST roll back atomically (no partial rename committed)
		bad_rename = save_price_structure(
			"Test Dealer Tier",
			[{"key": "bad_head", "label": "Bad Head", "calc": "Formula", "formula": "missing_var + 1"}],
			is_default=0,
			new_name="Should Not Exist Tier",
		)
		self.assertFalse(bad_rename["ok"])
		self.assertTrue(frappe.db.exists("Price Structure", "Test Dealer Tier"))
		self.assertFalse(frappe.db.exists("Price Structure", "Should Not Exist Tier"))

		# Preview unsaved heads with reporting element + Percentage + Decrease discount
		draft_heads = list(ps["heads"]) + [
			{
				"key": "special_discount",
				"label": "Special Discount",
				"calc": "Percentage",
				"rate": 10,
				"base": "dealer_margin",
				"include_in_total": 1,
				"affect_on_total": "Decrease",
				"visibility": "Show in Quote Summary",
				"roles": ["System Manager", "Sales Manager"],
			}
		]
		preview = preview_price_structure(draft_heads)
		self.assertTrue(preview["ok"])
		lines = {line["key"]: line for line in preview["lines"]}
		self.assertFalse(lines["subtotal_labour"]["include_in_total"])
		self.assertGreater(lines["dealer_margin"]["amount"], 0)
		self.assertLess(lines["special_discount"]["amount"], 0)
		expected_unit = round(
			sum(line["amount"] for line in preview["lines"] if line["include_in_total"]), 2
		)
		self.assertEqual(preview["unit_price"], expected_unit)

		# Save with rename + set as default -> syncs Fenestration Settings
		saved = save_price_structure(
			"Test Dealer Tier",
			draft_heads,
			is_default=1,
			new_name="Test Dealer Tier v2",
		)
		self.assertTrue(saved["ok"])
		self.assertEqual(saved["structure"]["name"], "Test Dealer Tier v2")
		self.assertEqual(
			frappe.db.get_single_value("Fenestration Settings", "default_price_structure"),
			"Test Dealer Tier v2",
		)

		# Unsetting is_default on the active default is rejected cleanly
		unset_fail = save_price_structure("Test Dealer Tier v2", draft_heads, is_default=0)
		self.assertFalse(unset_fail["ok"])

		# Cannot delete current default via API or Desk on_trash
		blocked = delete_price_structure("Test Dealer Tier v2")
		self.assertFalse(blocked["ok"])
		with self.assertRaises(frappe.ValidationError):
			frappe.delete_doc("Price Structure", "Test Dealer Tier v2")

		# Restore Standard as default, then delete test structure
		save_global_settings({"default_price_structure": "Standard"})
		deleted = delete_price_structure("Test Dealer Tier v2")
		self.assertTrue(deleted["ok"])
		self.assertFalse(frappe.db.exists("Price Structure", "Test Dealer Tier v2"))

	def test_identifier_safety_dry_run_and_permission_boundaries(self):
		listed = list_price_structures()
		self.assertTrue(listed["ok"])
		self.assertTrue(any(v["key"] == "profile_cost" for v in listed["reserved_variables"]))
		self.assertEqual(len(listed["preset_templates"]), 3)

		# Python keywords, dunders, and ALLOWED_FUNCTIONS are rejected cleanly
		for bad_key in ("for", "__builtins__", "round", "min"):
			bad = preview_price_structure(
				[{"key": bad_key, "label": "Invalid Key", "calc": "Fixed", "rate": 10}]
			)
			self.assertFalse(bad["ok"], bad_key)

		# Broken formula behind inactive condition still caught by preview dry-run
		bad_inactive = preview_price_structure(
			[
				{
					"key": "wood_custom",
					"label": "Wood Custom",
					"calc": "Formula",
					"formula": "unknown_xyz + 1",
					"condition": "finish_type == 'Wood'",
					"include_in_total": 1,
				}
			],
			finish_type="Powder Coat",
		)
		self.assertFalse(bad_inactive["ok"])

		# Duplicate base keys in Percentage only count once
		dedup = preview_price_structure(
			[
				{"key": "base_fee", "label": "Base Fee", "calc": "Fixed", "rate": 100},
				{
					"key": "pct_fee",
					"label": "Pct Fee",
					"calc": "Percentage",
					"rate": 10,
					"base": "base_fee,base_fee",
				},
			]
		)
		self.assertTrue(dedup["ok"])
		self.assertEqual(dedup["unit_price"], 110.0)

		# Permission checks: create/find a Sales User (read-only on Settings & Price Structure)
		sales_email = "test_sales_settings_perm@example.com"
		if not frappe.db.exists("User", sales_email):
			frappe.get_doc(
				{
					"doctype": "User",
					"email": sales_email,
					"first_name": "Sales",
					"send_welcome_email": 0,
					"roles": [{"role": "Sales User"}],
				}
			).insert(ignore_permissions=True)

		prev_user = frappe.session.user
		try:
			frappe.set_user(sales_email)
			self.assertTrue(get_global_settings()["ok"])
			self.assertTrue(list_price_structures()["ok"])
			with self.assertRaises(frappe.PermissionError):
				save_global_settings({"cut_kerf_mm": 5})
			with self.assertRaises(frappe.PermissionError):
				create_price_structure("Unauthorized Tier")
			with self.assertRaises(frappe.PermissionError):
				preview_price_structure([{"key": "a", "label": "A", "calc": "Fixed", "rate": 10}])
		finally:
			frappe.set_user(prev_user)

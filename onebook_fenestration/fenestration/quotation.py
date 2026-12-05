import hashlib
import json
import re

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, nowdate

from onebook_fenestration.engine.layout import layout
from onebook_fenestration.fenestration.doctype.fenestration_project.fenestration_project import (
	default_company,
)
from onebook_fenestration.fenestration.quote_party import (
	company_address,
	customer_addresses,
	deal_addresses,
	gst_template,
	is_export,
	tax_address,
)
from onebook_fenestration.fenestration.sharing import resolve_project_partner_type
from onebook_fenestration.series_studio.snapshot import get_snapshot

WINDOW_ITEM = "FEN-WINDOW"
TRANSPORT_ITEM = "FEN-TRANSPORT"
DEFAULT_TERMS = "Hilux Standard Terms"
DEFAULT_LETTER_HEAD = "Company Letterhead"
QUOTE_VALIDITY_DAYS = 10
# Party-derived fields ERPNext and india_compliance only fill when empty; cleared so a requote re-derives them.
PARTY_FIELDS = (
	"customer_name",
	"customer_address",
	"address_display",
	"shipping_address_name",
	"shipping_address",
	"contact_person",
	"contact_display",
	"contact_email",
	"contact_mobile",
	"contact_phone",
	"contact_designation",
	"contact_department",
	"customer_group",
	"territory",
	"tax_category",
	"tax_id",
	"payment_terms_template",
	"sales_partner",
	"commission_rate",
	"billing_address_gstin",
	"gst_category",
	"place_of_supply",
	"crm_deal",
	"fen_deal_name",
)
DESIGN_FIELDS = (
	"name",
	"design_ref",
	"design_name",
	"qty",
	"unit_price",
	"area_sqft",
	"finish",
	"series_version",
	"design_json",
	"price_structure",
	"pricing_json",
	"error_count",
	"pricing_warning_count",
	"result_json",
)


class QuoteNotReady(frappe.ValidationError):
	"""The project fails the quotable gate; the message says what to fix."""


def reprice_project(project: str) -> dict:
	"""Re-price every active design of the project from current Item Prices; one bad design does not stop the rest."""
	frappe.has_permission("Fenestration Project", "write", project, throw=True)
	names = frappe.get_all(
		"Window Design",
		{"project": project, "superseded_by": ("is", "not set")},
		pluck="name",
		order_by="design_ref",
	)
	repriced, failed = 0, []
	for name in names:
		try:
			frappe.get_doc("Window Design", name).reprice()
			repriced += 1
		except frappe.ValidationError as exc:
			frappe.clear_messages()
			failed.append({"design": name, "message": str(exc)})
	return {"repriced": repriced, "failed": failed}


def make_quotation(project: str) -> str:
	"""Build (or rebuild the draft of) the project's ERPNext Quotation; returns its name."""
	frappe.has_permission("Fenestration Project", "write", project, throw=True)
	project_doc = frappe.get_doc("Fenestration Project", project)
	saved_company = project_doc.company or default_company()
	project_doc.company = saved_company
	if not project_doc.customer and project_doc.get("crm_deal"):
		from onebook_fenestration.crm.quotation import _ensure_customer_for_won_deal, sync_projects_from_deal

		deal_name = project_doc.crm_deal
		if frappe.db.exists("DocType", "CRM Deal") and frappe.db.exists("CRM Deal", deal_name):
			deal_doc = frappe.get_doc("CRM Deal", deal_name)
			customer = _ensure_customer_for_won_deal(deal_doc)
			sync_projects_from_deal(deal_name, customer=customer)
			project_doc.reload()
			project_doc.company = project_doc.company or saved_company
	quotation = _target_quotation(project_doc)
	if quotation.is_new():
		frappe.has_permission("Quotation", "create", throw=True)
	else:
		frappe.has_permission("Quotation", "write", doc=quotation, throw=True)
	designs = current_designs(project, DESIGN_FIELDS)
	check_quotable(project_doc, designs)

	frappe.db.savepoint("fen_make_quotation")
	try:
		QuotationBuilder(project_doc, quotation).build(designs)
		project_doc.db_set("quotation", quotation.name)
	except Exception:
		frappe.db.rollback(save_point="fen_make_quotation")
		raise
	return quotation.name


def current_designs(project: str, fields) -> list:
	"""The project's designs that a copy has not superseded, ordered cleanly."""
	req_fields = list(fields)
	has_col = frappe.db.has_column("Window Design", "design_order")
	if has_col and "design_order" not in req_fields:
		req_fields.append("design_order")
	if "design_ref" not in req_fields:
		req_fields.append("design_ref")
	rows = frappe.get_all(
		"Window Design",
		{"project": project, "superseded_by": ("is", "not set")},
		req_fields,
		order_by="design_ref asc",
	)
	if has_col:
		rows = sorted(
			rows,
			key=lambda r: (
				0 if int(r.get("design_order") or 0) > 0 else 1,
				int(r.get("design_order") or 0),
				tuple(
					(0, int(tok)) if tok.isdigit() else (1, tok.lower())
					for tok in re.split(r"(\d+)", str(r.get("design_ref") or ""))
					if tok
				),
				str(r.get("design_ref") or ""),
			),
		)
	return rows


def quote_status(project: str) -> dict:
	frappe.has_permission("Fenestration Project", "read", project, throw=True)
	proj_fields = ["quotation", "customer"]
	if frappe.db.has_column("Fenestration Project", "crm_deal"):
		proj_fields.append("crm_deal")
	proj_row = frappe.db.get_value("Fenestration Project", project, proj_fields, as_dict=True) or frappe._dict()
	deal_info = {}
	if proj_row.get("crm_deal"):
		from onebook_fenestration.crm.quotation import get_deal_display_details

		deal_info = get_deal_display_details(proj_row.get("crm_deal"))
		if not deal_info:
			deal_info = {
				"crm_deal": proj_row.get("crm_deal"),
				"deal_organization": "",
				"deal_lead_name": "",
				"deal_display_name": proj_row.get("crm_deal"),
			}

	name = proj_row.get("quotation")
	if not name or not frappe.has_permission("Quotation", "read", name):
		return {"quotation": None, **deal_info}
	fields = (
		"docstatus",
		"status",
		"grand_total",
		"rounded_total",
		"rounding_adjustment",
		"disable_rounded_total",
		"net_total",
		"total_taxes_and_charges",
	)
	values = frappe.db.get_value("Quotation", name, fields, as_dict=True)
	if not values:
		return {"quotation": None, **deal_info}
	disable_rt = cint(values.pop("disable_rounded_total", 0))
	rounding_adj = flt(values.pop("rounding_adjustment", 0))
	if values.rounded_total is None or disable_rt or (
		flt(values.rounded_total) == 0 and flt(values.grand_total) != 0 and rounding_adj == 0
	):
		values["rounded_total"] = values.grand_total
	stale = _staleness(project, name)
	return {"quotation": name, **values, "stale": stale, "is_stale": _is_stale(stale), **deal_info}


def design_hash(design) -> str:
	"""Short fingerprint of what a quotation line was priced from; a different value later means the line is stale."""
	spec = design.design_json
	payload = {
		"design_json": json.loads(spec) if isinstance(spec, str) else spec,
		"series_version": design.series_version,
		"finish": design.finish,
		"price_structure": design.price_structure,
		"unit_price": flt(design.unit_price),
	}
	return hashlib.sha1(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()[:16]


def _staleness(project: str, quotation: str) -> dict:
	"""How the project's designs and transport differ from what the quotation was built from."""
	lines = frappe.get_all(
		"Quotation Item",
		{"parent": quotation, "parenttype": "Quotation"},
		["item_code", "item_name", "qty", "amount", "fen_window_design", "fen_design_hash"],
		order_by="idx",
	)
	partner_type = (
		frappe.db.get_value("Quotation", quotation, "fen_partner_type")
		if frappe.db.has_column("Quotation", "fen_partner_type")
		else None
	)
	designs = current_designs(project, DESIGN_FIELDS)
	if partner_type == "Fabrication Partner":
		transport = sum(flt(line.amount) for line in lines if line.item_code == TRANSPORT_ITEM)
		project_transport = flt(frappe.db.get_value("Fenestration Project", project, "transport_charges"))
		return {
			"changed": [],
			"added": [],
			"removed": [],
			"transport_changed": abs(transport - project_transport) > 0.005,
			"order_changed": False,
		}
	by_name = {design.name: design for design in designs}
	quoted = {line.fen_window_design for line in lines if line.fen_window_design}
	# Deleting a design on a draft clears the line's link, so an unlinked window line also means "removed";
	# so does a line whose design a copy has superseded.
	removed = [
		line.item_name
		for line in lines
		if line.item_code == WINDOW_ITEM and line.fen_window_design not in by_name
	]
	changed = [
		by_name[line.fen_window_design].design_ref
		for line in lines
		if line.fen_window_design in by_name
		and (
			(line.fen_design_hash and line.fen_design_hash != design_hash(by_name[line.fen_window_design]))
			or abs(flt(line.qty) - flt(by_name[line.fen_window_design].qty)) > 1e-6
		)
	]
	transport = sum(flt(line.amount) for line in lines if line.item_code == TRANSPORT_ITEM)
	project_transport = flt(frappe.db.get_value("Fenestration Project", project, "transport_charges"))
	quoted_seq = [line.fen_window_design for line in lines if line.item_code == WINDOW_ITEM and line.fen_window_design]
	current_seq = [design.name for design in designs]
	order_changed = bool(quoted_seq and len(quoted_seq) == len(current_seq) and set(quoted_seq) == set(current_seq) and quoted_seq != current_seq)
	return {
		"changed": changed,
		"added": [design.design_ref for design in designs if design.name not in quoted],
		"removed": removed,
		"transport_changed": abs(transport - project_transport) > 0.005,
		"order_changed": order_changed,
	}


def _is_stale(stale: dict) -> bool:
	return bool(
		stale["changed"]
		or stale["added"]
		or stale["removed"]
		or stale["transport_changed"]
		or stale.get("order_changed")
	)


def check_quotable(project, designs: list[dict]) -> None:
	if not project.get("crm_deal") and not project.customer:
		raise QuoteNotReady(_("Set a customer on the project"))
	if not project.company:
		raise QuoteNotReady(_("Set a company on the project"))
	if not company_address(project.company):
		raise QuoteNotReady(_("Add your company address (with GSTIN) before quoting"))
	if not designs:
		raise QuoteNotReady(_("Add at least one window design"))
	problems = []
	for design in designs:
		reasons = [_("errors")] if cint(design.error_count) else []
		if cint(design.pricing_warning_count):
			reasons.append(_("missing prices") + _missing_items_suffix(design))
		if glasses := _ungasketed_glasses(design):
			reasons.append(_("missing glazing gasket for glass {0}").format(", ".join(glasses)))
		if reasons:
			problems.append(f"{design.design_ref} ({', '.join(reasons)})")
	if problems:
		raise QuoteNotReady(_("Fix these designs before quoting: {0}").format(", ".join(problems)))


def _ungasketed_glasses(design) -> list[str]:
	"""Glass codes of the design's stored no_glazing_gasket issues, in first-seen order."""
	result = json.loads(design.result_json or "{}")
	codes = [
		issue["message"].rsplit(" for glass ", 1)[-1]  # "F1-S1: no glazing gasket rule for glass 8LAM"
		for issue in result.get("issues", [])
		if issue.get("code") == "no_glazing_gasket"
	]
	return list(dict.fromkeys(codes))


def _missing_items_suffix(design) -> str:
	""" ": G21, G23" from the design's no_rate pricing issues, or "" when none are recorded."""
	pricing = json.loads(design.pricing_json or "{}")
	codes = [
		issue["message"].removesuffix(": no rate").split(" (")[0]  # "G21 (Price List): no rate"
		for issue in pricing.get("issues", [])
		if issue.get("code") == "no_rate"
	]
	return f": {', '.join(codes)}" if codes else ""


def _target_quotation(project):
	"""The project's draft Quotation to update in place; a new one when it is missing, submitted or cancelled."""
	if project.quotation and frappe.db.get_value("Quotation", project.quotation, "docstatus") == 0:
		return frappe.get_doc("Quotation", project.quotation)
	return frappe.new_doc("Quotation")


class QuotationBuilder:
	def __init__(self, project, quotation):
		self.project = project
		self.quotation = quotation
		self.partner_type = resolve_project_partner_type(project)

	def build(self, designs: list[dict]) -> None:
		self.set_header()
		self.quotation.set("items", [])
		if self.partner_type == "Fabrication Partner":
			self._add_material_supply_lines()
		else:
			for design in designs:
				self.add_line(
					WINDOW_ITEM,
					design.qty,
					design.unit_price,
					design_line_text(design),
					design.name,
					design_hash(design),
				)
		if flt(self.project.transport_charges) > 0:
			self.add_line(
				TRANSPORT_ITEM,
				1,
				self.project.transport_charges,
				text=(_("Transportation"), _("Transportation & Delivery Charges")),
			)
		self.set_taxes()
		if not (self.quotation.get("address_display") or "").strip() and (
			self.project.get("site_address") or ""
		).strip():
			self.quotation.address_display = self.project.site_address.strip()
		self.quotation.save()

	def _add_material_supply_lines(self) -> None:
		"""Fabrication Partners buy raw aluminium frames & materials only (no Hilux fabrication/installation labour)."""
		from onebook_fenestration.production import takeoff

		tree = takeoff.project_material_tree(self.project.name)
		summary = tree.get("summary") or {}
		rows = takeoff._select_summary_rows(summary, "all")
		if not rows:
			raise QuoteNotReady(_("No raw aluminium profiles or materials found in project BOM takeoff."))

		price_list = (
			frappe.db.get_single_value("Fenestration Settings", "cost_price_list") or "Standard Selling"
		)
		missing_items = []
		for row in rows:
			item_code = row.get("item_code")
			if not item_code or not frappe.db.exists("Item", item_code):
				missing_items.append(row.get("label") or item_code or _("Unknown material"))
				continue
			rate = _material_supply_rate(item_code, price_list)
			self.add_line(
				item_code,
				row["qty"],
				rate,
				text=(row.get("label") or item_code, row.get("description") or item_code),
				uom=row.get("uom") or "Nos",
			)

		if missing_items:
			raise QuoteNotReady(
				_("Link ERP Items for these materials before quoting: {0}").format(
					", ".join(dict.fromkeys(missing_items))
				)
			)
		if not self.quotation.items:
			raise QuoteNotReady(
				_("No ERP Items linked to the project's profiles/materials for material quoting.")
			)

	def set_header(self):
		quotation, project = self.quotation, self.project
		today = nowdate()
		if not quotation.is_new():
			for fieldname in PARTY_FIELDS:
				if quotation.meta.has_field(fieldname):
					quotation.set(fieldname, None)
			if quotation.meta.has_field("payment_schedule"):
				quotation.set("payment_schedule", [])
		deal_name = (project.get("crm_deal") or "").strip()
		has_deal = bool(
			deal_name
			and frappe.db.exists("DocType", "CRM Deal")
			and frappe.db.exists("CRM Deal", deal_name)
		)
		deal_row = (
			frappe.db.get_value(
				"CRM Deal",
				deal_name,
				["organization", "lead_name", "contact", "email", "mobile_no", "phone"],
				as_dict=True,
			)
			if has_deal
			else None
		)
		billing, shipping = (None, None)
		if project.customer:
			billing, shipping = customer_addresses(project.customer)
		if has_deal and (not billing and not shipping):
			deal_billing, deal_shipping = deal_addresses(
				deal_name, deal_row.get("organization") if deal_row else None
			)
			billing = billing or deal_billing
			shipping = shipping or deal_shipping

		header = {
			"company": project.company,
			# A customer's own currency must not leak in: design prices are in company currency.
			"currency": frappe.get_cached_value("Company", project.company, "default_currency"),
			"conversion_rate": 1,
			"plc_conversion_rate": 1,
			"quotation_to": "CRM Deal" if has_deal else "Customer",
			"party_name": deal_name if has_deal else project.customer,
			"customer_address": billing,
			"shipping_address_name": shipping,
			"ignore_pricing_rule": 1,
			"transaction_date": today,
			"valid_till": add_days(today, QUOTE_VALIDITY_DAYS),
			"fen_project": project.name,
		}
		if quotation.meta.has_field("fen_partner_type"):
			header["fen_partner_type"] = self.partner_type
		if deal_name:
			if quotation.meta.has_field("crm_deal"):
				header["crm_deal"] = deal_name
			deal_title = (
				(deal_row.get("organization") or deal_row.get("lead_name") or deal_name)
				if deal_row
				else deal_name
			)
			header["customer_name"] = deal_title
			if quotation.meta.has_field("fen_deal_name"):
				header["fen_deal_name"] = str(deal_title)[:140]
		quotation.update(header)
		_hydrate_deal_party_details(quotation, project, has_deal, deal_name, deal_row, today, billing, shipping)
		if frappe.db.exists("Letter Head", DEFAULT_LETTER_HEAD):
			quotation.letter_head = DEFAULT_LETTER_HEAD
		terms = project.terms or (
			DEFAULT_TERMS if frappe.db.exists("Terms and Conditions", DEFAULT_TERMS) else None
		)
		if terms:
			from erpnext.setup.doctype.terms_and_conditions.terms_and_conditions import (
				get_terms_and_conditions,
			)

			quotation.tc_name = terms
			quotation.terms = get_terms_and_conditions(terms, quotation.as_dict())
		else:
			quotation.tc_name = None
			quotation.terms = None

	def add_line(self, item_code, qty, rate, text=None, design=None, hash_=None, uom="Nos"):
		# price_list_rate pinned to the rate so an Item Price on the generic item never overrides it
		row = {"item_code": item_code, "qty": qty, "rate": rate, "price_list_rate": rate, "uom": uom}
		if text:
			row.update(item_name=text[0], description=text[1])
		if design:
			row.update(fen_window_design=design, fen_design_hash=hash_)
		self.quotation.append("items", row)

	def set_taxes(self):
		"""Choose the GST template; ERPNext loads its rows and india_compliance validates them against the place of supply."""
		address = tax_address(self.quotation.customer_address, self.quotation.shipping_address_name)
		template = (
			gst_template(self.project.company, self.project.customer, address)
			if (self.project.customer or address)
			else None
		)
		if template and frappe.db.exists("Sales Taxes and Charges Template", {"name": template, "disabled": 0}):
			self.quotation.taxes_and_charges = template
		else:
			self.quotation.taxes_and_charges = (
				frappe.db.get_value(
					"Sales Taxes and Charges Template",
					{"company": self.project.company, "is_default": 1, "disabled": 0},
					"name",
				)
				or None
			)
		if self.quotation.meta.has_field("is_export_with_gst"):
			# The quote shows IGST for SEZ/Overseas; india_compliance rejects GST rows on exports under LUT.
			self.quotation.is_export_with_gst = int(is_export(self.project.customer, address))
		self.quotation.set("taxes", [])
		self.quotation.run_method("set_missing_values")
		self.quotation.calculate_taxes_and_totals()


def _hydrate_deal_party_details(quotation, project, has_deal: bool, deal_name: str, deal_row, today: str, billing, shipping) -> None:
	"""Fill address display, contact details, and GST/party metadata for CRM Deal Quotations."""
	from erpnext.accounts.party import _get_party_details, render_address
	from frappe.contacts.doctype.contact.contact import get_default_contact

	if project.customer:
		party_details = _get_party_details(
			project.customer,
			ignore_permissions=True,
			doctype="Quotation",
			company=project.company,
			posting_date=today,
			party_address=billing,
			shipping_address=shipping,
		)
		for protected in (
			"quotation_to",
			"party_name",
			"customer_name",
			"currency",
			"conversion_rate",
			"plc_conversion_rate",
			"taxes_and_charges",
			"taxes",
			"selling_price_list",
			"price_list_currency",
			"tc_name",
			"terms",
		):
			party_details.pop(protected, None)
		if not quotation.meta.has_field("sales_team"):
			party_details.pop("sales_team", None)
		quotation.update_if_missing(party_details)

	if not has_deal:
		return

	if quotation.get("customer_address") and not (quotation.get("address_display") or "").strip():
		quotation.address_display = render_address(quotation.customer_address, check_permissions=False) or ""
	if quotation.get("shipping_address_name") and not (quotation.get("shipping_address") or "").strip():
		quotation.shipping_address = render_address(quotation.shipping_address_name, check_permissions=False) or ""

	primary_row = None
	if frappe.db.exists("DocType", "CRM Contacts"):
		rows = frappe.get_all(
			"CRM Contacts",
			filters={"parent": deal_name, "parenttype": "CRM Deal"},
			fields=["contact", "full_name", "email", "mobile_no", "phone"],
			order_by="is_primary desc, idx asc",
			limit=1,
		)
		primary_row = rows[0] if rows else None

	contact_name = (
		quotation.get("contact_person")
		or (primary_row and primary_row.get("contact"))
		or (deal_row and deal_row.get("contact"))
	)
	if not contact_name:
		org = deal_row.get("organization") if deal_row else None
		contact_name = get_default_contact("CRM Deal", deal_name) or (
			org and get_default_contact("CRM Organization", org)
		)
	contact_fields = None
	if contact_name and frappe.db.exists("Contact", contact_name):
		contact_fields = frappe.db.get_value(
			"Contact",
			contact_name,
			[
				"name as contact_person",
				"full_name as contact_display",
				"email_id as contact_email",
				"mobile_no as contact_mobile",
				"phone as contact_phone",
				"designation as contact_designation",
				"department as contact_department",
			],
			as_dict=True,
		)

	contact_sources = (
		contact_fields,
		primary_row
		and {
			"contact_display": primary_row.get("full_name"),
			"contact_email": primary_row.get("email"),
			"contact_mobile": primary_row.get("mobile_no"),
			"contact_phone": primary_row.get("phone"),
		},
		deal_row
		and {
			"contact_display": deal_row.get("lead_name"),
			"contact_email": deal_row.get("email"),
			"contact_mobile": deal_row.get("mobile_no"),
			"contact_phone": deal_row.get("phone"),
		},
	)
	for source in contact_sources:
		if not source:
			continue
		for fieldname, raw_val in source.items():
			if not quotation.meta.has_field(fieldname):
				continue
			if (quotation.get(fieldname) or "").strip():
				continue
			val = raw_val.strip() if isinstance(raw_val, str) else raw_val
			if val:
				quotation.set(fieldname, val)


def design_line_text(design) -> tuple[str, str]:
	"""(item_name, description) for a design line: "W01 — 2 sash" and a one-line spec."""
	spec = json.loads(design.design_json) if isinstance(design.design_json, str) else design.design_json
	cells, _bars = layout(spec)
	snapshot = get_snapshot(design.series_version)
	glass_codes = dict.fromkeys(cell.node["glass"] for cell in cells if cell.node.get("glass"))
	glasses = [snapshot.glasses[code].name if code in snapshot.glasses else code for code in glass_codes]
	finish = frappe.db.get_value("Profile Finish", design.finish, "finish_name") or design.finish
	parts = [
		f"{spec['width']:g} × {spec['height']:g} mm",  # noqa: RUF001
		frappe.db.get_value("Series Version", design.series_version, "series"),
		finish,
		", ".join(glasses),
		f"{flt(design.area_sqft):g} sq.ft",
	]
	item_name = f"{design.design_ref} — {design.design_name or _typology(cells)}"
	return item_name, " · ".join(part for part in parts if part)


def _typology(cells) -> str:
	counts = {}
	for cell in cells:
		counts[cell.node["type"]] = counts.get(cell.node["type"], 0) + 1
	return " + ".join(f"{count} {kind}" for kind, count in counts.items())


def _material_supply_rate(item_code: str, preferred_price_list: str | None = None) -> float:
	for pl in dict.fromkeys(p for p in (preferred_price_list, "Standard Selling", "Standard Buying") if p):
		rate = frappe.db.get_value(
			"Item Price",
			{"item_code": item_code, "price_list": pl},
			"price_list_rate",
			order_by="modified desc",
		)
		if flt(rate) > 0:
			return flt(rate)
	item_rates = frappe.db.get_value("Item", item_code, ["standard_rate", "valuation_rate"], as_dict=True)
	if item_rates:
		return flt(item_rates.standard_rate or item_rates.valuation_rate)
	return 0.0

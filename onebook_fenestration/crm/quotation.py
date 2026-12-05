"""CRM Deal <-> Fenestration Project linkage, Won deal customer sync, and project-backed deal quotations."""

from urllib.parse import quote

import frappe
from frappe import _
from frappe.utils import flt

VALID_PARTNER_TYPES = ("Dealer", "Fabrication Partner", "Own Client")
PARTNER_TYPE_CUSTOMER_GROUPS = {
	"Dealer": "Dealers",
	"Fabrication Partner": "Fabrication Partners",
	"Own Client": "Own Clients",
}
QUOTATION_LIST_FIELDS = [
	"name",
	"status",
	"docstatus",
	"grand_total",
	"rounded_total",
	"currency",
	"transaction_date",
	"valid_till",
	"fen_project",
	"party_name",
	"customer_name",
]


def _deal_display_name(deal) -> str:
	if not deal:
		return ""
	return deal.get("organization") or deal.get("lead_name") or deal.get("name") or ""


def get_deal_display_details(crm_deal: str | None) -> dict:
	"""Return CRM Deal display fields (`organization`, `lead_name`, `deal_display_name`) cleanly."""
	if (
		not crm_deal
		or not isinstance(crm_deal, str)
		or not frappe.db.exists("DocType", "CRM Deal")
		or not frappe.db.exists("CRM Deal", crm_deal)
	):
		return {}
	deal = frappe.db.get_value(
		"CRM Deal", crm_deal, ["name", "organization", "lead_name"], as_dict=True
	)
	if not deal:
		return {}
	org = (deal.get("organization") or "").strip()
	lead_name = (deal.get("lead_name") or "").strip()
	return {
		"crm_deal": deal.name,
		"deal_organization": org,
		"deal_lead_name": lead_name,
		"deal_display_name": org or lead_name or deal.name,
	}


def ensure_crm_deal_quotation_customer_name(doc, method=None) -> None:
	"""Preserve Deal display name on Quotation.customer_name when CRM Deal lacks organization."""
	if doc.get("quotation_to") != "CRM Deal" or not doc.get("party_name"):
		return
	if (doc.get("customer_name") or "").strip():
		return
	details = get_deal_display_details(doc.party_name)
	label = details.get("deal_display_name") or doc.party_name
	if label:
		doc.customer_name = label


def _has_customer_dynamic_link(parenttype: str, parent: str | None, customer: str) -> bool:
	if not parent:
		return False
	return bool(
		frappe.db.exists(
			"Dynamic Link",
			{
				"parenttype": parenttype,
				"parent": parent,
				"link_doctype": "Customer",
				"link_name": customer,
			},
		)
	)


def ensure_sales_order_customer(doc, src, throw: bool = True) -> bool:
	"""Resolve or convert Customer from a CRM Deal Quotation onto a Sales Order before insert."""
	if src.get("quotation_to") != "CRM Deal":
		return True

	customer = doc.get("customer")
	if not customer:
		crm_deal = src.get("crm_deal") or src.get("party_name")
		if crm_deal and frappe.db.exists("DocType", "CRM Deal") and frappe.db.exists("CRM Deal", crm_deal):
			customer = resolve_customer_for_deal(crm_deal)
			if not customer:
				try:
					from crm.fcrm.doctype.erpnext_crm_settings.erpnext_crm_settings import (
						check_customer_for_deal,
					)

					customer = check_customer_for_deal(crm_deal)
				except Exception:
					frappe.clear_messages()
			if customer:
				sync_projects_from_deal(crm_deal, customer=customer)
		if not customer:
			if throw:
				frappe.throw(_("Link or convert a Customer on the Deal before creating a Sales Order."))
			return False
		doc.customer = customer
		if doc.meta.has_field("customer_name"):
			doc.customer_name = frappe.db.get_value("Customer", customer, "customer_name") or customer

	# Drop Deal-sourced contact/address links that are not linked to the resolved Customer
	# so Sales Order.validate_party_address_and_contact() never rejects them.
	if doc.get("contact_person") and not _has_customer_dynamic_link("Contact", doc.get("contact_person"), customer):
		for f in (
			"contact_person",
			"contact_display",
			"contact_email",
			"contact_mobile",
			"contact_phone",
			"contact_designation",
			"contact_department",
		):
			if doc.meta.has_field(f):
				doc.set(f, None)

	if not doc.get("customer_address") or not _has_customer_dynamic_link(
		"Address", doc.get("customer_address"), customer
	):
		doc.customer_address = None
		doc.address_display = None

	if doc.get("shipping_address_name") and not _has_customer_dynamic_link(
		"Address", doc.get("shipping_address_name"), customer
	):
		doc.shipping_address_name = None
		doc.shipping_address = None

	doc.run_method("set_missing_values")
	doc.run_method("calculate_taxes_and_totals")
	return True


def resolve_partner_type(
	deal, customer: str | None = None, override: str | None = None, fallback: str = "Dealer"
) -> str:
	if override in VALID_PARTNER_TYPES:
		return override
	if deal and deal.get("fen_partner_type") in VALID_PARTNER_TYPES:
		return deal.get("fen_partner_type")
	if deal and deal.get("name") and frappe.db.has_column("Fenestration Project", "crm_deal"):
		proj_type = frappe.db.get_value(
			"Fenestration Project",
			{"crm_deal": deal.get("name")},
			"fen_partner_type",
			order_by="modified desc",
		)
		if proj_type in VALID_PARTNER_TYPES:
			return proj_type
	if customer and frappe.db.has_column("Customer", "fen_partner_type"):
		val = frappe.db.get_value("Customer", customer, "fen_partner_type")
		if val in VALID_PARTNER_TYPES:
			return val
	return fallback if fallback in VALID_PARTNER_TYPES else "Dealer"


def sync_customer_partner_type(customer: str | None, partner_type: str) -> None:
	if not customer or not frappe.db.exists("Customer", customer):
		return
	updates = {}
	if frappe.db.has_column("Customer", "fen_partner_type"):
		updates["fen_partner_type"] = partner_type
	target_group = PARTNER_TYPE_CUSTOMER_GROUPS.get(partner_type, "Dealers")
	if frappe.db.exists("Customer Group", target_group):
		updates["customer_group"] = target_group
	if updates:
		frappe.db.set_value("Customer", customer, updates, update_modified=False)


def is_confirmed_deal(deal) -> bool:
	if not deal or not deal.get("status") or not frappe.db.exists("DocType", "CRM Deal Status"):
		return False
	status_type = frappe.get_cached_value("CRM Deal Status", deal.status, "type")
	return status_type == "Won"


def resolve_customer_for_deal(crm_deal: str | None) -> str | None:
	"""Return the ERPNext Customer linked to `crm_deal`, without triggering Customer creation."""
	if not crm_deal or not isinstance(crm_deal, str) or not frappe.db.exists("DocType", "Customer"):
		return None
	if frappe.db.exists("DocType", "CRM Deal") and frappe.db.has_column("CRM Deal", "erpnext_customer"):
		customer = frappe.db.get_value("CRM Deal", crm_deal, "erpnext_customer")
		if customer and frappe.db.exists("Customer", customer):
			return customer
	if frappe.db.has_column("Customer", "crm_deal"):
		customer = frappe.db.exists("Customer", {"crm_deal": crm_deal})
		if customer:
			return customer
	return None


def format_deal_address(crm_deal: str | None) -> str:
	"""Return formatted CRM Organization primary address text for a CRM Deal."""
	if not crm_deal or not frappe.db.exists("DocType", "CRM Deal") or not frappe.db.exists("CRM Deal", crm_deal):
		return ""
	organization = frappe.db.get_value("CRM Deal", crm_deal, "organization")
	if not organization or not frappe.db.exists("DocType", "CRM Organization"):
		return ""
	address_name = frappe.db.get_value("CRM Organization", organization, "address")
	if not address_name or not frappe.db.exists("Address", address_name):
		return ""
	addr = frappe.db.get_value(
		"Address",
		address_name,
		["address_line1", "address_line2", "city", "state", "pincode", "country"],
		as_dict=True,
	)
	if not addr:
		return ""
	parts = [addr.get(k) for k in ("address_line1", "address_line2", "city", "state", "pincode", "country") if addr.get(k)]
	return ", ".join(parts)


def _ensure_customer_for_won_deal(deal) -> str | None:
	customer = resolve_customer_for_deal(deal.name)
	if customer:
		return customer
	if not is_confirmed_deal(deal):
		return None
	try:
		from crm.fcrm.doctype.erpnext_crm_settings.erpnext_crm_settings import check_customer_for_deal

		customer = check_customer_for_deal(deal.name)
	except Exception:
		frappe.clear_messages()
		customer = resolve_customer_for_deal(deal.name)
	return customer


def sync_projects_from_deal(crm_deal: str | None, customer: str | None = None) -> int:
	"""Synchronize Customer ("dealer"), site address, and partner type onto linked Fenestration Projects."""
	if (
		not crm_deal
		or not isinstance(crm_deal, str)
		or not frappe.db.exists("DocType", "CRM Deal")
		or not frappe.db.exists("CRM Deal", crm_deal)
		or not frappe.db.has_column("Fenestration Project", "crm_deal")
	):
		return 0

	project_names = frappe.get_all("Fenestration Project", {"crm_deal": crm_deal}, pluck="name")
	if not project_names:
		return 0

	deal_fields = ["name", "organization", "lead_name", "status"]
	if frappe.db.has_column("CRM Deal", "fen_partner_type"):
		deal_fields.append("fen_partner_type")
	deal = frappe.db.get_value("CRM Deal", crm_deal, deal_fields, as_dict=True)
	if not deal:
		return 0

	resolved_customer = customer or resolve_customer_for_deal(crm_deal)
	address_text = format_deal_address(crm_deal)
	deal_partner = deal.get("fen_partner_type") if deal.get("fen_partner_type") in VALID_PARTNER_TYPES else None

	updated_count = 0
	for proj_name in project_names:
		proj = frappe.get_doc("Fenestration Project", proj_name)
		dirty = False

		if resolved_customer and proj.customer != resolved_customer:
			proj.customer = resolved_customer
			dirty = True

		if address_text and not (proj.site_address or "").strip() and not proj.get("fen_skip_deal_address"):
			proj.site_address = address_text
			dirty = True

		if deal_partner and proj.fen_partner_type != deal_partner:
			proj.fen_partner_type = deal_partner
			dirty = True
		elif proj.fen_partner_type in VALID_PARTNER_TYPES:
			proj.flags.preserve_partner_type = True

		if dirty:
			proj.flags.allow_sharing_field_update = True
			proj.save(ignore_permissions=True)
			updated_count += 1

	return updated_count


def sync_erpnext_crm_settings(doc, method=None) -> None:
	"""Hook on ERPNext CRM Settings on_update: enable CRM sync on same-site and keep form scripts synced."""
	if not doc.get("enabled"):
		return
	if not doc.get("is_erpnext_in_different_site") and frappe.db.exists("DocType", "CRM Settings"):
		if not frappe.db.get_single_value("CRM Settings", "enable_frappe_crm_data_synchronization"):
			frappe.db.set_single_value("CRM Settings", "enable_frappe_crm_data_synchronization", 1)

	from onebook_fenestration.setup.crm import ensure_crm_form_scripts

	ensure_crm_form_scripts()


def sync_customer_partner_type_on_insert(doc, method=None) -> None:
	"""Hook on Customer after_insert: propagate fen_partner_type and sync linked Fenestration Projects."""
	crm_deal = doc.get("crm_deal")
	if (
		not crm_deal
		or not frappe.db.exists("DocType", "CRM Deal")
		or not frappe.db.exists("CRM Deal", crm_deal)
	):
		return
	deal_fields = (
		["name", "fen_partner_type"] if frappe.db.has_column("CRM Deal", "fen_partner_type") else ["name"]
	)
	deal = frappe.db.get_value("CRM Deal", crm_deal, deal_fields, as_dict=True)
	if not deal:
		return
	partner_type = resolve_partner_type(deal, doc.name)
	sync_customer_partner_type(doc.name, partner_type)
	sync_projects_from_deal(crm_deal, customer=doc.name)


def sync_projects_on_customer_link(doc, method=None) -> None:
	"""Hook on Customer on_update: keep linked Fenestration Projects in sync when Deal/Customer changes."""
	crm_deal = doc.get("crm_deal")
	if crm_deal:
		sync_projects_from_deal(crm_deal, customer=doc.name)


def sync_customer_partner_group(doc, method=None) -> None:
	"""Hook on Customer validate: keep customer_group aligned when fen_partner_type is set/changed."""
	partner_type = doc.get("fen_partner_type")
	if partner_type not in VALID_PARTNER_TYPES:
		return
	if not doc.is_new() and not doc.has_value_changed("fen_partner_type"):
		return
	target_group = PARTNER_TYPE_CUSTOMER_GROUPS.get(partner_type)
	if target_group and frappe.db.exists("Customer Group", target_group):
		doc.customer_group = target_group


def sync_projects_on_deal_won(doc, method=None) -> None:
	"""Hook on CRM Deal on_update: when Won or updated, ensure Customer links to all Fenestration Projects."""
	if (
		not doc
		or not isinstance(doc.get("name"), str)
		or not frappe.db.exists("DocType", "CRM Deal")
		or not frappe.db.exists("DocType", "Customer")
	):
		return
	customer = resolve_customer_for_deal(doc.name)
	if not customer and is_confirmed_deal(doc):
		customer = _ensure_customer_for_won_deal(doc)
	if customer and frappe.db.exists("Customer", customer):
		deal_partner = (
			doc.get("fen_partner_type") if doc.get("fen_partner_type") in VALID_PARTNER_TYPES else None
		)
		existing_cust_type = (
			frappe.db.get_value("Customer", customer, "fen_partner_type")
			if frappe.db.has_column("Customer", "fen_partner_type")
			else None
		)
		if deal_partner or not existing_cust_type:
			sync_customer_partner_type(customer, resolve_partner_type(doc, customer))
	sync_projects_from_deal(doc.name, customer=customer)


@frappe.whitelist()
def get_deal_project_prefill(crm_deal: str) -> dict:
	"""Return CRM Deal fields used to pre-fill the Fenestration New Project dialog (unsaved)."""
	if (
		not crm_deal
		or not isinstance(crm_deal, str)
		or not frappe.db.exists("DocType", "CRM Deal")
		or not frappe.db.exists("CRM Deal", crm_deal)
	):
		frappe.throw(_("CRM Deal {0} not found").format(crm_deal))
	frappe.has_permission("CRM Deal", "read", crm_deal, throw=True)

	deal_fields = ["name", "organization", "lead_name", "status", "territory"]
	if frappe.db.has_column("CRM Deal", "fen_partner_type"):
		deal_fields.append("fen_partner_type")
	deal = frappe.db.get_value("CRM Deal", crm_deal, deal_fields, as_dict=True)
	if not deal:
		frappe.throw(_("CRM Deal {0} not found").format(crm_deal))

	partner_type = (
		deal.get("fen_partner_type")
		if deal.get("fen_partner_type") in VALID_PARTNER_TYPES
		else "Own Client"
	)

	return {
		"crm_deal": deal.name,
		"deal_label": _deal_display_name(deal),
		"project_title": _deal_display_name(deal),
		"organization": deal.get("organization") or "",
		"lead_name": deal.get("lead_name") or "",
		"status": deal.get("status") or "",
		"site_address": format_deal_address(deal.name) or (deal.get("territory") or ""),
		"fen_partner_type": partner_type,
		"customer": resolve_customer_for_deal(deal.name) or "",
	}


@frappe.whitelist()
def get_deal_projects(crm_deal: str) -> list[dict]:
	"""Return Fenestration Projects linked to `crm_deal` with design counts and derived stage."""
	if (
		not crm_deal
		or not isinstance(crm_deal, str)
		or not frappe.db.exists("DocType", "CRM Deal")
		or not frappe.db.exists("CRM Deal", crm_deal)
	):
		return []
	if not frappe.has_permission("CRM Deal", "read", crm_deal):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	if not frappe.has_permission("Fenestration Project", "read"):
		return []
	if not frappe.db.has_column("Fenestration Project", "crm_deal"):
		return []

	projects = frappe.get_list(
		"Fenestration Project",
		filters={"crm_deal": crm_deal},
		fields=["name", "project_title", "customer", "quotation", "fen_partner_type", "modified"],
		order_by="modified desc",
		limit_page_length=50,
	)
	if not projects:
		return []

	from onebook_fenestration.fenestration.pipeline import (
		_aggregate_design_stats,
		_derive_project_stage,
		_resolve_quotation_stages,
	)

	names = [p["name"] for p in projects]
	design_stats = _aggregate_design_stats(names)
	quote_stages = _resolve_quotation_stages([p["quotation"] for p in projects if p.get("quotation")])

	out = []
	for p in projects:
		ds = design_stats.get(p["name"], {"design_count": 0, "window_qty": 0})
		q_name = p.get("quotation")
		stage = _derive_project_stage(ds["design_count"], quote_stages.get(q_name) if q_name else None)
		out.append(
			{
				"name": p["name"],
				"project_title": p.get("project_title") or p["name"],
				"customer": p.get("customer") or "",
				"quotation": q_name or "",
				"fen_partner_type": p.get("fen_partner_type") or "Dealer",
				"design_count": int(ds.get("design_count") or 0),
				"window_qty": int(ds.get("window_qty") or 0),
				"stage": stage,
				"url": f"/fenestration/projects/{quote(p['name'], safe='')}",
			}
		)
	return out


@frappe.whitelist()
def get_deal_quotations(crm_deal: str) -> list[dict]:
	"""Return Quotations belonging to Fenestration Projects linked to `crm_deal`; links open project designs."""
	if (
		not crm_deal
		or not isinstance(crm_deal, str)
		or not frappe.db.exists("DocType", "CRM Deal")
		or not frappe.db.exists("CRM Deal", crm_deal)
	):
		return []
	frappe.has_permission("CRM Deal", "read", crm_deal, throw=True)
	if not frappe.has_permission("Fenestration Project", "read") or not frappe.has_permission("Quotation", "read"):
		return []
	if not frappe.db.has_column("Fenestration Project", "crm_deal"):
		return []

	linked_projects = frappe.get_list(
		"Fenestration Project",
		filters={"crm_deal": crm_deal},
		fields=["name", "project_title", "quotation", "fen_partner_type"],
		order_by="modified desc",
		limit_page_length=100,
	)
	if not linked_projects:
		return []

	project_map = {p["name"]: p for p in linked_projects}
	explicit_quotes = {p["quotation"]: p["name"] for p in linked_projects if p.get("quotation")}
	has_fen_project = frappe.db.has_column("Quotation", "fen_project")

	or_filters = {}
	if has_fen_project:
		or_filters["fen_project"] = ["in", list(project_map.keys())]
	if explicit_quotes:
		or_filters["name"] = ["in", list(explicit_quotes.keys())]
	if not or_filters:
		return []

	fields = [f for f in QUOTATION_LIST_FIELDS if f != "fen_project" or has_fen_project]
	quote_rows = frappe.get_list(
		"Quotation",
		or_filters=or_filters,
		filters={"docstatus": ["!=", 2]},
		fields=fields,
		order_by="modified desc",
		limit_page_length=100,
	)

	from onebook_fenestration.fenestration.pipeline import _aggregate_design_stats

	design_stats = _aggregate_design_stats(list(project_map.keys()))

	out = []
	seen_quotes: set[str] = set()
	for row in quote_rows:
		q_name = row.get("name")
		if not q_name or q_name in seen_quotes:
			continue
		raw_proj = row.get("fen_project")
		proj_name = raw_proj if raw_proj in project_map else explicit_quotes.get(q_name, "")
		if not proj_name or proj_name not in project_map:
			continue
		seen_quotes.add(q_name)
		proj = project_map[proj_name]
		ds = design_stats.get(proj_name, {"design_count": 0, "window_qty": 0})
		out.append(
			{
				**row,
				"fen_project": proj_name,
				"project_title": proj.get("project_title") or proj_name,
				"design_count": int(ds.get("design_count") or 0),
				"window_qty": int(ds.get("window_qty") or 0),
				"partner_type": proj.get("fen_partner_type") or "Dealer",
				"rounded_total": flt(row.get("rounded_total") or row.get("grand_total")),
				"url": f"/fenestration/projects/{quote(proj_name, safe='')}",
			}
		)
	return out

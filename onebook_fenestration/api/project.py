import re

import frappe
from frappe import _
from frappe.utils import cint

from onebook_fenestration.fenestration import pipeline, quotation
from onebook_fenestration.fenestration.doctype.window_design.window_design import locking_document
from onebook_fenestration.production import takeoff

_COPY_SUFFIX_RE = re.compile(r"^(.*?)\s*\((\d+)\)\s*$")
_LINKED_PROJECT_DOCTYPES = (
	"Sales Order",
	"Quotation",
	"Work Order",
	"Material Request",
	"Purchase Order",
	"Delivery Note",
	"Sales Invoice",
)
_DESIGN_DUPLICATE_FIELDS = (
	"design_ref",
	"design_order",
	"design_name",
	"qty",
	"floor",
	"location",
	"series_version",
	"design_json",
	"finish",
	"price_structure",
	"design_svg",
)


def next_duplicate_label(
	source_label: str,
	existing_labels: list[str] | set[str] | tuple[str, ...],
	max_length: int = 140,
) -> str:
	"""Return `<base> (1)`, `<base> (2)`, ... using the first unused number suffix."""
	cleaned = (source_label or "").strip() or "Copy"
	match = _COPY_SUFFIX_RE.match(cleaned)
	base = match.group(1).strip() if match and match.group(1).strip() else cleaned
	taken = {str(label or "").strip().lower() for label in existing_labels if str(label or "").strip()}
	index = 1
	while True:
		suffix = f" ({index})"
		truncated_base = base[: max(1, max_length - len(suffix))].rstrip()
		candidate = f"{truncated_base}{suffix}"
		if candidate.lower() not in taken:
			return candidate
		index += 1


@frappe.whitelist(methods=["POST"])
def reprice_project(project: str) -> dict:
	"""Re-price every design in the project from current Item Prices."""
	return quotation.reprice_project(project)


@frappe.whitelist(methods=["POST"])
def make_quotation(project: str) -> dict:
	"""Build or update the project's draft Quotation; gate failures come back as {"ok": False, "message"}."""
	try:
		return {"ok": True, "quotation": quotation.make_quotation(project)}
	except quotation.QuoteNotReady as exc:
		return {"ok": False, "message": str(exc)}


@frappe.whitelist()
def quote_status(project: str) -> dict:
	return quotation.quote_status(project)


@frappe.whitelist()
def material_tree(project: str) -> dict:
	"""Return the Project -> Window -> Profile / Glass / Hardware BOM hierarchy and procurement summary."""
	frappe.has_permission("Fenestration Project", "read", project, throw=True)
	return takeoff.project_material_tree(project)


@frappe.whitelist(methods=["POST"])
def make_project_material_request(project: str, category: str = "all", warehouse: str | None = None) -> dict:
	"""Create a Draft Material Request from the project's BOM takeoff."""
	frappe.has_permission("Fenestration Project", "read", project, throw=True)
	frappe.has_permission("Material Request", "create", throw=True)
	name = takeoff.create_material_request_from_project(project, category=category, warehouse=warehouse)
	return {"ok": True, "material_request": name}


@frappe.whitelist(methods=["POST"])
def make_project_purchase_order(
	project: str, supplier: str, category: str = "all", warehouse: str | None = None
) -> dict:
	"""Create a Draft Purchase Order directly for a supplier from the project's BOM takeoff."""
	frappe.has_permission("Fenestration Project", "read", project, throw=True)
	frappe.has_permission("Purchase Order", "create", throw=True)
	name = takeoff.create_purchase_order_from_project(
		project, supplier=supplier, category=category, warehouse=warehouse
	)
	return {"ok": True, "purchase_order": name}


@frappe.whitelist()
def project_overview() -> dict:
	"""Return projects with design counts, window quantities, and progression stage."""
	return pipeline.project_overview()


@frappe.whitelist()
def workspace_pipeline(section: str, project: str | None = None) -> dict:
	"""Return overall or single-project pipeline data for quotes, orders, production, install, or reports."""
	return pipeline.workspace_pipeline(section, project=project)


@frappe.whitelist(methods=["POST"])
def make_sales_order(project: str) -> dict:
	"""Create a Draft Sales Order from the project's submitted Quotation."""
	return pipeline.make_sales_order_from_project(project)


@frappe.whitelist()
def quotation_details(quotation: str) -> dict:
	"""Return read-only Quotation header, line items, and taxes for viewing in the app."""
	return pipeline.quotation_details(quotation)


@frappe.whitelist()
def project_flow(project: str) -> dict:
	"""Return the project's full ERPNext document workflow chain and quick actions."""
	from onebook_fenestration.fenestration import flow

	return flow.project_flow_state(project)


@frappe.whitelist(methods=["POST"])
def submit_flow_doc(doctype: str, name: str) -> dict:
	"""Submit a Draft ERPNext document from the Fenestration workspace."""
	from onebook_fenestration.fenestration import flow

	return flow.submit_document(doctype, name)


@frappe.whitelist(methods=["POST"])
def create_flow_doc(
	source_doctype: str,
	source_name: str,
	target_doctype: str,
	supplier: str | None = None,
	po_no: str | None = None,
	submit: int | bool | str = False,
) -> dict:
	"""Create (and optionally submit) the next downstream ERPNext document."""
	from onebook_fenestration.fenestration import flow

	do_submit = submit if isinstance(submit, bool) else str(submit).strip().lower() in ("1", "true", "yes")
	return flow.create_next_document(
		source_doctype,
		source_name,
		target_doctype,
		supplier=supplier,
		po_no=po_no,
		submit=do_submit,
	)


@frappe.whitelist(methods=["POST"])
def create_project(
	project_title: str,
	default_series_version: str | None = None,
	crm_deal: str | None = None,
	customer: str | None = None,
	fen_partner_type: str | None = None,
	site_address: str | None = None,
	transport_charges: float | str | None = None,
	terms: str | None = None,
) -> str:
	"""Create a Fenestration Project linked to a CRM Deal (mandatory when CRM Deal exists)."""
	from frappe.utils import flt

	frappe.has_permission("Fenestration Project", "create", throw=True)
	title = (project_title or "").strip()
	if not title:
		frappe.throw(_("Project title is required."), frappe.MandatoryError)

	deal_name = (crm_deal or "").strip() or None
	if frappe.db.exists("DocType", "CRM Deal"):
		if not deal_name:
			frappe.throw(_("CRM Deal is mandatory when creating a project."), frappe.MandatoryError)
		if not frappe.db.exists("CRM Deal", deal_name):
			frappe.throw(_("CRM Deal {0} not found.").format(deal_name))
		frappe.has_permission("CRM Deal", "read", deal_name, throw=True)

	doc = frappe.new_doc("Fenestration Project")
	doc.project_title = title
	doc.crm_deal = deal_name
	if customer is not None and customer.strip():
		doc.customer = customer.strip()
	if default_series_version is not None and default_series_version.strip():
		doc.default_series_version = default_series_version.strip()
	elif frappe.db.exists("DocType", "Series Version"):
		latest_sv = frappe.get_all(
			"Series Version",
			filters={"docstatus": 1},
			pluck="name",
			order_by="creation desc",
			limit=1,
		)
		if latest_sv:
			doc.default_series_version = latest_sv[0]
	if fen_partner_type is not None and fen_partner_type.strip():
		doc.fen_partner_type = fen_partner_type.strip()
		doc.flags.preserve_partner_type = True
	if site_address is not None:
		if site_address.strip():
			doc.site_address = site_address.strip()
			doc.fen_skip_deal_address = 0
		else:
			doc.flags.skip_deal_address_prefill = True
			doc.fen_skip_deal_address = 1
	if transport_charges not in (None, ""):
		doc.transport_charges = flt(transport_charges)
	if terms is not None and terms.strip():
		doc.terms = terms.strip()
	doc.insert()
	return doc.name


@frappe.whitelist(methods=["POST"])
def update_project(
	project: str,
	project_title: str | None = None,
	crm_deal: str | None = None,
	customer: str | None = None,
	default_series_version: str | None = None,
	site_address: str | None = None,
	transport_charges: float | str | None = None,
	terms: str | None = None,
	fen_partner_type: str | None = None,
) -> dict:
	"""Update editable Fenestration Project details with Frappe document permission checks."""
	from frappe.utils import flt

	doc = frappe.get_doc("Fenestration Project", project)
	doc.check_permission("write")

	if project_title is not None:
		title = project_title.strip()
		if not title:
			frappe.throw(_("Project title is required."), frappe.MandatoryError)
		doc.project_title = title
	if crm_deal is not None:
		deal_val = crm_deal.strip() or None
		if frappe.db.exists("DocType", "CRM Deal"):
			if not deal_val:
				frappe.throw(_("CRM Deal is mandatory."), frappe.MandatoryError)
			if not frappe.db.exists("CRM Deal", deal_val):
				frappe.throw(_("CRM Deal {0} not found.").format(deal_val))
			frappe.has_permission("CRM Deal", "read", deal_val, throw=True)
		doc.crm_deal = deal_val
	if customer is not None:
		doc.customer = customer.strip() or None
	if default_series_version is not None and default_series_version.strip():
		doc.default_series_version = default_series_version.strip()
	if site_address is not None:
		doc.site_address = site_address.strip() or None
		if doc.site_address:
			doc.fen_skip_deal_address = 0
		else:
			doc.flags.skip_deal_address_prefill = True
			doc.fen_skip_deal_address = 1
	if transport_charges is not None and transport_charges != "":
		doc.transport_charges = flt(transport_charges)
	elif transport_charges == "":
		doc.transport_charges = 0
	if terms is not None:
		doc.terms = terms.strip() or None
	if fen_partner_type is not None and fen_partner_type.strip():
		doc.fen_partner_type = fen_partner_type.strip()
		doc.flags.preserve_partner_type = True

	doc.save()
	return {"ok": True, "name": doc.name}


@frappe.whitelist(methods=["POST"])
def share_project_with_hilux(
	project: str,
	notes: str | None = None,
	lock_designs: int | bool | str = True,
) -> dict:
	"""Share a Dealer's Fenestration Project, designs, and reports with Hilux for manufacturing."""
	from onebook_fenestration.fenestration import sharing

	do_lock = (
		lock_designs
		if isinstance(lock_designs, bool)
		else str(lock_designs).strip().lower() not in ("0", "false", "no")
	)
	return sharing.share_project_with_hilux(project, notes=notes, lock_designs=do_lock)


@frappe.whitelist(methods=["POST"])
def unlock_project_designs(project: str, reason: str | None = None) -> dict:
	"""Unlock a shared Dealer project's window designs for revision."""
	from onebook_fenestration.fenestration import sharing

	return sharing.unlock_project_designs(project, reason=reason)


@frappe.whitelist(methods=["POST"])
def update_manufacturing_status(project: str, status: str) -> dict:
	"""Update Hilux manufacturing progress status on a Dealer project."""
	from onebook_fenestration.fenestration import sharing

	return sharing.update_manufacturing_status(project, status)


_DUPLICATE_SAVEPOINT = "fen_duplicate_project"
_DELETE_SAVEPOINT = "fen_delete_project"


def _design_sort_key(row) -> tuple:
	order = int(row.get("design_order") or 0)
	ref = str(row.get("design_ref") or "")
	ref_tokens = tuple(
		(0, int(tok)) if tok.isdigit() else (1, tok.lower())
		for tok in re.split(r"(\d+)", ref)
		if tok
	)
	return (0 if order > 0 else 1, order, ref_tokens, ref, str(row.get("creation") or ""))


@frappe.whitelist(methods=["POST"])
def duplicate_project(project: str) -> dict:
	"""Duplicate a Fenestration Project and its active Window Designs with `<title> (N)` numbering."""
	source = frappe.get_doc("Fenestration Project", project)
	source.check_permission("read")
	frappe.has_permission("Fenestration Project", "create", throw=True)

	has_design_order = frappe.db.has_column("Window Design", "design_order")
	fields = [f for f in _DESIGN_DUPLICATE_FIELDS if f != "design_order" or has_design_order]
	if "creation" not in fields:
		fields.append("creation")
	active_designs = frappe.get_all(
		"Window Design",
		filters={"project": source.name, "superseded_by": ("is", "not set")},
		fields=fields,
		order_by="design_ref asc, creation asc",
	)
	active_designs = sorted(active_designs, key=_design_sort_key)
	if active_designs:
		frappe.has_permission("Window Design", "create", throw=True)

	existing_titles = frappe.get_all("Fenestration Project", pluck="project_title")
	new_title = next_duplicate_label(source.project_title or source.name, existing_titles)

	copy_doc = frappe.new_doc("Fenestration Project")
	copy_doc.naming_series = source.naming_series or "FP-.YYYY.-"
	copy_doc.project_title = new_title
	if source.get("crm_deal") and frappe.db.exists("DocType", "CRM Deal"):
		if not frappe.db.exists("CRM Deal", source.crm_deal):
			frappe.throw(_("Linked CRM Deal {0} no longer exists.").format(source.crm_deal))
		frappe.has_permission("CRM Deal", "read", source.crm_deal, throw=True)
		copy_doc.crm_deal = source.crm_deal
	else:
		copy_doc.crm_deal = source.get("crm_deal")
		if not copy_doc.crm_deal:
			# Allow duplicating legacy projects that predate mandatory CRM Deal linking.
			copy_doc.flags.ignore_mandatory = True
	copy_doc.customer = source.customer
	copy_doc.fen_partner_type = source.fen_partner_type
	copy_doc.fen_skip_deal_address = source.get("fen_skip_deal_address") or 0
	copy_doc.flags.preserve_partner_type = True
	copy_doc.flags.skip_deal_address_prefill = True
	copy_doc.opportunity = source.opportunity
	copy_doc.site_address = source.site_address
	copy_doc.default_series_version = source.default_series_version
	for df_field in (
		"default_finish",
		"default_glass_supplier",
		"default_glass_thickness",
		"default_glass",
	):
		if copy_doc.meta.has_field(df_field):
			copy_doc.set(df_field, source.get(df_field))
	copy_doc.company = source.company
	copy_doc.transport_charges = source.transport_charges
	copy_doc.terms = source.terms
	# A duplicated project always starts as a fresh unlocked/unshared/unquoted copy.
	copy_doc.fen_shared_with_hilux = 0
	copy_doc.fen_design_locked = 0
	copy_doc.fen_shared_on = None
	copy_doc.fen_shared_by = None
	copy_doc.fen_share_notes = None
	copy_doc.quotation = None
	copy_doc.fen_manufacturing_status = "Private Draft"

	frappe.db.savepoint(_DUPLICATE_SAVEPOINT)
	try:
		copy_doc.insert()

		for design_row in active_designs:
			new_design = frappe.new_doc("Window Design")
			for field in _DESIGN_DUPLICATE_FIELDS:
				if field in design_row:
					new_design.set(field, design_row.get(field))
			new_design.project = copy_doc.name
			new_design.superseded_by = None
			new_design.insert()
	except Exception:
		frappe.db.rollback(save_point=_DUPLICATE_SAVEPOINT)
		raise
	frappe.db.release_savepoint(_DUPLICATE_SAVEPOINT)

	return {
		"ok": True,
		"name": copy_doc.name,
		"project_title": copy_doc.project_title,
		"designs_copied": len(active_designs),
	}


@frappe.whitelist(methods=["POST"])
def delete_project(project: str) -> dict:
	"""Delete a Fenestration Project and its unquoted Window Designs after safety checks."""
	doc = frappe.get_doc("Fenestration Project", project)
	doc.check_permission("delete")

	if frappe.db.has_column("Fenestration Project", "fen_design_locked") and cint(
		doc.get("fen_design_locked")
	):
		frappe.throw(
			_("Project {0} is locked for Hilux manufacturing and cannot be deleted.").format(
				doc.project_title or doc.name
			)
		)

	for doctype in _LINKED_PROJECT_DOCTYPES:
		if not frappe.db.exists("DocType", doctype) or not frappe.db.has_column(doctype, "fen_project"):
			continue
		linked = frappe.get_all(
			doctype,
			filters={"fen_project": doc.name},
			pluck="name",
			limit=1,
		)
		if linked:
			frappe.throw(
				_("Cannot delete project {0} because it is linked to {1} {2}.").format(
					doc.project_title or doc.name,
					doctype,
					linked[0],
				)
			)

	design_names = frappe.get_all("Window Design", filters={"project": doc.name}, pluck="name")
	for dname in design_names:
		frappe.has_permission("Window Design", "delete", dname, throw=True)
		lock = locking_document(dname)
		if lock:
			frappe.throw(
				_("Cannot delete project {0} because design {1} is on {2} {3}.").format(
					doc.project_title or doc.name,
					dname,
					lock[0],
					lock[1],
				)
			)

	frappe.db.savepoint(_DELETE_SAVEPOINT)
	try:
		if design_names:
			# Clear internal superseded_by pointers before deleting so sibling designs do not LinkExists-block each other.
			frappe.db.set_value(
				"Window Design",
				{"project": doc.name},
				"superseded_by",
				None,
				update_modified=False,
			)
			for dname in design_names:
				frappe.delete_doc("Window Design", dname)

		frappe.delete_doc("Fenestration Project", doc.name)
	except Exception:
		frappe.db.rollback(save_point=_DELETE_SAVEPOINT)
		raise
	frappe.db.release_savepoint(_DELETE_SAVEPOINT)
	return {"ok": True, "name": doc.name}


@frappe.whitelist(methods=["POST"])
def save_design_order(project: str, orders) -> dict:
	"""Persist sequential 1..N design_order values for designs belonging to `project`."""
	import json as _json

	if not isinstance(project, str) or not project.strip() or not frappe.db.exists("Fenestration Project", project):
		frappe.throw(_("Fenestration Project {0} was not found.").format(project or ""))

	frappe.has_permission("Fenestration Project", "write", project, throw=True)
	frappe.has_permission("Window Design", "write", throw=True)

	if frappe.db.has_column("Fenestration Project", "fen_design_locked") and cint(
		frappe.db.get_value("Fenestration Project", project, "fen_design_locked")
	):
		frappe.throw(_("Project designs are locked for manufacturing and cannot be reordered."))

	if isinstance(orders, str):
		try:
			orders = _json.loads(orders)
		except ValueError:
			frappe.throw(_("Invalid design order payload."))

	if not isinstance(orders, list) or not orders:
		frappe.throw(_("Provide a non-empty list of design orders."))

	normalized: list[tuple[str, int, int]] = []
	seen_names: set[str] = set()
	for idx, entry in enumerate(orders):
		if isinstance(entry, str):
			design_name = entry
			requested = idx + 1
		elif isinstance(entry, dict) and entry.get("name"):
			design_name = str(entry["name"])
			requested = cint(entry.get("design_order") or (idx + 1))
		else:
			frappe.throw(_("Each design order entry must include a valid design name."))
		if design_name in seen_names:
			continue
		seen_names.add(design_name)
		design_meta = frappe.db.get_value(
			"Window Design",
			design_name,
			["project", "superseded_by"],
			as_dict=True,
		)
		if not design_meta or not design_meta.get("project"):
			frappe.throw(_("Design {0} was not found.").format(design_name))
		if design_meta.get("project") != project:
			frappe.throw(
				_("Design {0} does not belong to project {1}.").format(design_name, project)
			)
		if design_meta.get("superseded_by"):
			frappe.throw(
				_("Design {0} has been superseded and cannot be reordered.").format(design_name)
			)
		frappe.has_permission("Window Design", "write", design_name, throw=True)
		normalized.append((design_name, requested, idx))

	normalized.sort(key=lambda item: (item[1], item[2]))
	has_col = frappe.db.has_column("Window Design", "design_order")
	if has_col:
		# Append any omitted designs in the project cleanly after the explicitly ordered entries.
		remaining_rows = frappe.get_all(
			"Window Design",
			filters={"project": project, "superseded_by": ("is", "not set")},
			fields=["name", "design_order", "design_ref"],
			order_by="design_ref asc",
		)
		remaining_rows.sort(key=_design_sort_key)
		all_project_designs = [r.name for r in remaining_rows]
		full_sequence = [d for d, _, _ in normalized] + [
			d for d in all_project_designs if d not in seen_names
		]
		for seq, design_name in enumerate(full_sequence, start=1):
			frappe.db.set_value(
				"Window Design",
				design_name,
				"design_order",
				seq,
				update_modified=False,
			)
		return {"ok": True, "updated": len(normalized)}
	return {"ok": True, "updated": 0}


@frappe.whitelist()
def get_project_defaults(project: str) -> dict:
	"""Return project-level design defaults (finish, glass supplier, thickness, glass)."""
	doc = frappe.get_doc("Fenestration Project", project)
	doc.check_permission("read")
	return {
		"project": doc.name,
		"default_finish": doc.get("default_finish") or "",
		"default_glass_supplier": doc.get("default_glass_supplier") or "",
		"default_glass_thickness": doc.get("default_glass_thickness") or None,
		"default_glass": doc.get("default_glass") or "",
		"default_series_version": doc.get("default_series_version") or "",
	}


@frappe.whitelist(methods=["POST"])
def update_project_defaults(
	project: str,
	default_finish: str | None = None,
	default_glass_supplier: str | None = None,
	default_glass_thickness: float | str | None = None,
	default_glass: str | None = None,
) -> dict:
	"""Save project-level surface finish and glass defaults with link & thickness validation."""
	from frappe.utils import flt

	doc = frappe.get_doc("Fenestration Project", project)
	doc.check_permission("write")

	if default_finish is not None:
		finish_val = default_finish.strip() or None
		if finish_val and not frappe.db.exists("Profile Finish", finish_val):
			frappe.throw(_("Profile Finish {0} not found.").format(finish_val))
		doc.default_finish = finish_val

	if default_glass_supplier is not None:
		supplier_val = default_glass_supplier.strip() or None
		if supplier_val and not frappe.db.exists("Supplier", supplier_val):
			frappe.throw(_("Supplier {0} not found.").format(supplier_val))
		doc.default_glass_supplier = supplier_val

	thickness_val: float | None = None
	has_thickness_arg = default_glass_thickness is not None
	if has_thickness_arg:
		raw_thk = str(default_glass_thickness).strip()
		if raw_thk:
			thickness_val = flt(raw_thk)
			if thickness_val <= 0:
				frappe.throw(_("Default Glass Thickness must be positive."))
		doc.default_glass_thickness = thickness_val or 0

	if default_glass is not None:
		glass_val = default_glass.strip() or None
		if glass_val:
			if not frappe.db.exists("Fenestration Glass", glass_val):
				frappe.throw(_("Fenestration Glass {0} not found.").format(glass_val))
			glass_thk = flt(frappe.db.get_value("Fenestration Glass", glass_val, "thickness_mm"))
			target_thk = flt(doc.get("default_glass_thickness"))
			if target_thk > 0 and (glass_thk <= 0 or abs(glass_thk - target_thk) > 0.05):
				frappe.throw(
					_("Default glass {0} ({1} mm) does not match selected thickness ({2} mm).").format(
						glass_val, glass_thk, target_thk
					)
				)
			if not target_thk and glass_thk > 0:
				doc.default_glass_thickness = glass_thk
		doc.default_glass = glass_val
	elif has_thickness_arg and doc.get("default_glass"):
		# Keep stored default_glass consistent when callers update or clear thickness alone.
		target_thk = flt(doc.get("default_glass_thickness"))
		if target_thk <= 0:
			doc.default_glass = None
		else:
			glass_thk = flt(
				frappe.db.get_value("Fenestration Glass", doc.default_glass, "thickness_mm")
			)
			if glass_thk <= 0 or abs(glass_thk - target_thk) > 0.05:
				doc.default_glass = None

	doc.save()
	return {
		"ok": True,
		"project": doc.name,
		"default_finish": doc.get("default_finish") or "",
		"default_glass_supplier": doc.get("default_glass_supplier") or "",
		"default_glass_thickness": doc.get("default_glass_thickness") or None,
		"default_glass": doc.get("default_glass") or "",
	}

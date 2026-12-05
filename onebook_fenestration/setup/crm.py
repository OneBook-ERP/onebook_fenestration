"""Idempotent Frappe CRM schema layouts, Quick Filters, standard views, and CRM Form Scripts."""

import json

import frappe

from onebook_fenestration.crm.lead import PRIORITY_COLUMN_DEF
from onebook_fenestration.crm.scripts import (
	DEAL_LIST_UI_SCRIPT_NAME,
	DEAL_QUOTATION_FORM_SCRIPT,
	DEAL_QUOTATION_SCRIPT_NAME,
	LEAD_FORM_UI_SCRIPT,
	LEAD_FORM_UI_SCRIPT_NAME,
	LEAD_LIST_UI_SCRIPT_NAME,
	LIST_UI_ENHANCER_SCRIPT,
	TASK_LIST_UI_SCRIPT_NAME,
)

PRIORITY_LAYOUT_NAMES = (
	"CRM Lead-Quick Entry",
	"CRM Lead-Side Panel",
	"CRM Lead-Data Fields",
	"CRM Deal-Quick Entry",
	"CRM Deal-Side Panel",
	"CRM Deal-Data Fields",
)

PRIORITY_QUICK_FILTER_DOCTYPES = ("CRM Lead", "CRM Deal")

PRIORITY_STANDARD_VIEWS = (
	("CRM Lead", "Leads"),
	("CRM Deal", "Deals"),
	("CRM Task", "Tasks"),
)


def sync_crm_customizations() -> None:
	"""Idempotently sync CRM Priority fields, layouts, Quick Filters, standard views, and scripts."""
	if not frappe.db.exists("DocType", "CRM Lead"):
		return
	_backfill_priority_fields()
	_ensure_priority_in_layouts()
	_ensure_partner_type_in_layouts()
	_ensure_priority_in_quick_filters()
	_ensure_priority_in_standard_views()
	ensure_crm_form_scripts()


def _backfill_priority_fields() -> None:
	if frappe.db.has_column("CRM Lead", "priority"):
		lead = frappe.qb.DocType("CRM Lead")
		frappe.qb.update(lead).set(lead.priority, "Medium").where(
			(lead.priority.isnull()) | (lead.priority == "")
		).run()
		_backfill_priority_rank("CRM Lead")

	if frappe.db.exists("DocType", "CRM Deal") and frappe.db.has_column("CRM Deal", "priority"):
		deal = frappe.qb.DocType("CRM Deal")
		# Inherit priority from linked CRM Lead for existing deals when unset
		if frappe.db.has_column("CRM Lead", "priority"):
			lead = frappe.qb.DocType("CRM Lead")
			deals_with_lead = (
				frappe.qb.from_(deal)
				.join(lead)
				.on(deal.lead == lead.name)
				.select(deal.name, lead.priority)
				.where(
					((deal.priority.isnull()) | (deal.priority == ""))
					& (lead.priority.isnotnull())
					& (lead.priority != "")
				)
				.run(as_dict=True)
			)
			for row in deals_with_lead:
				frappe.db.set_value("CRM Deal", row.name, "priority", row.priority, update_modified=False)
		frappe.qb.update(deal).set(deal.priority, "Medium").where(
			(deal.priority.isnull()) | (deal.priority == "")
		).run()
		_backfill_priority_rank("CRM Deal")

	if frappe.db.exists("DocType", "CRM Task") and frappe.db.has_column("CRM Task", "priority_rank"):
		_backfill_priority_rank("CRM Task")


def _backfill_priority_rank(doctype: str) -> None:
	if not frappe.db.has_column(doctype, "priority_rank"):
		return
	table = frappe.qb.DocType(doctype)
	for label, rank in (("High", 1), ("Medium", 2), ("Low", 3)):
		frappe.qb.update(table).set(table.priority_rank, rank).where(
			(table.priority == label) & ((table.priority_rank.isnull()) | (table.priority_rank != rank))
		).run()
	frappe.qb.update(table).set(table.priority_rank, 4).where(
		((table.priority.isnull()) | (table.priority == ""))
		& ((table.priority_rank.isnull()) | (table.priority_rank != 4))
	).run()


def _field_name(entry) -> str | None:
	return entry.get("fieldname") if isinstance(entry, dict) else entry


def _iter_sections(layout):
	for node in layout:
		if not isinstance(node, dict):
			continue
		if isinstance(node.get("sections"), list):
			yield from _iter_sections(node["sections"])
		else:
			yield node


def _iter_columns(layout):
	for section in _iter_sections(layout):
		yield from section.get("columns", [])


def _find_target_column(layout, prefer_field: str = "status"):
	for col in _iter_columns(layout):
		fields = [_field_name(f) for f in (col.get("fields") or [])]
		if prefer_field in fields:
			return col
	for section in _iter_sections(layout):
		if section.get("hidden"):
			continue
		if section.get("columns"):
			return section["columns"][0]
	return None


def _find_section(layout, section_name: str):
	for section in _iter_sections(layout):
		if section.get("name") == section_name:
			return section
	return None


def _find_section_column_with_field(layout, section_name: str, fieldname: str):
	section = _find_section(layout, section_name)
	if not section:
		return None
	for col in section.get("columns") or []:
		fields = [_field_name(f) for f in (col.get("fields") or [])]
		if fieldname in fields:
			return col
	return None


def _remove_field_from_default_sections(
	layout: list,
	fieldname: str,
	default_sections: tuple[str, ...],
	ignored_sections: tuple[str, ...] = (),
) -> tuple[bool, bool]:
	"""Remove `fieldname` from quick-entry footer/default sections; report outside presence."""
	any_present_outside_ignored = False
	removed_from_default = False
	for section in _iter_sections(layout):
		sec_name = section.get("name")
		for col in section.get("columns") or []:
			col_fields = col.get("fields") or []
			col_names = [_field_name(f) for f in col_fields]
			if fieldname not in col_names:
				continue
			if sec_name in default_sections or "status" in col_names:
				col["fields"] = [f for f in col_fields if _field_name(f) != fieldname]
				removed_from_default = True
			elif sec_name not in ignored_sections:
				any_present_outside_ignored = True
	return any_present_outside_ignored, removed_from_default


def _insert_field_in_column(col: dict, fieldname: str, after_field: str | None = None, at_end: bool = True) -> bool:
	fields = col.setdefault("fields", [])
	names = [_field_name(f) for f in fields]
	if fieldname in names:
		return False
	if after_field and after_field in names:
		fields.insert(names.index(after_field) + 1, fieldname)
	elif at_end:
		fields.append(fieldname)
	else:
		fields.insert(0, fieldname)
	return True


def _place_field_in_section(
	layout: list,
	fieldname: str,
	target_section: str,
	after_field: str | None = None,
	fallback_col_index: int = 0,
	default_sections: tuple[str, ...] = (),
	ignored_sections: tuple[str, ...] = (),
	respect_custom_placement: bool = True,
) -> bool:
	"""Move or insert `fieldname` into `target_section` (after `after_field`), cleaning defaults."""
	section = _find_section(layout, target_section)
	if not section or not isinstance(section.get("columns"), list) or not section["columns"]:
		return False

	target_col = _find_section_column_with_field(layout, target_section, after_field) if after_field else None
	if not target_col:
		cols = section["columns"]
		raw_idx = fallback_col_index if fallback_col_index >= 0 else len(cols) + fallback_col_index
		idx = max(0, min(len(cols) - 1, raw_idx))
		target_col = cols[idx]

	sec_fields = [_field_name(f) for col in section["columns"] for f in (col.get("fields") or [])]
	already_in_section = fieldname in sec_fields
	any_outside, removed_from_default = _remove_field_from_default_sections(
		layout, fieldname, default_sections, ignored_sections=ignored_sections
	)

	if already_in_section:
		return removed_from_default
	if respect_custom_placement and any_outside and not removed_from_default:
		return False

	inserted = _insert_field_in_column(target_col, fieldname, after_field=after_field, at_end=True)
	return inserted or removed_from_default


def _place_priority_in_lead_quick_entry(layout: list) -> bool:
	"""Place Priority in organization_section column 3 (after industry) on CRM Lead-Quick Entry."""
	return _place_field_in_section(
		layout,
		"priority",
		target_section="organization_section",
		after_field="industry",
		fallback_col_index=-1,
		default_sections=("lead_section",),
	)


def _place_partner_type_in_lead_quick_entry(layout: list) -> bool:
	"""Place Partner Type in organization_section column 1 (after territory) on CRM Lead-Quick Entry."""
	return _place_field_in_section(
		layout,
		"fen_partner_type",
		target_section="organization_section",
		after_field="territory",
		fallback_col_index=0,
		default_sections=("lead_section",),
	)


def _place_fields_in_deal_quick_entry(layout: list) -> bool:
	"""Place Priority and Partner Type inside Organization Details (and existing-org toggle section) on CRM Deal-Quick Entry."""
	changed = False
	# Primary details section (visible by default when creating a Deal): match Lead layout 1:1
	changed |= _place_field_in_section(
		layout,
		"fen_partner_type",
		target_section="organization_details_section",
		after_field="territory",
		fallback_col_index=0,
		default_sections=("deal_section",),
		ignored_sections=("organization_section",),
	)
	changed |= _place_field_in_section(
		layout,
		"priority",
		target_section="organization_details_section",
		after_field="industry",
		fallback_col_index=-1,
		default_sections=("deal_section",),
		ignored_sections=("organization_section",),
	)
	# Also expose both inside organization_section when "Choose Existing Organization" hides organization_details_section
	changed |= _place_field_in_section(
		layout,
		"fen_partner_type",
		target_section="organization_section",
		after_field="organization",
		fallback_col_index=0,
		default_sections=("deal_section",),
		ignored_sections=("organization_details_section",),
	)
	changed |= _place_field_in_section(
		layout,
		"priority",
		target_section="organization_section",
		after_field=None,
		fallback_col_index=1,
		default_sections=("deal_section",),
		ignored_sections=("organization_details_section",),
	)
	return bool(changed)


def _ensure_priority_in_layouts() -> None:
	if not frappe.db.exists("DocType", "CRM Fields Layout"):
		return
	for name in PRIORITY_LAYOUT_NAMES:
		if not frappe.db.exists("CRM Fields Layout", name):
			continue
		doc = frappe.get_doc("CRM Fields Layout", name)
		try:
			layout = json.loads(doc.layout or "[]")
		except (TypeError, ValueError):
			continue

		if name == "CRM Lead-Quick Entry":
			if _place_priority_in_lead_quick_entry(layout):
				doc.layout = json.dumps(layout)
				doc.save(ignore_permissions=True)
			continue

		if name == "CRM Deal-Quick Entry":
			if _place_fields_in_deal_quick_entry(layout):
				doc.layout = json.dumps(layout)
				doc.save(ignore_permissions=True)
			continue

		present = {
			_field_name(f)
			for col in _iter_columns(layout)
			for f in (col.get("fields") or [])
		}
		if "priority" in present:
			continue

		target_col = _find_target_column(layout, prefer_field="status")
		if not target_col:
			continue
		fields = target_col.setdefault("fields", [])
		if "status" in fields:
			fields.insert(fields.index("status") + 1, "priority")
		else:
			fields.insert(0, "priority")
		doc.layout = json.dumps(layout)
		doc.save(ignore_permissions=True)


def _append_field_to_layout_section(nodes: list, section_name: str, fieldname: str) -> bool:
	for section in _iter_sections(nodes):
		if section.get("name") == section_name and isinstance(section.get("columns"), list) and section["columns"]:
			return _insert_field_in_column(section["columns"][0], fieldname, at_end=True)
	return False


def _ensure_partner_type_in_layouts() -> None:
	if not frappe.db.exists("DocType", "CRM Fields Layout"):
		return
	if frappe.db.exists("CRM Fields Layout", "CRM Lead-Quick Entry"):
		doc = frappe.get_doc("CRM Fields Layout", "CRM Lead-Quick Entry")
		try:
			parsed = json.loads(doc.layout or "[]")
		except (TypeError, ValueError):
			parsed = None
		if isinstance(parsed, list) and _place_partner_type_in_lead_quick_entry(parsed):
			doc.layout = json.dumps(parsed)
			doc.save(ignore_permissions=True)

	if frappe.db.exists("CRM Fields Layout", "CRM Deal-Quick Entry"):
		doc = frappe.get_doc("CRM Fields Layout", "CRM Deal-Quick Entry")
		try:
			parsed = json.loads(doc.layout or "[]")
		except (TypeError, ValueError):
			parsed = None
		if isinstance(parsed, list) and _place_fields_in_deal_quick_entry(parsed):
			doc.layout = json.dumps(parsed)
			doc.save(ignore_permissions=True)

	targets = (
		("CRM Lead-Side Panel", "details_section"),
		("CRM Lead-Data Fields", "details_section"),
		("CRM Deal-Side Panel", "organization_section"),
		("CRM Deal-Data Fields", "details_section"),
	)
	for layout_name, section_name in targets:
		if not frappe.db.exists("CRM Fields Layout", layout_name):
			continue
		doc = frappe.get_doc("CRM Fields Layout", layout_name)
		try:
			parsed = json.loads(doc.layout or "[]")
		except (TypeError, ValueError):
			continue
		if not isinstance(parsed, list):
			continue
		present = {_field_name(f) for col in _iter_columns(parsed) for f in (col.get("fields") or [])}
		if "fen_partner_type" in present:
			continue
		if _append_field_to_layout_section(parsed, section_name, "fen_partner_type"):
			doc.layout = json.dumps(parsed)
			doc.save(ignore_permissions=True)


def _ensure_priority_in_quick_filters() -> None:
	"""Ensure Priority appears in the top Quick Filters bar for CRM Lead and CRM Deal."""
	if not frappe.db.exists("DocType", "CRM Global Settings"):
		return
	for doctype in PRIORITY_QUICK_FILTER_DOCTYPES:
		if not frappe.db.exists("DocType", doctype):
			continue
		name = frappe.db.exists("CRM Global Settings", {"dt": doctype, "type": "Quick Filters"})
		if not name:
			continue
		raw = frappe.db.get_value("CRM Global Settings", name, "json")
		try:
			filters = json.loads(raw or "[]")
		except (TypeError, ValueError):
			continue
		if not isinstance(filters, list) or "priority" in filters:
			continue
		if "status" in filters:
			filters.insert(filters.index("status") + 1, "priority")
		else:
			filters.append("priority")
		frappe.db.set_value("CRM Global Settings", name, "json", json.dumps(filters), update_modified=False)


def _ensure_priority_in_standard_views() -> None:
	"""Ensure standard List views exist and default to priority asc across Leads, Deals, and Tasks."""
	if not frappe.db.exists("DocType", "CRM View Settings"):
		return
	from frappe.model.base_document import get_controller

	for doctype, route_name in PRIORITY_STANDARD_VIEWS:
		if not frappe.db.exists("DocType", doctype):
			continue
		views = frappe.get_all(
			"CRM View Settings",
			filters={"dt": doctype, "is_standard": 1, "type": "list"},
			pluck="name",
		)
		if not views:
			controller = get_controller(doctype)
			default_data = controller.default_list_data() if hasattr(controller, "default_list_data") else {}
			columns = list(default_data.get("columns") or [])
			rows = list(default_data.get("rows") or [])
			_inject_priority_into_view_lists(columns, rows)
			frappe.get_doc(
				{
					"doctype": "CRM View Settings",
					"label": "List",
					"dt": doctype,
					"type": "list",
					"route_name": route_name,
					"user": "",
					"is_standard": 1,
					"load_default_columns": 1,
					"order_by": "priority asc",
					"columns": json.dumps(columns),
					"rows": json.dumps(rows),
				}
			).insert(ignore_permissions=True)
			continue

		for view_name in views:
			doc = frappe.get_doc("CRM View Settings", view_name)
			changed = False
			try:
				columns = json.loads(doc.columns or "[]")
				rows = json.loads(doc.rows or "[]")
			except (TypeError, ValueError):
				continue

			if _inject_priority_into_view_lists(columns, rows):
				doc.columns = json.dumps(columns)
				doc.rows = json.dumps(rows)
				changed = True

			if not doc.order_by or doc.order_by.strip() == "modified desc":
				doc.order_by = "priority asc"
				changed = True

			if changed:
				doc.save(ignore_permissions=True)


def _inject_priority_into_view_lists(columns: list, rows: list) -> bool:
	changed = False
	if not any(isinstance(c, dict) and c.get("key") == "priority" for c in columns):
		priority_col = dict(PRIORITY_COLUMN_DEF)
		status_idx = next(
			(i for i, c in enumerate(columns) if isinstance(c, dict) and c.get("key") == "status"),
			None,
		)
		if status_idx is not None:
			columns.insert(status_idx + 1, priority_col)
		else:
			columns.append(priority_col)
		changed = True

	if "priority" not in rows:
		status_row_idx = rows.index("status") + 1 if "status" in rows else len(rows)
		rows.insert(status_row_idx, "priority")
		changed = True

	return changed


def _upsert_crm_form_script(name: str, dt: str, view: str, script: str) -> None:
	if frappe.db.exists("CRM Form Script", name):
		doc = frappe.get_doc("CRM Form Script", name)
		if doc.script != script or not doc.enabled or doc.dt != dt or doc.view != view:
			doc.dt = dt
			doc.view = view
			doc.script = script
			doc.enabled = 1
			doc.save(ignore_permissions=True)
		return

	frappe.get_doc(
		{
			"doctype": "CRM Form Script",
			"name": name,
			"dt": dt,
			"view": view,
			"enabled": 1,
			"script": script,
		}
	).insert(ignore_permissions=True)


def ensure_crm_form_scripts() -> None:
	"""Create or update OneBook Fenestration's CRM Form & List Scripts."""
	if not frappe.db.exists("DocType", "CRM Form Script"):
		return

	legacy_script = "Create Quotation from CRM Deal"
	if frappe.db.exists("CRM Form Script", legacy_script):
		if frappe.db.get_value("CRM Form Script", legacy_script, "enabled"):
			frappe.db.set_value("CRM Form Script", legacy_script, "enabled", 0, update_modified=False)

	_upsert_crm_form_script(DEAL_QUOTATION_SCRIPT_NAME, "CRM Deal", "Form", DEAL_QUOTATION_FORM_SCRIPT)
	_upsert_crm_form_script(LEAD_LIST_UI_SCRIPT_NAME, "CRM Lead", "List", LIST_UI_ENHANCER_SCRIPT)
	_upsert_crm_form_script(DEAL_LIST_UI_SCRIPT_NAME, "CRM Deal", "List", LIST_UI_ENHANCER_SCRIPT)
	_upsert_crm_form_script(TASK_LIST_UI_SCRIPT_NAME, "CRM Task", "List", LIST_UI_ENHANCER_SCRIPT)
	_upsert_crm_form_script(LEAD_FORM_UI_SCRIPT_NAME, "CRM Lead", "Form", LEAD_FORM_UI_SCRIPT)

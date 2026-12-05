"""Global Fenestration Settings and Price Structure management APIs."""

from __future__ import annotations

import json
import re
from types import SimpleNamespace

import frappe
from frappe import _
from frappe.utils import cint, flt

from onebook_fenestration.engine import (
	CostHead,
	EngineResult,
	PricingInput,
	RuleError,
	SeriesSnapshot,
	compute,
	price,
)
from onebook_fenestration.engine.formula import evaluate, evaluate_number
from onebook_fenestration.engine.pricing import _RESERVED
from onebook_fenestration.engine.types import ProfileSpec
from onebook_fenestration.pricing.doctype.price_structure.price_structure import (
	DISALLOWED_HEAD_KEYS,
	is_valid_head_key,
)
from onebook_fenestration.pricing.rates import build_pricing_input, resolve_pricing_defaults
from onebook_fenestration.series_studio.snapshot import get_snapshot

ALLOWED_CALC_TYPES = (
	"Formula",
	"Percentage",
	"Per Area Sqft",
	"Per Visible Perimeter Sqft",
	"Per Total Perimeter Sqft",
	"Fixed",
)
ALLOWED_VISIBILITY = (
	"Do not show in Quote",
	"Show in Quote Summary",
	"Show as Line Item",
)
ALLOWED_AFFECT = ("Increase", "Decrease")

RESERVED_VARIABLES = (
	{
		"key": "profile_cost",
		"label": "Profile Cost",
		"unit": "currency",
		"description": "Total aluminum profile buying cost from member weight (kg) x buying rate.",
		"sample": 4200.0,
	},
	{
		"key": "hardware_cost",
		"label": "Hardware Cost",
		"unit": "currency",
		"description": "Total hardware & accessory buying cost (excludes gaskets).",
		"sample": 1450.0,
	},
	{
		"key": "gasket_cost",
		"label": "Gasket Cost",
		"unit": "currency",
		"description": "Total EPDM / glazing gasket buying cost by metre.",
		"sample": 320.0,
	},
	{
		"key": "glass_cost",
		"label": "Glass Cost",
		"unit": "currency",
		"description": "Total glazing / glass panel buying cost by area (m²).",
		"sample": 2800.0,
	},
	{
		"key": "area_sqft",
		"label": "Area (sq.ft.)",
		"unit": "sq.ft.",
		"description": "Computed window frame area in square feet.",
		"sample": 15.5,
	},
	{
		"key": "area_m2",
		"label": "Area (m²)",
		"unit": "m²",
		"description": "Computed window frame area in square metres.",
		"sample": 1.44,
	},
	{
		"key": "window_kg",
		"label": "Window Weight (kg)",
		"unit": "kg",
		"description": "Total aluminum profile weight in kilograms.",
		"sample": 23.2,
	},
	{
		"key": "visible_perimeter_sqft",
		"label": "Visible Perimeter (sq.ft.)",
		"unit": "sq.ft.",
		"description": "Exposed profile surface area used for coating/wood finish pricing.",
		"sample": 9.4,
	},
	{
		"key": "total_perimeter_sqft",
		"label": "Total Perimeter (sq.ft.)",
		"unit": "sq.ft.",
		"description": "Full profile cross-section surface area used for anodizing.",
		"sample": 18.8,
	},
	{
		"key": "finish_type",
		"label": "Finish Type",
		"unit": "text",
		"description": "Selected surface finish category: Powder Coat, Anodized, Wood, or Mill.",
		"sample": "Powder Coat",
	},
	{
		"key": "finish_surcharge_pct",
		"label": "Finish Surcharge (%)",
		"unit": "%",
		"description": "Surcharge percentage configured on the selected Profile Finish.",
		"sample": 0.0,
	},
)

CALC_TYPE_METADATA = (
	{
		"value": "Formula",
		"label": "CustomFormula",
		"description": "Evaluate a custom expression using raw material variables or earlier heads.",
	},
	{
		"value": "Percentage",
		"label": "Percentage",
		"description": "Apply a percentage rate to one or more selected earlier cost heads.",
	},
	{
		"value": "Per Area Sqft",
		"label": "AreaSqftFg",
		"description": "Multiply Default Rate by total frame area (area_sqft).",
	},
	{
		"value": "Per Visible Perimeter Sqft",
		"label": "ProfileVisiblePerimeterSqft",
		"description": "Multiply Default Rate by visible profile perimeter area (sq.ft.).",
	},
	{
		"value": "Per Total Perimeter Sqft",
		"label": "ProfileTotalPerimeterSqft",
		"description": "Multiply Default Rate by total profile perimeter area (sq.ft.).",
	},
	{
		"value": "Fixed",
		"label": "Fixed",
		"description": "Add or subtract a flat per-window amount.",
	},
)


def _starter_heads(margin_pct: float, margin_label: str, margin_key: str) -> list[dict]:
	raw_sum = (
		"profile + profile_waste + powder + anodize + wood + hardware + glass + glass_waste"
	)
	return [
		{
			"key": "profile",
			"label": "Profile Cost",
			"calc": "Formula",
			"rate": 0,
			"formula": "profile_cost",
			"base": "",
			"condition": "",
			"include_in_total": 1,
			"visibility": "Do not show in Quote",
			"affect_on_total": "Increase",
			"user_rights": "System Manager, Fenestration Engineer",
		},
		{
			"key": "profile_waste",
			"label": "Profile Wastage",
			"calc": "Percentage",
			"rate": 6,
			"formula": "",
			"base": "profile",
			"condition": "",
			"include_in_total": 1,
			"visibility": "Do not show in Quote",
			"affect_on_total": "Increase",
			"user_rights": "System Manager, Fenestration Engineer",
		},
		{
			"key": "powder",
			"label": "Powder Coating",
			"calc": "Per Visible Perimeter Sqft",
			"rate": 36,
			"formula": "",
			"base": "",
			"condition": "finish_type == 'Powder Coat'",
			"include_in_total": 1,
			"visibility": "Do not show in Quote",
			"affect_on_total": "Increase",
			"user_rights": "System Manager, Fenestration Engineer",
		},
		{
			"key": "anodize",
			"label": "Anodizing",
			"calc": "Per Total Perimeter Sqft",
			"rate": 40,
			"formula": "",
			"base": "",
			"condition": "finish_type == 'Anodized'",
			"include_in_total": 1,
			"visibility": "Do not show in Quote",
			"affect_on_total": "Increase",
			"user_rights": "System Manager, Fenestration Engineer",
		},
		{
			"key": "wood",
			"label": "Wood Finish",
			"calc": "Per Visible Perimeter Sqft",
			"rate": 70,
			"formula": "",
			"base": "",
			"condition": "finish_type == 'Wood'",
			"include_in_total": 1,
			"visibility": "Do not show in Quote",
			"affect_on_total": "Increase",
			"user_rights": "System Manager, Fenestration Engineer",
		},
		{
			"key": "hardware",
			"label": "Hardware Cost",
			"calc": "Formula",
			"rate": 0,
			"formula": "hardware_cost + gasket_cost",
			"base": "",
			"condition": "",
			"include_in_total": 1,
			"visibility": "Do not show in Quote",
			"affect_on_total": "Increase",
			"user_rights": "System Manager, Fenestration Engineer",
		},
		{
			"key": "glass",
			"label": "Glass Cost",
			"calc": "Formula",
			"rate": 0,
			"formula": "glass_cost",
			"base": "",
			"condition": "",
			"include_in_total": 1,
			"visibility": "Do not show in Quote",
			"affect_on_total": "Increase",
			"user_rights": "System Manager, Fenestration Engineer",
		},
		{
			"key": "glass_waste",
			"label": "Glass Wastage",
			"calc": "Percentage",
			"rate": 1,
			"formula": "",
			"base": "glass",
			"condition": "",
			"include_in_total": 1,
			"visibility": "Do not show in Quote",
			"affect_on_total": "Increase",
			"user_rights": "System Manager, Fenestration Engineer",
		},
		{
			"key": "total_raw_material",
			"label": "Total Raw Material Cost",
			"calc": "Formula",
			"rate": 0,
			"formula": raw_sum,
			"base": "",
			"condition": "",
			"include_in_total": 0,
			"visibility": "Do not show in Quote",
			"affect_on_total": "Increase",
			"user_rights": "System Manager, Fenestration Engineer",
		},
		{
			"key": "fabrication",
			"label": "Fabrication Labour",
			"calc": "Per Area Sqft",
			"rate": 150,
			"formula": "",
			"base": "",
			"condition": "",
			"include_in_total": 1,
			"visibility": "Do not show in Quote",
			"affect_on_total": "Increase",
			"user_rights": "System Manager, Fenestration Engineer",
		},
		{
			"key": "installation",
			"label": "Installation Labour",
			"calc": "Per Area Sqft",
			"rate": 80,
			"formula": "",
			"base": "",
			"condition": "",
			"include_in_total": 1,
			"visibility": "Show in Quote Summary",
			"affect_on_total": "Increase",
			"user_rights": "System Manager, Fenestration Engineer, Sales Manager",
		},
		{
			"key": "subtotal_labour",
			"label": "Sub Total Including Labour",
			"calc": "Formula",
			"rate": 0,
			"formula": "total_raw_material + fabrication + installation",
			"base": "",
			"condition": "",
			"include_in_total": 0,
			"visibility": "Do not show in Quote",
			"affect_on_total": "Increase",
			"user_rights": "System Manager, Fenestration Engineer",
		},
		{
			"key": margin_key,
			"label": margin_label,
			"calc": "Percentage",
			"rate": margin_pct,
			"formula": "",
			"base": "subtotal_labour",
			"condition": "",
			"include_in_total": 1,
			"visibility": "Do not show in Quote",
			"affect_on_total": "Increase",
			"user_rights": "System Manager",
		},
	]


PRESET_TEMPLATES = {
	"retail_projects": {
		"key": "retail_projects",
		"label": "Retail Projects",
		"suggested_name": "Retail Projects",
		"description": "Full raw material, wastage, labour, subtotals, and 30% Retail Margin.",
		"heads": _starter_heads(30, "Retail Margin", "retail_margin"),
	},
	"commercial_projects": {
		"key": "commercial_projects",
		"label": "Commercial Projects",
		"suggested_name": "Commercial Projects",
		"description": "Full raw material, wastage, labour, subtotals, and 22% Commercial Margin.",
		"heads": _starter_heads(22, "Commercial Margin", "commercial_margin"),
	},
	"dealer_price": {
		"key": "dealer_price",
		"label": "Dealer Price",
		"suggested_name": "Dealer Price",
		"description": "Full raw material, wastage, labour, subtotals, and 12% Dealer Margin.",
		"heads": _starter_heads(12, "Dealer Margin", "dealer_margin"),
	},
}


def _require_logged_in() -> None:
	if frappe.session.user == "Guest":
		frappe.throw(_("Login required"), frappe.PermissionError)


def _parse_json_arg(value, default):
	if value is None or value == "":
		return default
	if isinstance(value, str):
		try:
			return json.loads(value)
		except (json.JSONDecodeError, TypeError) as exc:
			frappe.throw(_("Invalid JSON payload: {0}").format(exc))
	return value


def _split_rights(raw: str | list | None) -> list[str]:
	if isinstance(raw, list):
		return [str(r).strip() for r in raw if str(r).strip()]
	return [part.strip() for part in str(raw or "").split(",") if part.strip()]


def _join_rights(raw: str | list | None) -> str:
	return ", ".join(_split_rights(raw))


def _slugify_key(label: str, used: set[str], fallback: str = "head") -> str:
	raw = re.sub(r"[^a-zA-Z0-9_]+", "_", str(label or "").strip().lower()).strip("_")
	if not raw or raw[0].isdigit() or raw.startswith("_") or not is_valid_head_key(raw):
		raw = f"{fallback}_{raw.lstrip('_')}" if raw else fallback
	candidate = raw
	index = 2
	while candidate in used or not is_valid_head_key(candidate):
		candidate = f"{raw}_{index}"
		index += 1
	return candidate


def _normalize_head_row(raw_row: dict, idx: int, used_keys: set[str]) -> dict:
	if not isinstance(raw_row, dict):
		frappe.throw(_("Row {0}: invalid Cost Head entry").format(idx))
	label = str(raw_row.get("label") or "").strip()
	if not label:
		frappe.throw(_("Row {0}: Cost Head name is required").format(idx))
	raw_key = str(raw_row.get("key") or "").strip()
	if raw_key and not is_valid_head_key(raw_key):
		frappe.throw(
			_("Cost head '{0}': key '{1}' must be a valid non-reserved ASCII identifier").format(
				label, raw_key
			)
		)
	key = raw_key if raw_key else _slugify_key(label, used_keys)
	used_keys.add(key)

	calc = str(raw_row.get("calc") or "Formula").strip()
	if calc not in ALLOWED_CALC_TYPES:
		frappe.throw(_("Cost head {0}: unknown Calculation Type '{1}'").format(label, calc))

	include_in_total = 1 if cint(raw_row.get("include_in_total", 1)) else 0
	affect = str(raw_row.get("affect_on_total") or "Increase").strip()
	if affect not in ALLOWED_AFFECT:
		affect = "Increase"

	visibility = str(raw_row.get("visibility") or "Do not show in Quote").strip()
	if visibility not in ALLOWED_VISIBILITY:
		visibility = "Do not show in Quote"

	base_raw = raw_row.get("base")
	if isinstance(base_raw, list):
		base_parts = [str(part).strip() for part in base_raw if str(part).strip()]
	else:
		base_parts = [part.strip() for part in str(base_raw or "").split(",") if part.strip()]
	base = ",".join(dict.fromkeys(base_parts))

	return {
		"key": key,
		"label": label,
		"calc": calc,
		"rate": flt(raw_row.get("rate")),
		"formula": str(raw_row.get("formula") or "").strip(),
		"base": base,
		"condition": str(raw_row.get("condition") or "").strip(),
		"include_in_total": include_in_total,
		"user_rights": _join_rights(raw_row.get("roles") if "roles" in raw_row else raw_row.get("user_rights")),
		"visibility": visibility,
		"affect_on_total": affect,
	}


def _serialize_head(row) -> dict:
	rights_list = _split_rights(row.get("user_rights"))
	return {
		"idx": cint(row.idx),
		"key": row.key,
		"label": row.label,
		"calc": row.calc,
		"rate": flt(row.rate),
		"formula": row.formula or "",
		"base": row.base or "",
		"condition": row.condition or "",
		"include_in_total": bool(cint(row.include_in_total)),
		"user_rights": ", ".join(rights_list),
		"roles": rights_list,
		"visibility": row.get("visibility") or "Do not show in Quote",
		"affect_on_total": row.get("affect_on_total") or "Increase",
	}


def _serialize_structure(doc, settings_default: str | None = None, usage_count: int = 0) -> dict:
	return {
		"name": doc.name,
		"structure_name": doc.structure_name,
		"is_default": bool(cint(doc.is_default)),
		"is_settings_default": doc.name == settings_default,
		"usage_count": cint(usage_count),
		"modified": str(doc.modified or ""),
		"heads": [_serialize_head(row) for row in (doc.heads or [])],
	}


def _available_roles() -> list[str]:
	if not frappe.has_permission("Role", "read"):
		return [
			"System Manager",
			"Fenestration Engineer",
			"Sales Manager",
			"Sales User",
			"Fenestration Dealer",
			"Fenestration Fabrication Partner",
		]
	rows = frappe.get_all(
		"Role",
		filters={"disabled": 0, "name": ("not in", ["Guest", "All", "Desk User"])},
		pluck="name",
		order_by="name asc",
		limit_page_length=200,
	)
	return list(rows)


def _sync_settings_default_structure(structure_name: str) -> None:
	settings = frappe.get_single("Fenestration Settings")
	if settings.default_price_structure != structure_name:
		frappe.has_permission("Fenestration Settings", "write", throw=True)
		settings.default_price_structure = structure_name
		settings.save()
	frappe.clear_cache(doctype="Fenestration Settings")


def _dry_run_heads(cost_heads: tuple[CostHead, ...]) -> None:
	"""Validate formula & condition syntax for every row even when conditioned inactive during preview."""
	earlier: set[str] = set()
	for head in cost_heads:
		if head.key in earlier or head.key in DISALLOWED_HEAD_KEYS:
			raise RuleError(f"{head.key}: duplicate or reserved cost head key")
		if not is_valid_head_key(head.key):
			raise RuleError(f"{head.key}: invalid identifier")
		if head.calc == "Formula" and not head.formula:
			raise RuleError(f"{head.key}: Formula head needs a formula")
		if head.calc == "Percentage":
			bases = [part.strip() for part in (head.base or "").split(",") if part.strip()]
			if not bases or not set(bases) <= earlier:
				raise RuleError(f"{head.key}: Percentage base must list earlier heads")
		sample_vars = {
			name: ("Mill" if name == "finish_type" else float(idx + 11.5))
			for idx, name in enumerate(sorted(_RESERVED))
		}
		variables = sample_vars | {name: float(idx + 101.25) for idx, name in enumerate(sorted(earlier))}
		if head.formula:
			evaluate_number(head.formula, variables, head.key)
		if head.condition:
			evaluate(head.condition, variables, head.key)
		earlier.add(head.key)


@frappe.whitelist()
def get_global_settings() -> dict:
	"""Return Fenestration Settings values, dropdown options, summary counts, and permissions."""
	_require_logged_in()
	frappe.has_permission("Fenestration Settings", "read", throw=True)
	settings = frappe.get_cached_doc("Fenestration Settings")

	price_lists = (
		frappe.get_list(
			"Price List",
			filters={"enabled": 1},
			fields=["name", "price_list_name", "currency", "buying", "selling"],
			order_by="buying desc, name asc",
			limit_page_length=200,
		)
		if frappe.has_permission("Price List", "read")
		else []
	)

	structures = (
		frappe.get_list(
			"Price Structure",
			fields=["name", "structure_name", "is_default"],
			order_by="is_default desc, structure_name asc",
			limit_page_length=200,
		)
		if frappe.has_permission("Price Structure", "read")
		else []
	)
	head_counts: dict[str, int] = {}
	if structures:
		parent_names = [s["name"] for s in structures]
		count_rows = frappe.db.sql(
			"""
			SELECT parent, COUNT(*) AS cnt
			FROM `tabCost Head`
			WHERE parenttype = 'Price Structure' AND parent IN %s
			GROUP BY parent
			""",
			(tuple(parent_names),),
			as_dict=True,
		)
		head_counts = {row["parent"]: cint(row["cnt"]) for row in count_rows}
	for s in structures:
		s["is_default"] = bool(cint(s.get("is_default")))
		s["head_count"] = head_counts.get(s["name"], 0)

	finishes = (
		frappe.get_list(
			"Profile Finish",
			fields=["name", "finish_name", "finish_type", "color"],
			order_by="finish_name asc",
			limit_page_length=200,
		)
		if frappe.has_permission("Profile Finish", "read")
		else []
	)

	glazing_rule_count = 0
	if frappe.db.exists("DocType", "Fenestration Glazing Settings"):
		raw_rules = frappe.db.get_single_value("Fenestration Glazing Settings", "rules_json")
		try:
			parsed_rules = json.loads(raw_rules) if raw_rules else []
			glazing_rule_count = len(parsed_rules) if isinstance(parsed_rules, list) else 0
		except Exception:
			glazing_rule_count = 0

	return {
		"ok": True,
		"settings": {
			"cost_price_list": settings.cost_price_list or "",
			"default_price_structure": settings.default_price_structure or "",
			"default_finish": settings.default_finish or "",
			"billing_area_basis": settings.billing_area_basis or "Frame size",
			"cut_kerf_mm": flt(settings.cut_kerf_mm),
			"bar_trim_mm": flt(settings.bar_trim_mm),
			"min_rest_mm": flt(settings.min_rest_mm),
		},
		"options": {
			"price_lists": price_lists,
			"price_structures": structures,
			"finishes": finishes,
			"billing_area_bases": ["Frame size"],
		},
		"summary": {
			"price_structures_count": len(structures),
			"default_structure_heads": head_counts.get(settings.default_price_structure or "", 0),
			"glazing_rules_count": glazing_rule_count,
		},
		"permissions": {
			"can_write_settings": bool(frappe.has_permission("Fenestration Settings", "write")),
			"can_read_price_structure": bool(frappe.has_permission("Price Structure", "read")),
			"can_write_price_structure": bool(frappe.has_permission("Price Structure", "write")),
			"can_create_price_structure": bool(frappe.has_permission("Price Structure", "create")),
			"can_delete_price_structure": bool(frappe.has_permission("Price Structure", "delete")),
			"can_read_glazing": bool(frappe.has_permission("Fenestration Glass", "read")),
		},
	}


@frappe.whitelist(methods=["POST"])
def save_global_settings(values: dict | str) -> dict:
	"""Persist Fenestration Settings fields cleanly and sync default Price Structure."""
	_require_logged_in()
	frappe.has_permission("Fenestration Settings", "write", throw=True)
	payload = _parse_json_arg(values, {})
	if not isinstance(payload, dict):
		return {"ok": False, "message": _("Invalid settings payload")}

	doc = frappe.get_single("Fenestration Settings")
	link_fields = ("cost_price_list", "default_price_structure", "default_finish", "billing_area_basis")
	for fieldname in link_fields:
		if fieldname in payload:
			doc.set(fieldname, payload.get(fieldname) or None)

	for fieldname in ("cut_kerf_mm", "bar_trim_mm", "min_rest_mm"):
		if fieldname in payload and payload.get(fieldname) not in (None, ""):
			val = flt(payload.get(fieldname))
			if val < 0:
				return {"ok": False, "message": _("{0} cannot be negative").format(fieldname)}
			doc.set(fieldname, val)

	try:
		doc.save()
		if "default_price_structure" in payload:
			target_default = payload.get("default_price_structure") or ""
			if target_default and frappe.db.exists("Price Structure", target_default):
				ps = frappe.get_doc("Price Structure", target_default)
				if not cint(ps.is_default):
					ps.is_default = 1
					ps.save(ignore_permissions=True)
					frappe.clear_cache(doctype="Price Structure")
			elif not target_default:
				frappe.db.set_value("Price Structure", {"is_default": 1}, "is_default", 0)
				frappe.clear_cache(doctype="Price Structure")
		frappe.clear_cache(doctype="Fenestration Settings")
	except frappe.ValidationError as exc:
		return {"ok": False, "message": str(exc)}

	return get_global_settings()


@frappe.whitelist()
def list_price_structures() -> dict:
	"""Return all Price Structures with ordered Cost Heads, metadata, roles, and simulator samples."""
	_require_logged_in()
	frappe.has_permission("Price Structure", "read", throw=True)
	settings = frappe.get_cached_doc("Fenestration Settings")
	default_name = settings.default_price_structure or ""

	names = frappe.get_list(
		"Price Structure",
		pluck="name",
		order_by="is_default desc, structure_name asc",
		limit_page_length=200,
	)

	usage_rows = frappe.db.sql(
		"""
		SELECT price_structure, COUNT(*) AS cnt
		FROM `tabWindow Design`
		WHERE IFNULL(price_structure, '') != ''
		GROUP BY price_structure
		""",
		as_dict=True,
	)
	usage_map = {row["price_structure"]: cint(row["cnt"]) for row in usage_rows}

	structures = [
		_serialize_structure(
			frappe.get_doc("Price Structure", name),
			settings_default=default_name,
			usage_count=usage_map.get(name, 0),
		)
		for name in names
	]

	sample_designs = []
	if frappe.has_permission("Window Design", "read"):
		sample_designs = frappe.get_list(
			"Window Design",
			filters={"superseded_by": ("is", "not set")},
			fields=["name", "design_ref", "design_name", "project", "series_version", "finish"],
			order_by="modified desc",
			limit_page_length=25,
		)

	return {
		"ok": True,
		"structures": structures,
		"default_price_structure": default_name,
		"cost_price_list": settings.cost_price_list or "",
		"roles": _available_roles(),
		"reserved_variables": list(RESERVED_VARIABLES),
		"calc_types": list(CALC_TYPE_METADATA),
		"visibility_options": list(ALLOWED_VISIBILITY),
		"affect_options": list(ALLOWED_AFFECT),
		"preset_templates": [
			{
				"key": tpl["key"],
				"label": tpl["label"],
				"suggested_name": tpl["suggested_name"],
				"description": tpl["description"],
			}
			for tpl in PRESET_TEMPLATES.values()
		],
		"sample_designs": sample_designs,
		"permissions": {
			"read": True,
			"write": bool(frappe.has_permission("Price Structure", "write")),
			"create": bool(frappe.has_permission("Price Structure", "create")),
			"delete": bool(frappe.has_permission("Price Structure", "delete")),
		},
	}


@frappe.whitelist(methods=["POST"])
def create_price_structure(
	structure_name: str,
	copy_from: str | None = None,
	template: str | None = None,
	is_default: int | bool = 0,
) -> dict:
	"""Create a new Price Structure (blank, cloned from an existing one, or seeded from a preset)."""
	_require_logged_in()
	frappe.has_permission("Price Structure", "create", throw=True)
	name = str(structure_name or "").strip()
	if not name:
		return {"ok": False, "message": _("Price Structure name is required")}
	if frappe.db.exists("Price Structure", name):
		return {"ok": False, "message": _("Price Structure '{0}' already exists").format(name)}

	heads_payload: list[dict] = []
	if copy_from:
		if not frappe.db.exists("Price Structure", copy_from):
			return {"ok": False, "message": _("Source Price Structure '{0}' was not found").format(copy_from)}
		frappe.has_permission("Price Structure", "read", copy_from, throw=True)
		source_doc = frappe.get_doc("Price Structure", copy_from)
		used: set[str] = set()
		for idx, row in enumerate(source_doc.heads or [], start=1):
			heads_payload.append(_normalize_head_row(_serialize_head(row), idx, used))
	elif template and template in PRESET_TEMPLATES:
		used = set()
		for idx, row in enumerate(PRESET_TEMPLATES[template]["heads"], start=1):
			heads_payload.append(_normalize_head_row(row, idx, used))

	doc = frappe.get_doc(
		{
			"doctype": "Price Structure",
			"structure_name": name,
			"is_default": 1 if cint(is_default) else 0,
			"heads": heads_payload,
		}
	)
	try:
		if cint(is_default):
			current_default = frappe.db.get_single_value("Fenestration Settings", "default_price_structure")
			if current_default != name:
				frappe.has_permission("Fenestration Settings", "write", throw=True)
		doc.insert()
		if cint(is_default):
			_sync_settings_default_structure(doc.name)
		frappe.clear_cache(doctype="Price Structure")
	except frappe.ValidationError as exc:
		return {"ok": False, "message": str(exc)}

	settings_default = frappe.db.get_single_value("Fenestration Settings", "default_price_structure")
	return {"ok": True, "structure": _serialize_structure(doc, settings_default=settings_default)}


@frappe.whitelist(methods=["POST"])
def save_price_structure(
	name: str,
	heads: list | str,
	is_default: int | bool = 0,
	new_name: str | None = None,
) -> dict:
	"""Validate and save ordered Cost Heads & Reporting Elements on a Price Structure."""
	_require_logged_in()
	target_name = str(name or "").strip()
	if not target_name or not frappe.db.exists("Price Structure", target_name):
		return {"ok": False, "message": _("Price Structure '{0}' not found").format(target_name)}
	frappe.has_permission("Price Structure", "write", target_name, throw=True)

	raw_heads = _parse_json_arg(heads, [])
	if not isinstance(raw_heads, list):
		return {"ok": False, "message": _("Cost heads must be a list")}

	frappe.db.savepoint("save_price_structure")
	try:
		doc = frappe.get_doc("Price Structure", target_name)
		used_keys: set[str] = set()
		normalized = [
			_normalize_head_row(row, idx, used_keys) for idx, row in enumerate(raw_heads, start=1)
		]

		settings_default = frappe.db.get_single_value("Fenestration Settings", "default_price_structure")
		want_default = 1 if cint(is_default) else 0
		if not want_default and (cint(doc.is_default) or settings_default == target_name):
			frappe.throw(
				_("Set another Price Structure as default before unsetting '{0}'.").format(target_name)
			)
		if want_default and settings_default != (str(new_name or "").strip() or target_name):
			frappe.has_permission("Fenestration Settings", "write", throw=True)

		doc.is_default = want_default
		doc.set("heads", normalized)
		# Validate heads and formulas BEFORE any rename_doc so failed saves stay 100% atomic.
		doc.validate()

		trimmed_new = str(new_name or "").strip()
		if trimmed_new and trimmed_new != target_name:
			if frappe.db.exists("Price Structure", trimmed_new):
				frappe.throw(_("Price Structure '{0}' already exists").format(trimmed_new))
			target_name = frappe.rename_doc("Price Structure", target_name, trimmed_new)
			doc = frappe.get_doc("Price Structure", target_name)
			doc.is_default = want_default
			doc.set("heads", normalized)

		doc.save()
		if want_default:
			_sync_settings_default_structure(doc.name)
		frappe.clear_cache(doctype="Price Structure")
	except frappe.ValidationError as exc:
		frappe.db.rollback(save_point="save_price_structure")
		frappe.clear_messages()
		return {"ok": False, "message": str(exc)}

	settings_default = frappe.db.get_single_value("Fenestration Settings", "default_price_structure")
	return {"ok": True, "structure": _serialize_structure(doc, settings_default=settings_default)}


@frappe.whitelist(methods=["POST"])
def delete_price_structure(name: str) -> dict:
	"""Delete a non-default Price Structure that is not referenced by any Window Design."""
	_require_logged_in()
	target = str(name or "").strip()
	if not target or not frappe.db.exists("Price Structure", target):
		return {"ok": False, "message": _("Price Structure '{0}' not found").format(target)}
	frappe.has_permission("Price Structure", "delete", target, throw=True)

	doc = frappe.get_doc("Price Structure", target)
	settings_default = frappe.db.get_single_value("Fenestration Settings", "default_price_structure")
	if cint(doc.is_default) or settings_default == target:
		return {
			"ok": False,
			"message": _("Cannot delete the default Price Structure. Set another structure as default first."),
		}

	used_count = frappe.db.count("Window Design", {"price_structure": target})
	if used_count:
		return {
			"ok": False,
			"message": _("{0} Window Design(s) reference '{1}'. Reassign them before deleting.").format(
				used_count, target
			),
		}

	frappe.delete_doc("Price Structure", target)
	frappe.clear_cache(doctype="Price Structure")
	return {"ok": True}


def _sample_engine_and_input(
	cost_heads: tuple[CostHead, ...],
	finish_type: str = "Powder Coat",
	area_sqft: float = 15.5,
	window_kg: float = 23.2,
) -> tuple[EngineResult, SeriesSnapshot, PricingInput]:
	area_sqft = max(flt(area_sqft) or 15.5, 0.1)
	area_m2 = area_sqft / 10.764
	side_mm = (area_m2**0.5) * 1000.0
	window_kg = max(flt(window_kg) or 23.2, 0.1)
	perimeter_mm = 4.0 * side_mm
	kg_per_m = window_kg / (perimeter_mm / 1000.0)
	sample_member = SimpleNamespace(profile="SAMPLE_FRAME", length=perimeter_mm)
	sample_bom = (
		SimpleNamespace(item="HW-LOCK", group="Hardware", qty=1, length=0),
		SimpleNamespace(item="GSK-OUT", group="Gasket", qty=0, length=perimeter_mm),
	)
	sample_glass = (
		SimpleNamespace(
			glass="SAMPLE_GLASS",
			material="glass",
			width=side_mm,
			height=side_mm,
			panel="F1",
			path="F1",
		),
	)
	result = EngineResult(
		members=[sample_member],
		glass=list(sample_glass),
		bom=list(sample_bom),
		shutter_kg={},
		window_kg=round(window_kg, 4),
		area_m2=round(area_m2, 4),
		area_sqft=round(area_sqft, 4),
	)
	snapshot = SimpleNamespace(
		profiles={
			"SAMPLE_FRAME": ProfileSpec(
				code="SAMPLE_FRAME",
				name="Sample Frame",
				kg_per_m=kg_per_m,
				bar_lengths=(6500.0,),
				visible_perimeter_mm=200.0,
				total_perimeter_mm=400.0,
			)
		}
	)
	# Default realistic buying prices so unit preview produces concrete INR outputs immediately
	profile_rate = 300.0
	hardware_rate = 950.0
	gasket_rate = 45.0
	glass_rate = 1800.0
	pricing = PricingInput(
		heads=cost_heads,
		profile_rates={"SAMPLE_FRAME": profile_rate},
		item_rates={"HW-LOCK": hardware_rate, "GSK-OUT": gasket_rate},
		glass_rates={"SAMPLE_GLASS": glass_rate},
		finish_type=finish_type or "Powder Coat",
		missing=(),
		profile_perimeters={"SAMPLE_FRAME": (200.0, 400.0)},
		finish_surcharge_pct=12.0 if finish_type == "Wood" else 0.0,
	)
	return result, snapshot, pricing


@frappe.whitelist(methods=["POST"])
def preview_price_structure(
	heads: list | str,
	design_name: str | None = None,
	finish_type: str = "Powder Coat",
	area_sqft: float = 15.5,
	window_kg: float = 23.2,
) -> dict:
	"""Simulate an unsaved Price Structure against a real Window Design or sample window."""
	_require_logged_in()
	frappe.has_permission("Price Structure", "write", throw=True)
	if design_name is not None and not isinstance(design_name, str):
		return {"ok": False, "message": _("Invalid design reference")}
	if design_name:
		frappe.has_permission("Window Design", "read", design_name, throw=True)

	raw_heads = _parse_json_arg(heads, [])
	if not isinstance(raw_heads, list):
		return {"ok": False, "message": _("Cost heads must be a list")}

	used_keys: set[str] = set()
	try:
		normalized = [
			_normalize_head_row(row, idx, used_keys) for idx, row in enumerate(raw_heads, start=1)
		]
	except frappe.ValidationError as exc:
		return {"ok": False, "message": str(exc)}

	cost_heads = tuple(
		CostHead(
			key=r["key"],
			label=r["label"],
			calc=r["calc"],
			rate=flt(r["rate"]),
			formula=r["formula"],
			base=r["base"],
			condition=r["condition"],
			include_in_total=bool(r["include_in_total"]),
			visibility=r["visibility"],
			affect_on_total=r["affect_on_total"],
			user_rights=r["user_rights"],
		)
		for r in normalized
	)

	source_label = f"Sample Window ({flt(area_sqft) or 15.5:g} sq.ft · {finish_type})"
	try:
		_dry_run_heads(cost_heads)
		if design_name:
			design_doc = frappe.get_doc("Window Design", design_name)
			finish, _ps = resolve_pricing_defaults(design_doc.finish, design_doc.price_structure)
			snapshot = get_snapshot(design_doc.series_version)
			result = compute(json.loads(design_doc.design_json), snapshot)
			price_list = frappe.get_cached_doc("Fenestration Settings").cost_price_list
			base_input = build_pricing_input(
				snapshot,
				result,
				finish or "GREY",
				_ps or "",
				price_list,
				heads=cost_heads,
			)
			pricing_input = base_input
			source_label = f"{design_doc.design_ref or design_doc.name} ({result.area_sqft:.2f} sq.ft · {base_input.finish_type})"
		else:
			result, snapshot, pricing_input = _sample_engine_and_input(
				cost_heads,
				finish_type=finish_type,
				area_sqft=area_sqft,
				window_kg=window_kg,
			)
		breakdown = price(result, snapshot, pricing_input)
	except (RuleError, frappe.ValidationError, ValueError, TypeError) as exc:
		return {"ok": False, "message": str(exc)}

	return {
		"ok": True,
		"source_label": source_label,
		"area_sqft": round(result.area_sqft, 3),
		"unit_price": breakdown.unit_price,
		"rate_per_sqft": breakdown.rate_per_sqft,
		"lines": [
			{
				"key": line.key,
				"label": line.label,
				"amount": line.amount,
				"include_in_total": line.include_in_total,
				"visibility": line.visibility,
				"affect_on_total": line.affect_on_total,
			}
			for line in breakdown.lines
		],
		"issues": [{"severity": i.severity, "message": i.message} for i in breakdown.issues],
		"variables": {
			k: v
			for k, v in breakdown.variables.items()
			if k in {var["key"] for var in RESERVED_VARIABLES}
		},
	}

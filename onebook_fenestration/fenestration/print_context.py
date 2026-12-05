import json
import re

import frappe
from frappe import _
from frappe.utils import cint, escape_html, flt

from onebook_fenestration.engine import compute
from onebook_fenestration.engine.layout import layout
from onebook_fenestration.fenestration.quotation import TRANSPORT_ITEM, _typology, current_designs
from onebook_fenestration.fenestration.quote_party import company_address
from onebook_fenestration.series_studio.snapshot import get_snapshot

DESIGN_FIELDS = (
	"name",
	"design_ref",
	"design_name",
	"qty",
	"floor",
	"location",
	"series_version",
	"finish",
	"design_json",
	"result_json",
	"unit_price",
	"rate_per_sqft",
	"line_total",
	"area_m2",
	"area_sqft",
	"window_kg",
	"design_svg",
)


def design_rows(doc) -> list[dict]:
	"""Plain dicts, one per window design of a Quotation or Fenestration Project, for the print formats."""
	if doc.doctype == "Quotation":
		rows = (_quoted_row(item) for item in doc.items if item.fen_window_design)
		return [row for row in rows if row]
	return [_row(design) for design in _project_designs(doc)]


def _project_designs(doc) -> list:
	return current_designs(doc.name, DESIGN_FIELDS)


POSITION_ORDER = "BTLRHW"


def assembly_summary(doc) -> list[dict]:
	"""Current designs of a project grouped by width x height, largest first, for the Assembly Summary format."""
	groups: dict[tuple, dict] = {}
	for row in [_row(d) for d in current_designs(doc.name, DESIGN_FIELDS)]:
		group = groups.setdefault(
			(row["width"], row["height"]),
			{
				"width": row["width"],
				"height": row["height"],
				"refs": [],
				"qty": 0,
				"area_sqft": 0,
				"weight_kg": 0,
				"series": row["series"],
				"typology": row["typology"],
				"finishes": [],
				"glasses": [],
				"svg": row["svg"],
			},
		)
		group["refs"].append(row["ref"])
		group["qty"] += row["qty"]
		group["area_sqft"] += row["area_sqft"] * row["qty"]
		group["weight_kg"] += row["weight"] * row["qty"]
		if row["finish"] and row["finish"] not in group["finishes"]:
			group["finishes"].append(row["finish"])
		for g in row["glass"]:
			if g and g not in group["glasses"]:
				group["glasses"].append(g)
		if not group["svg"] and row["svg"]:
			group["svg"] = row["svg"]
	result = sorted(groups.values(), key=lambda g: (g["width"] or 0, g["height"] or 0), reverse=True)
	for group in result:
		group["refs"] = ", ".join(group["refs"])
		group["area_sqft"] = round(group["area_sqft"], 3)
		group["weight_kg"] = round(group["weight_kg"], 2)
		group["finishes"] = ", ".join(group["finishes"])
		group["glasses"] = ", ".join(group["glasses"])
	return result


def assembly_detail(doc) -> list[dict]:
	"""One block per current design with its cut pieces and glazing schedule for the Assembly Detail format."""
	return [_detail_block(design) for design in current_designs(doc.name, DESIGN_FIELDS)]


def _detail_block(design) -> dict:
	row = _row(design)
	snapshot = get_snapshot(design.series_version)
	computed = compute(json.loads(design.design_json or "{}"), snapshot)
	design_qty = design.qty or 1
	counts: dict[tuple, int] = {}
	for m in computed.members:
		key = (m.panel, m.position, m.profile, m.length, f"{m.angles[0]}/{m.angles[1]}", m.role)
		counts[key] = counts.get(key, 0) + 1
	pieces = []
	for (panel, position, profile, length, angles, role), count in counts.items():
		prof_spec = snapshot.profiles.get(profile)
		kg_per_m = prof_spec.kg_per_m if prof_spec else 0.0
		total_qty = count * design_qty
		pieces.append(
			{
				"panel": escape_html(panel),
				"position": position,
				"role": escape_html(role),
				"profile": escape_html(profile),
				"profile_name": _profile_names(snapshot, [profile]),
				"length": length,
				"angles": angles,
				"qty_per_window": count,
				"total_qty": total_qty,
				"weight_kg": round((length / 1000.0) * kg_per_m * total_qty, 3),
			}
		)
	pieces.sort(key=lambda p: (p["panel"], _position_rank(p["position"])))
	glazing = _detail_glazing(computed.glass, snapshot, design_qty)
	return {
		**{
			key: row[key]
			for key in (
				"ref",
				"name",
				"qty",
				"width",
				"height",
				"svg",
				"series",
				"finish",
				"finish_color",
				"floor",
				"location",
				"area_m2",
				"area_sqft",
				"weight",
			)
		},
		"total_weight": round(row["weight"] * design_qty, 2),
		"pieces": pieces,
		"glazing": glazing,
	}


def _detail_glazing(panes, snapshot, design_qty: int) -> list[dict]:
	grouped: dict[tuple, int] = {}
	for pane in panes:
		key = (round(pane.width, 1), round(pane.height, 1), pane.glass, pane.material)
		grouped[key] = grouped.get(key, 0) + 1
	result = []
	for (w, h, code, material), count in grouped.items():
		label = (
			"Steel"
			if material == "steel"
			else (snapshot.glasses[code].name if code in snapshot.glasses else code)
		)
		total_qty = count * design_qty
		result.append(
			{
				"glass": escape_html(code or ""),
				"glass_name": escape_html(label or ""),
				"width": w,
				"height": h,
				"qty_per_window": count,
				"total_qty": total_qty,
				"area_m2": round((w * h / 1_000_000.0) * total_qty, 3),
			}
		)
	return result


def _position_rank(position: str) -> int:
	return POSITION_ORDER.index(position) if position in POSITION_ORDER else len(POSITION_ORDER)


def _safe_logo_url(url: str | None) -> str:
	raw = str(url or "").strip()
	if not raw:
		return ""
	if raw.startswith(("/", "http://", "https://")):
		return escape_html(raw)
	return ""


def company_header(company: str | None) -> dict:
	"""Name, logo, contact and address lines of the company, for print formats."""
	company = company or frappe.defaults.get_global_default("company")
	address = company_address(company) if company else None
	comp = (
		frappe.db.get_value(
			"Company",
			company,
			("company_logo", "phone_no", "email", "website", "tax_id"),
			as_dict=True,
		)
		if company
		else None
	) or {}
	addr_meta = _address_details(address) if address else {}
	return {
		"name": escape_html(company or ""),
		"logo": _safe_logo_url(comp.get("company_logo")),
		"address": escape_html(addr_meta.get("line") or ""),
		"phone": escape_html(comp.get("phone_no") or addr_meta.get("phone") or ""),
		"email": escape_html(comp.get("email") or addr_meta.get("email_id") or ""),
		"website": escape_html(comp.get("website") or ""),
		"tax_id": escape_html(comp.get("tax_id") or addr_meta.get("gstin") or ""),
	}


def _address_details(address: str) -> dict:
	addr_fields = ["address_line1", "address_line2", "city", "state", "pincode", "phone", "email_id"]
	has_gstin = frappe.get_meta("Address").has_field("gstin")
	if has_gstin:
		addr_fields.append("gstin")
	values = frappe.db.get_value("Address", address, addr_fields, as_dict=True) or {}
	line = ", ".join(
		values[f] for f in ("address_line1", "address_line2", "city", "state", "pincode") if values.get(f)
	)
	return {
		"line": line,
		"phone": values.get("phone") or "",
		"email_id": values.get("email_id") or "",
		"gstin": values.get("gstin") or "" if has_gstin else "",
	}


def _safe_address_html(raw: str | None) -> str:
	if not raw:
		return ""
	parts = re.split(r"(?:<br\s*/?>|\r?\n)+", str(raw), flags=re.IGNORECASE)
	return "<br>".join(escape_html(p.strip()) for p in parts if p.strip())


def quote_totals(doc, rows: list[dict]) -> dict:
	"""Summary figures for the quotation total table, all taken from the Quotation itself."""
	lines = [item for item in doc.items if item.item_code != TRANSPORT_ITEM]
	area = sum(row["area_sqft"] * flt(row["qty"]) for row in rows)
	disable_rt = cint(doc.get("disable_rounded_total"))
	raw_rt = flt(doc.get("rounded_total"))
	raw_adj = flt(doc.get("rounding_adjustment"))
	if disable_rt or (raw_rt == 0 and flt(doc.grand_total) != 0 and raw_adj == 0):
		grand_total = flt(doc.grand_total)
		rounding_adjustment = 0.0
	else:
		grand_total = raw_rt or flt(doc.grand_total)
		rounding_adjustment = raw_adj
	matched_designs = {row.get("name_id") for row in rows if row.get("name_id")}
	extra_items = [
		{
			"idx": item.idx,
			"item_code": escape_html(item.item_code or ""),
			"item_name": escape_html(item.item_name or item.item_code or ""),
			"description": escape_html(re.sub(r"<[^>]+>", " ", str(item.description or "")).strip()),
			"qty": flt(item.qty),
			"uom": escape_html(item.uom or item.stock_uom or "Nos"),
			"rate": flt(item.rate),
			"amount": flt(item.amount),
		}
		for item in lines
		if not item.fen_window_design or item.fen_window_design not in matched_designs
	]
	tax_lines = [
		{
			"description": escape_html(re.sub(r"<[^>]+>", "", str(t.description or "Tax")).strip() or "Tax"),
			"rate": flt(t.rate),
			"tax_amount": flt(t.tax_amount),
		}
		for t in (doc.get("taxes") or [])
		if flt(t.tax_amount) or flt(t.rate)
	]
	party_display = (doc.get("customer_name") or "").strip()
	if not party_display and doc.get("quotation_to") == "CRM Deal" and doc.get("party_name"):
		from onebook_fenestration.crm.quotation import get_deal_display_details

		party_display = get_deal_display_details(doc.party_name).get("deal_display_name") or doc.party_name
	return {
		"windows": sum(flt(item.qty) for item in lines),
		"window_qty": sum(flt(row["qty"]) for row in rows),
		"area_sqft": round(area, 3),
		"basic_value": sum(flt(item.amount) for item in lines),
		"transport": sum(flt(item.amount) for item in doc.items if item.item_code == TRANSPORT_ITEM),
		"discount_amount": flt(doc.get("discount_amount")),
		"project_cost": flt(doc.net_total),
		"gst": flt(doc.total_taxes_and_charges),
		"tax_lines": tax_lines,
		"rounding_adjustment": rounding_adjustment,
		"grand_total": grand_total,
		"avg_rate": round(flt(doc.net_total) / area, 2) if area else 0,
		"avg_rate_incl_gst": round(grand_total / area, 2) if area else 0,
		"extra_items": extra_items,
		"party_display": escape_html(party_display or doc.get("party_name") or ""),
		"address_display_html": _safe_address_html(doc.get("address_display")),
	}


def _quoted_row(item) -> dict | None:
	"""A design row priced as the Quotation line says, not as the design is priced now."""
	design = frappe.db.get_value("Window Design", item.fen_window_design, DESIGN_FIELDS, as_dict=True)
	if not design:
		return None
	row = _row(design)
	row.update(
		name_id=design.name,
		qty=flt(item.qty or 0),
		unit_price=flt(item.rate),
		value=flt(item.amount),
		rate_per_sqft=round(flt(item.rate) / row["area_sqft"], 2) if row["area_sqft"] else 0,
	)
	return row


ROLE_LABELS = {
	"frame": "Outer",
	"sash": "Sash",
	"mullion": "Mullion",
	"transom": "Transom",
	"bead": "Bead",
	"track": "Track",
	"threshold": "Threshold",
	"glass_adaptor": "Adaptor",
}
ACCESSORY_KEYWORDS = (
	("Handle Type", ("HANDLE", "COCKSPUR")),
	("Friction", ("FRICTION",)),
	("Locking Hardware", ("ESPAG", "LOCK", "MULTIPOINT", "CREMONE", "CYLINDER", "SHOOTBOLT", "BOLT", "STRIKER")),
	("Hinge", ("HINGE",)),
	("Roller", ("ROLLER", "WHEEL")),
	("Arm Restrictor", ("RESTRICTOR", "LIMITER")),
	("Closer", ("CLOSER",)),
)


def _node_has_mesh(node) -> bool:
	if not isinstance(node, dict):
		return False
	if node.get("type") == "mesh" or bool(node.get("mesh")) or bool(node.get("flymesh")):
		return True
	if "mesh" in str(node.get("sashConfig") or "").lower():
		return True
	return any(_node_has_mesh(child) for child in (node.get("children") or []))


def _format_floor_location(floor: str | None, location: str | None) -> str:
	fl = (floor or "").strip()
	loc = (location or "").strip()
	if fl and "floor" not in fl.lower():
		fl = f"Floor {fl}"
	if fl and loc:
		return escape_html(f"{fl} - {loc}")
	return escape_html(fl or loc)


def _format_glass_spec(cells, result_glass: list[dict], snapshot) -> str:
	pane_codes: list[str] = [cell.node.get("glass") or "" for cell in cells if cell.node.get("glass")]
	if not pane_codes:
		pane_codes = [pane.get("glass") or "" for pane in result_glass if pane.get("glass")]
	if not pane_codes:
		return ""
	by_code: dict[str, list[int]] = {}
	for idx, code in enumerate(pane_codes, 1):
		by_code.setdefault(code, []).append(idx)
	parts = []
	for code, idxs in by_code.items():
		label = snapshot.glasses[code].name if code in snapshot.glasses else code
		idx_str = ",".join(str(i) for i in idxs)
		parts.append(f"({idx_str}) {label}")
	return escape_html(", ".join(parts))


def _extract_profile_specs(
	finish_name: str, spec: dict, result: dict, snapshot
) -> list[tuple[str, str]]:
	specs: list[tuple[str, str]] = []
	if finish_name:
		specs.append(("Profile Color", escape_html(finish_name)))
	has_mesh = bool(spec.get("mesh") or spec.get("flymesh")) or _node_has_mesh(spec.get("root"))
	specs.append(("Mesh Type", "SS Mesh" if has_mesh else "No"))

	is_sliding = bool(spec.get("isSliding"))
	seen: set[tuple[str, str]] = set()
	for member in result.get("members", []):
		role = member.get("role") or ""
		code = member.get("profile") or ""
		if not code or (role, code) in seen:
			continue
		seen.add((role, code))
		role_label = "Sliding Sash" if role == "sash" and is_sliding else (
			"Casement Sash" if role == "sash" else ROLE_LABELS.get(role, role.replace("_", " ").title())
		)
		prof = snapshot.profiles.get(code)
		prof_label = f"{prof.name} ({code})" if prof and prof.name and prof.name != code else code
		specs.append((escape_html(role_label), escape_html(prof_label)))
	return specs


def _extract_accessory_specs(
	cells, finish_name: str, result: dict
) -> list[tuple[str, str]]:
	specs: list[tuple[str, str]] = []
	locks = [
		val
		for cell in cells
		if (val := cell.node.get("lock")) and str(val).strip().lower() not in ("none", "false", "0", "")
	]
	if locks:
		lock_label = "Multipoint" if any("multi" in str(l).lower() for l in locks) else "Single-point"
		specs.append(("Locking", lock_label))
	has_sash = any(cell.node.get("type") in ("sash", "door", "sliding") for cell in cells)
	if has_sash and finish_name:
		specs.append(("Handle Color", escape_html(finish_name)))

	bom_lines = [
		line for line in result.get("bom", []) if "gasket" not in str(line.get("group") or "").lower()
	]
	grouped: dict[str, dict[str, list[str]]] = {}
	for line in bom_lines:
		name = (line.get("name") or "").strip()
		if not name:
			continue
		upper = name.upper()
		category = next(
			(cat for cat, words in ACCESSORY_KEYWORDS if any(w in upper for w in words)),
			None,
		)
		if not category:
			continue
		by_name = grouped.setdefault(category, {})
		panel = (line.get("panel") or "").strip()
		panels = by_name.setdefault(name, [])
		if panel and panel not in panels:
			panels.append(panel)

	for category, _words in ACCESSORY_KEYWORDS:
		by_name = grouped.get(category)
		if not by_name:
			continue
		formatted = []
		for name, panels in by_name.items():
			if panels:
				short_panels = [p.split("-")[-1] for p in panels]
				formatted.append(f"({', '.join(short_panels)})-{name}")
			else:
				formatted.append(name)
		specs.append((category, escape_html("; ".join(formatted))))
	return specs


def _row(design) -> dict:
	spec = json.loads(design.design_json or "{}")
	result = json.loads(design.result_json or "{}")
	snapshot = get_snapshot(design.series_version)
	glass_codes = dict.fromkeys(pane["glass"] for pane in result.get("glass", []))
	bom_names = [line["name"] for line in result.get("bom", [])]
	sash_codes = dict.fromkeys(m["profile"] for m in result.get("members", []) if m["role"] == "sash")
	frame_codes = dict.fromkeys(m["profile"] for m in result.get("members", []) if m["role"] == "frame")
	finish = frappe.db.get_value("Profile Finish", design.finish, ("finish_name", "color"), as_dict=True)
	finish_name = finish.finish_name if finish else ""
	try:
		cells, _bars = layout(spec) if spec else ([], [])
	except Exception:
		cells, _bars = ([], [])
	if not glass_codes and cells:
		glass_codes = dict.fromkeys(c.node.get("glass") for c in cells if c.node.get("glass"))
	glasses = [escape_html(snapshot.glasses[c].name if c in snapshot.glasses else c) for c in glass_codes]
	return {
		"name_id": design.name,
		"ref": escape_html(design.design_ref or ""),
		"name": escape_html(design.design_name or _typology(cells)),
		"qty": flt(design.qty or 0),
		"width": spec.get("width"),
		"height": spec.get("height"),
		"series": escape_html(_series_title(design.series_version) or ""),
		"finish": escape_html(finish_name),
		"finish_color": _safe_color(finish.color if finish else None),
		"glass": glasses,
		"glass_spec": _format_glass_spec(cells, result.get("glass", []), snapshot) or ", ".join(glasses),
		"floor": escape_html(design.floor or ""),
		"location": escape_html(design.location or ""),
		"location_label": _format_floor_location(design.floor, design.location),
		"area_m2": flt(design.area_m2),
		"area_sqft": flt(design.area_sqft),
		"rate_per_sqft": flt(design.rate_per_sqft),
		"unit_price": flt(design.unit_price),
		"value": flt(design.line_total),
		"weight": flt(design.window_kg),
		"sash_profile": _profile_names(snapshot, sash_codes),
		"frame_profile": _profile_names(snapshot, frame_codes),
		"profile_specs": _extract_profile_specs(finish_name, spec, result, snapshot),
		"accessory_specs": _extract_accessory_specs(cells, finish_name, result),
		"remarks": escape_html((spec.get("note") or "").strip()),
		"handle": _first_matching(bom_names, "HANDLE"),
		"friction_stay": _first_matching(bom_names, "FRICTION"),
		"svg": design.design_svg or "",
		"typology": _typology(cells),
	}


def _series_title(series_version: str) -> str:
	series = frappe.db.get_value("Series Version", series_version, "series")
	return frappe.db.get_value("Profile Series", series, "series_title") or series


def _profile_names(snapshot, codes) -> str:
	return escape_html(", ".join(snapshot.profiles[c].name if c in snapshot.profiles else c for c in codes))


def _first_matching(names: list[str], word: str) -> str:
	return escape_html(next((name for name in dict.fromkeys(names) if word in name.upper()), ""))


def _safe_color(color: str | None) -> str:
	val = (color or "").strip()
	if re.fullmatch(r"#[0-9A-Fa-f]{3,8}|[A-Za-z]{3,20}", val):
		return val
	return ""

import base64
import re
import xml.etree.ElementTree as ET

from onebook_fenestration.fenestration.print_context import (
	assembly_detail,
	assembly_summary,
	company_header,
	design_rows,
	quote_totals,
)
from onebook_fenestration.production.cutting_plan import schedule_context
from onebook_fenestration.production.cutting_sheet import (
	project_cutting_sheet,
	render_cutting_sheet,
	window_cutting_sheet,
)

_SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", _SVG_NS)


def _local_tag(elem: ET.Element) -> str:
	return elem.tag.split("}", 1)[-1]


def _scale_pill_group(
	group: ET.Element, rect: ET.Element, text: ET.Element, scale: float, dy: float = 0.0
) -> None:
	transform = group.attrib.get("transform", "")
	if transform:
		if "scale(" not in transform:
			group.set("transform", f"{transform} scale({scale:g})")
	else:
		x = float(rect.attrib.get("x") or 0)
		y = float(rect.attrib.get("y") or 0)
		w = float(rect.attrib.get("width") or 0)
		h = float(rect.attrib.get("height") or 0)
		cx, cy = x + w / 2.0, y + h / 2.0
		shift = f"translate(0 {dy:g}) " if dy else ""
		group.set(
			"transform",
			f"{shift}translate({cx:g} {cy:g}) scale({scale:g}) translate({-cx:g} {-cy:g})",
		)
	text.set("font-weight", "700")
	text.set("fill", "#111111")


def _shift_line_y(elem: ET.Element, dy: float) -> None:
	for k in ("y1", "y2"):
		if k in elem.attrib:
			elem.set(k, f"{float(elem.attrib[k]) + dy:g}")


def _shift_line_x(elem: ET.Element, dx: float) -> None:
	for k in ("x1", "x2"):
		if k in elem.attrib:
			elem.set(k, f"{float(elem.attrib[k]) + dx:g}")


def _enlarge_print_dimensions(svg: str) -> str:
	"""Enlarge dimension labels in SVGs with clean spacing so numbers never clip or overlap."""
	if 'stroke="#777777"' not in svg and 'stroke="#404040"' not in svg and 'stroke="#DFE4EC"' not in svg:
		return svg
	try:
		root = ET.fromstring(svg)
	except ET.ParseError:
		return svg

	changed = False
	for elem in root.iter():
		if _local_tag(elem) != "g" or elem.attrib.get("stroke", "").upper() not in ("#777777", "#404040"):
			continue
		children = list(elem)
		has_sub_bays = any(
			_local_tag(c) == "g" and not c.attrib.get("transform") and any(_local_tag(k) == "line" for k in c)
			for c in children
		)
		is_pill_svg = any(
			_local_tag(k) == "rect" and k.attrib.get("stroke", "").upper() == "#DFE4EC"
			for c in children
			if _local_tag(c) == "g"
			for k in c
		)

		if is_pill_svg:
			outer_dy = 12.0 if has_sub_bays else 0.0
			for idx, child in enumerate(children):
				if _local_tag(child) != "g":
					continue
				rect = next((c for c in child if _local_tag(c) == "rect"), None)
				text = next((c for c in child if _local_tag(c) == "text"), None)
				if (
					rect is not None
					and text is not None
					and rect.attrib.get("stroke", "").upper() == "#DFE4EC"
				):
					fs = float(text.attrib.get("font-size") or 13.0)
					is_sub = float(rect.attrib.get("height") or 22) <= 20.5 and not child.attrib.get(
						"transform"
					)
					scale = 1.35 if is_sub else (1.45 if fs >= 15.0 else 1.65)
					is_outer_horiz = not is_sub and not child.attrib.get("transform")
					_scale_pill_group(child, rect, text, scale, dy=outer_dy if is_outer_horiz else 0.0)
					if is_outer_horiz and outer_dy and idx > 0 and _local_tag(children[idx - 1]) == "line":
						_shift_line_y(children[idx - 1], outer_dy)
					changed = True
		else:
			# Legacy plain-text dimension groups: pair each outer <text> with its 3 preceding <line>s
			for idx, child in enumerate(children):
				ctag = _local_tag(child)
				if ctag == "g":
					for k in child:
						if _local_tag(k) == "line":
							_shift_line_y(k, 8.0)
						elif _local_tag(k) == "text":
							if "y" in k.attrib:
								k.set("y", f"{float(k.attrib['y']) + 8.0:g}")
							k.set("font-size", "18")
							k.set("font-weight", "700")
							k.set("fill", "#111111")
					changed = True
				elif ctag == "text":
					child.set("font-size", "20")
					child.set("font-weight", "700")
					child.set("fill", "#111111")
					tr = child.attrib.get("transform", "")
					m = re.match(
						r"translate\(\s*(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s*\)\s*rotate\(-90\)", tr
					)
					preceding_lines = [c for c in children[max(0, idx - 3) : idx] if _local_tag(c) == "line"]
					if m:
						tx = float(m.group(1))
						dx = max(0.0, 22.0 - tx)
						if dx:
							child.set("transform", f"translate({tx + dx:g} {m.group(2)}) rotate(-90)")
							for ln in preceding_lines:
								_shift_line_x(ln, dx)
					elif "y" in child.attrib:
						ty = float(child.attrib["y"])
						dy = min(22.0, 728.0 - ty) if has_sub_bays else (-8.0 if ty > 730.0 else 0.0)
						if dy:
							child.set("y", f"{ty + dy:g}")
							for ln in preceding_lines:
								_shift_line_y(ln, dy)
					changed = True

	return ET.tostring(root, encoding="unicode") if changed else svg


def fen_svg_data_uri(svg: str | None) -> str:
	"""A data URI for an SVG string, so print formats embed drawings as images, never inline markup."""
	if not svg or not str(svg).strip():
		return ""
	svg = _enlarge_print_dimensions(svg)
	return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")


def fen_design_rows(doc) -> list[dict]:
	return design_rows(doc)


def fen_quote_totals(doc, rows: list[dict]) -> dict:
	return quote_totals(doc, rows)


def fen_company_header(company: str | None) -> dict:
	return company_header(company)


def fen_cutting_schedule(doc) -> dict:
	return schedule_context(doc)


def fen_assembly_summary(doc) -> list[dict]:
	return assembly_summary(doc)


def fen_assembly_detail(doc) -> list[dict]:
	return assembly_detail(doc)


def fen_window_cutting_sheet(doc) -> dict:
	return window_cutting_sheet(doc)


def fen_project_cutting_sheet(doc) -> dict:
	return project_cutting_sheet(doc)


def fen_cutting_sheet_html(doc, mode: str = "window", no_letterhead: bool = False, footer: str = "") -> str:
	return render_cutting_sheet(doc, mode=mode, no_letterhead=no_letterhead, footer=footer)


def fen_party_name(doc) -> str:
	"""Resolve display party name for a Fenestration Project (Deal name or legacy Customer)."""
	if not doc:
		return ""
	crm_deal = doc.get("crm_deal") if hasattr(doc, "get") else getattr(doc, "crm_deal", None)
	if crm_deal:
		from onebook_fenestration.crm.quotation import get_deal_display_details

		label = get_deal_display_details(crm_deal).get("deal_display_name")
		if label:
			return label
	customer = doc.get("customer") if hasattr(doc, "get") else getattr(doc, "customer", None)
	return (customer or crm_deal or "").strip()

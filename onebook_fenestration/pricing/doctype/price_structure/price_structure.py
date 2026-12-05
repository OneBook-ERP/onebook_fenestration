import keyword

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint

from onebook_fenestration.engine import RuleError
from onebook_fenestration.engine.formula import ALLOWED_FUNCTIONS, evaluate, evaluate_number
from onebook_fenestration.engine.pricing import _RESERVED, CostHead

DISALLOWED_HEAD_KEYS = frozenset(_RESERVED) | frozenset(ALLOWED_FUNCTIONS)


def is_valid_head_key(key: str) -> bool:
	return (
		bool(key)
		and key.isascii()
		and key.isidentifier()
		and not key.startswith("_")
		and not keyword.iskeyword(key)
		and key not in DISALLOWED_HEAD_KEYS
	)


class PriceStructure(Document):
	def validate(self):
		earlier = set()
		for row in self.heads:
			self.validate_head(row, earlier)
			earlier.add(row.key)
		if self.is_default:
			self.clear_other_defaults()

	def on_trash(self):
		settings_default = frappe.db.get_single_value("Fenestration Settings", "default_price_structure")
		if cint(self.is_default) or settings_default == self.name:
			frappe.throw(
				_("Cannot delete the default Price Structure. Set another structure as default first.")
			)

	def validate_head(self, row, earlier: set):
		key = row.key or ""
		if key in earlier or key in DISALLOWED_HEAD_KEYS:
			self.fail(key, _("key must be unique and not a reserved name"))
		if not is_valid_head_key(key):
			self.fail(
				key,
				_("key must be an ASCII identifier, not start with '_', and not be a Python keyword"),
			)
		if row.calc == "Formula" and not row.formula:
			self.fail(key, _("a Formula head needs a formula"))
		if row.calc == "Percentage":
			bases = list(dict.fromkeys(part.strip() for part in (row.base or "").split(",") if part.strip()))
			if not bases or not set(bases) <= earlier:
				self.fail(key, _("base must list earlier heads"))
		affect = row.get("affect_on_total") or "Increase"
		if affect not in ("Increase", "Decrease"):
			self.fail(key, _("Affect On Total Price must be Increase or Decrease"))
		# Use distinct non-zero floats so mock expressions like (area_sqft - 1) don't false-positive ZeroDivisionError
		sample_vars = {
			name: ("Mill" if name == "finish_type" else float(idx + 11.5))
			for idx, name in enumerate(sorted(_RESERVED))
		}
		earlier_vars = {name: float(idx + 101.25) for idx, name in enumerate(sorted(earlier))}
		variables = sample_vars | earlier_vars
		try:
			if row.formula:
				evaluate_number(row.formula, variables, key)
			if row.condition:
				evaluate(row.condition, variables, key)
		except (RuleError, ValueError) as exc:
			self.fail(key, str(exc))

	def fail(self, key: str, reason: str):
		frappe.throw(_("Cost head {0}: {1}").format(key, reason))

	def clear_other_defaults(self):
		frappe.db.set_value("Price Structure", {"is_default": 1, "name": ("!=", self.name)}, "is_default", 0)


def to_cost_heads(name: str) -> tuple[CostHead, ...]:
	doc = frappe.get_cached_doc("Price Structure", name)
	return tuple(
		CostHead(
			key=row.key,
			label=row.label,
			calc=row.calc,
			rate=float(row.rate or 0),
			formula=row.formula or "",
			base=row.base or "",
			condition=row.condition or "",
			include_in_total=bool(
				1 if row.get("include_in_total") is None else cint(row.get("include_in_total"))
			),
			visibility=row.get("visibility") or "Do not show in Quote",
			affect_on_total=row.get("affect_on_total") or "Increase",
			user_rights=row.get("user_rights") or "",
		)
		for row in doc.heads
	)

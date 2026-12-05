import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint

from onebook_fenestration.fenestration.sharing import (
	VALID_PARTNER_TYPES,
	is_hilux_staff,
	is_partner_only,
	resolve_project_partner_type,
)

HILUX_MANAGED_FIELDS = (
	"fen_design_locked",
	"fen_manufacturing_status",
	"fen_shared_with_hilux",
	"fen_is_dealer_private",
	"fen_shared_on",
	"fen_shared_by",
	"quotation",
)


class FenestrationProject(Document):
	def before_insert(self):
		self.company = self.company or default_company()
		self._validate_crm_deal_link()
		self._sync_from_deal()
		self._sync_partner_defaults()
		if not is_hilux_staff() and not self.flags.get("allow_sharing_field_update"):
			self.fen_design_locked = 0
			self.fen_shared_with_hilux = 0
			self.fen_shared_on = None
			self.fen_shared_by = None
			self.quotation = None
			self.fen_manufacturing_status = "Private Draft"
		if is_partner_only() and not self.fen_shared_with_hilux:
			self.fen_is_dealer_private = 1
			self.fen_manufacturing_status = "Private Draft"

	def validate(self):
		self._enforce_protected_fields()
		self._validate_crm_deal_link()
		self._sync_from_deal()
		self._sync_partner_defaults()

	def _validate_crm_deal_link(self):
		if not frappe.db.exists("DocType", "CRM Deal"):
			return
		crm_deal = (self.get("crm_deal") or "").strip()
		enforce_mandatory = self.is_new() or self.has_value_changed("crm_deal")
		if (
			enforce_mandatory
			and not crm_deal
			and not (frappe.flags.in_test or self.flags.get("ignore_mandatory") or self.flags.get("ignore_validate"))
		):
			frappe.throw(
				_("CRM Deal is mandatory when creating a Fenestration Project."),
				frappe.MandatoryError,
			)
		if crm_deal and not frappe.db.exists("CRM Deal", crm_deal):
			frappe.throw(_("CRM Deal {0} not found.").format(crm_deal), frappe.LinkValidationError)

	def _enforce_protected_fields(self):
		if self.is_new() or is_hilux_staff() or self.flags.get("allow_sharing_field_update"):
			return
		for fieldname in HILUX_MANAGED_FIELDS:
			if self.has_value_changed(fieldname):
				frappe.throw(
					_("Only Hilux staff can modify {0}.").format(self.meta.get_label(fieldname) or fieldname),
					frappe.PermissionError,
				)
		if self.has_value_changed("fen_partner_type"):
			frappe.throw(
				_("Only Hilux staff can change Partner Type after project creation."),
				frappe.PermissionError,
			)

	def _sync_from_deal(self):
		crm_deal = (self.get("crm_deal") or "").strip()
		if not crm_deal or not frappe.db.exists("DocType", "CRM Deal") or not frappe.db.exists("CRM Deal", crm_deal):
			return
		from onebook_fenestration.crm.quotation import format_deal_address, resolve_customer_for_deal

		if not self.customer or (not self.is_new() and self.has_value_changed("crm_deal")):
			linked_customer = resolve_customer_for_deal(crm_deal)
			if linked_customer:
				self.customer = linked_customer
			elif not self.is_new() and self.has_value_changed("crm_deal"):
				self.customer = None
		if (
			not (self.site_address or "").strip()
			and not self.flags.get("skip_deal_address_prefill")
			and not cint(self.get("fen_skip_deal_address"))
			and (self.is_new() or self.has_value_changed("crm_deal"))
		):
			deal_addr = format_deal_address(crm_deal)
			if deal_addr:
				self.site_address = deal_addr

	def _sync_partner_defaults(self):
		preserve_existing = self.flags.get("preserve_partner_type") and self.fen_partner_type in VALID_PARTNER_TYPES
		can_mutate_partner = is_hilux_staff() or bool(self.flags.get("allow_sharing_field_update"))
		if not preserve_existing and self.customer and frappe.db.has_column("Customer", "fen_partner_type"):
			cust_type = frappe.db.get_value("Customer", self.customer, "fen_partner_type")
			if cust_type in VALID_PARTNER_TYPES:
				if (self.is_new() and not self.fen_partner_type) or (
					can_mutate_partner and (self.has_value_changed("customer") or not self.fen_partner_type)
				):
					self.fen_partner_type = cust_type
		if (
			not self.fen_partner_type
			and self.get("crm_deal")
			and frappe.db.exists("DocType", "CRM Deal")
			and frappe.db.has_column("CRM Deal", "fen_partner_type")
		):
			deal_type = frappe.db.get_value("CRM Deal", self.get("crm_deal"), "fen_partner_type")
			if deal_type in VALID_PARTNER_TYPES:
				self.fen_partner_type = deal_type
		if not self.fen_partner_type:
			self.fen_partner_type = resolve_project_partner_type(self)
		if not self.fen_manufacturing_status:
			self.fen_manufacturing_status = (
				"Shared with Hilux" if self.fen_shared_with_hilux else "Private Draft"
			)


def default_company() -> str | None:
	return frappe.defaults.get_user_default("Company") or frappe.db.get_single_value(
		"Global Defaults", "default_company"
	)

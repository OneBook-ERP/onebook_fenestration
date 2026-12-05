"""Set Fenestration Quotation as ERPNext Quotation's default print format cleanly."""

from onebook_fenestration.setup.install import _ensure_quotation_default_print_format


def execute():
	_ensure_quotation_default_print_format()


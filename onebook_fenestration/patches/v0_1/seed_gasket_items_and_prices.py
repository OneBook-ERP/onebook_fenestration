"""Ensure legacy/glazing gasket Items (G21-G25) and Item Prices exist and reprice warning designs."""

from onebook_fenestration.setup.procurement import ensure_glass_and_profile_prices


def execute():
	ensure_glass_and_profile_prices()


app_name = "onebook_fenestration"
app_title = "Onebook Fenestration"
app_publisher = "Onebook"
app_description = "Enterprise-grade fenestration engineering, estimation, and manufacturing vertical for system houses and fabricator networks."
app_email = "shurya@onebook.app"
app_license = "mit"

# Apps
# ------------------

required_apps = ["erpnext"]

# Each item in the list will be shown as an app in the apps page
add_to_apps_screen = [
	{
		"name": "onebook_fenestration",
		"logo": "/assets/onebook_fenestration/images/logo.svg",
		"title": "Fenestration",
		"route": "/fenestration",
	}
]

# The dock, the rail down the left of the desk, is a document rather than a hook. Author it in
# Manage Dock on a developer-mode site and press Export to App, and it is written to
# `onebook_fenestration/dock/onebook_fenestration/onebook_fenestration.json` for git to carry. An app that ships none has no
# rail: its sidebar gets a switcher in the header instead.
#
# A companion app, one that extends a host app rather than standing on its own, says so with
# `mount_on` on that same record, and its entries are appended to the host's rail. Mounting keeps
# the companion off the apps screen, so it takes precedence over any add_to_apps_screen above.

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/onebook_fenestration/css/onebook_fenestration.css"
# app_include_js = "/assets/onebook_fenestration/js/onebook_fenestration.js"

# include js, css files in header of web template
# web_include_css = "/assets/onebook_fenestration/css/onebook_fenestration.css"
# web_include_js = "/assets/onebook_fenestration/js/onebook_fenestration.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "onebook_fenestration/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
doctype_js = {
	"Quotation": "public/js/quotation.js",
}
doctype_list_js = {
	"Customer": "public/js/partner_type_list_filter.js",
	"Quotation": "public/js/partner_type_list_filter.js",
	"Sales Order": "public/js/partner_type_list_filter.js",
}
# doctype_kanban_js = {"doctype" : "public/js/doctype_kanban.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "onebook_fenestration/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# automatically load and sync documents of this doctype from downstream apps
# importable_doctypes = [doctype_1]

# Jinja
# ----------

# add methods and filters to jinja environment
jinja = {
	"methods": [
		"onebook_fenestration.utils.jinja.fen_svg_data_uri",
		"onebook_fenestration.utils.jinja.fen_design_rows",
		"onebook_fenestration.utils.jinja.fen_quote_totals",
		"onebook_fenestration.utils.jinja.fen_company_header",
		"onebook_fenestration.utils.jinja.fen_cutting_schedule",
		"onebook_fenestration.utils.jinja.fen_assembly_summary",
		"onebook_fenestration.utils.jinja.fen_assembly_detail",
		"onebook_fenestration.utils.jinja.fen_window_cutting_sheet",
		"onebook_fenestration.utils.jinja.fen_project_cutting_sheet",
		"onebook_fenestration.utils.jinja.fen_cutting_sheet_html",
		"onebook_fenestration.utils.jinja.fen_party_name",
	]
}

# Installation
# ------------

# before_install = "onebook_fenestration.install.before_install"
after_install = "onebook_fenestration.setup.install.after_install"
after_migrate = "onebook_fenestration.setup.install.after_migrate"

# Uninstallation
# ------------

before_uninstall = "onebook_fenestration.setup.install.before_uninstall"
# after_uninstall = "onebook_fenestration.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "onebook_fenestration.utils.before_app_install"
# after_app_install = "onebook_fenestration.utils.after_app_install"
after_app_install = "onebook_fenestration.setup.install.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "onebook_fenestration.utils.before_app_uninstall"
# after_app_uninstall = "onebook_fenestration.utils.after_app_uninstall"

# Build
# ------------------
# To hook into the build process

# after_build = "onebook_fenestration.build.after_build"

# To hook into the build process of other apps
# The list of apps being built is passed as an argument

# after_app_build = "onebook_fenestration.build.after_app_build"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "onebook_fenestration.notifications.get_notification_config"

# Awesome Bar
# -----------
# Extra search results: list of dicts with label, description, route, index.
# route: ["List", "ToDo"], "/desk/docs/some/page", or "https://example.com"
# awesomebar_search = ["onebook_fenestration.search.awesomebar_results"]

# Permissions
# -----------
# Permissions evaluated in scripted ways

permission_query_conditions = {
	"Fenestration Project": "onebook_fenestration.fenestration.sharing.project_permission_query",
	"Window Design": "onebook_fenestration.fenestration.sharing.design_permission_query",
}

has_permission = {
	"Fenestration Project": "onebook_fenestration.fenestration.sharing.project_has_permission",
	"Window Design": "onebook_fenestration.fenestration.sharing.design_has_permission",
}

# Document Events
# ---------------
# Hook on document methods and events

doc_events = {
	"Sales Order": {"before_submit": "onebook_fenestration.production.bom.set_order_boms"},
	"BOM": {
		event: "onebook_fenestration.production.bom.keep_design_boms_off_default"
		for event in ("on_submit", "on_cancel", "on_update_after_submit")
	},
	"CRM Lead": {
		"validate": "onebook_fenestration.crm.lead.validate_lead_priority",
	},
	"CRM Deal": {
		"validate": "onebook_fenestration.crm.lead.validate_deal_priority",
		"on_update": "onebook_fenestration.crm.quotation.sync_projects_on_deal_won",
	},
	"CRM Task": {
		"validate": "onebook_fenestration.crm.lead.sync_task_priority_rank",
	},
	"Customer": {
		"validate": "onebook_fenestration.crm.quotation.sync_customer_partner_group",
		"after_insert": "onebook_fenestration.crm.quotation.sync_customer_partner_type_on_insert",
		"on_update": "onebook_fenestration.crm.quotation.sync_projects_on_customer_link",
	},
	"Quotation": {
		"validate": "onebook_fenestration.crm.quotation.ensure_crm_deal_quotation_customer_name",
		"before_save": "onebook_fenestration.crm.quotation.ensure_crm_deal_quotation_customer_name",
		"before_submit": "onebook_fenestration.crm.quotation.ensure_crm_deal_quotation_customer_name",
	},
	"ERPNext CRM Settings": {
		"on_update": "onebook_fenestration.crm.quotation.sync_erpnext_crm_settings",
	},
}
# doc_events = {
# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
# 	}
# }

# Scheduled Tasks
# ---------------

# scheduler_events = {
# 	"all": [
# 		"onebook_fenestration.tasks.all"
# 	],
# 	"daily": [
# 		"onebook_fenestration.tasks.daily"
# 	],
# 	"hourly": [
# 		"onebook_fenestration.tasks.hourly"
# 	],
# 	"weekly": [
# 		"onebook_fenestration.tasks.weekly"
# 	],
# 	"monthly": [
# 		"onebook_fenestration.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "onebook_fenestration.install.before_tests"

# Extend DocType Class
# ------------------------------
#
# Specify custom mixins to extend the standard doctype controller.
extend_doctype_class = {
	"CRM Lead": ["onebook_fenestration.crm.lead.CRMLeadMixin"],
	"CRM Deal": ["onebook_fenestration.crm.lead.CRMDealMixin"],
}

# Overriding Methods
# ------------------------------
#
override_whitelisted_methods = {
	"erpnext.selling.doctype.sales_order.sales_order.get_work_order_items": (
		"onebook_fenestration.production.work_order.get_work_order_items"
	),
	"crm.api.doc.get_data": "onebook_fenestration.crm.doc_api.get_data",
	"crm.fcrm.doctype.erpnext_crm_settings.erpnext_crm_settings.get_deal_quotations": (
		"onebook_fenestration.crm.quotation.get_deal_quotations"
	),
}
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "onebook_fenestration.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["onebook_fenestration.utils.before_request"]
# after_request = ["onebook_fenestration.utils.after_request"]

# Job Events
# ----------
# before_job = ["onebook_fenestration.utils.before_job"]
# after_job = ["onebook_fenestration.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"onebook_fenestration.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []


# SPA
# ---
website_route_rules = [
	{"from_route": "/fenestration/<path:app_path>", "to_route": "fenestration"},
]

after_request = ["onebook_fenestration.crm.theme.inject_crm_sidebar_theme"]

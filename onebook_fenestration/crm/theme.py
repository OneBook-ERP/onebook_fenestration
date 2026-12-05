"""Frappe CRM sidebar theme override owned by onebook_fenestration."""

CRM_SIDEBAR_STYLE_ID = "fen-crm-sidebar-theme"

# Plum CRM sidebar theme tokens for both Light (#5a3a50) and Dark (#221620) modes.
# Both modes are dark-plum surfaces, so nested sidebar cards/banners/buttons also
# use dark-plum surface and light-ink token ramps inside nav[data-slot='sidebar'].
CRM_SIDEBAR_CSS = """
:root {
	--fen-crm-sidebar-bg: #5a3a50;
}
:root[data-theme='dark'] {
	--fen-crm-sidebar-bg: #221620;
}

div:has(> nav[data-slot='sidebar']) {
	background-color: var(--fen-crm-sidebar-bg) !important;
}

:root nav[data-slot='sidebar'] {
	--surface-sidebar: #5a3a50;
	--surface-base: #66435b;
	--surface-elevation-1: #66435b;
	--surface-elevation-2: #704b65;
	--surface-elevation-3: #7a5270;
	--surface-gray-1: #5a3a50;
	--surface-gray-2: #6c4862;
	--surface-gray-3: #7e5573;
	--surface-gray-4: #8e6282;
	--surface-gray-9: #ffffff;
	--surface-blue-2: rgba(96, 165, 250, 0.22);
	--surface-blue-3: rgba(96, 165, 250, 0.30);
	--surface-blue-4: rgba(96, 165, 250, 0.38);
	--surface-blue-6: #3b82f6;
	--surface-green-2: rgba(74, 222, 128, 0.18);
	--surface-green-3: rgba(74, 222, 128, 0.26);
	--surface-green-4: rgba(74, 222, 128, 0.34);
	--surface-amber-2: rgba(251, 191, 36, 0.20);
	--surface-amber-3: rgba(251, 191, 36, 0.28);
	--surface-amber-4: rgba(251, 191, 36, 0.36);
	--surface-red-2: rgba(248, 113, 113, 0.20);
	--surface-red-3: rgba(248, 113, 113, 0.28);
	--surface-red-4: rgba(248, 113, 113, 0.38);
	--ink-gray-9: #ffffff;
	--ink-gray-8: #ffffff;
	--ink-gray-7: #eddde7;
	--ink-gray-6: #e2cbd9;
	--ink-gray-5: #dec6d5;
	--ink-gray-4: #caaabf;
	--ink-gray-3: rgba(226, 203, 217, 0.24);
	--ink-blue-5: #bfdbfe;
	--ink-blue-7: #dbeafe;
	--ink-green-5: #bbf7d0;
	--ink-green-7: #dcfce7;
	--ink-green-8: #ecfdf5;
	--ink-amber-5: #fde68a;
	--ink-amber-7: #fef3c7;
	--ink-red-5: #fecaca;
	--ink-red-7: #fee2e2;
	--outline-gray-1: #5a3a50;
	--outline-gray-2: rgba(226, 203, 217, 0.24);
	--outline-gray-3: rgba(226, 203, 217, 0.40);
	--outline-alpha-gray-1: rgba(255, 255, 255, 0.14);
	--outline-alpha-gray-2: rgba(255, 255, 255, 0.22);
	--focus-outline-default: 2px solid rgba(226, 203, 217, 0.78);
	background-color: #5a3a50 !important;
	border-right-color: #5a3a50 !important;
	color: var(--ink-gray-6);
}

:root nav[data-slot='sidebar'] [data-slot='sidebar-label'] hr {
	border-top-color: var(--ink-gray-3) !important;
}

:root nav[data-slot='sidebar'] [data-slot='sidebar-item'][data-state='active'] {
	--ink-gray-7: #ffffff;
	box-shadow: 0 1px 2px rgba(0, 0, 0, 0.14) !important;
}

:root[data-theme='dark'] nav[data-slot='sidebar'] {
	--surface-sidebar: #221620;
	--surface-base: #2f1e2b;
	--surface-elevation-1: #2f1e2b;
	--surface-elevation-2: #3b2637;
	--surface-elevation-3: #4b2f45;
	--surface-gray-1: #221620;
	--surface-gray-2: #382334;
	--surface-gray-3: #492f44;
	--surface-gray-4: #5a3a54;
	--surface-gray-9: #ffffff;
	--surface-blue-2: rgba(96, 165, 250, 0.20);
	--surface-blue-3: rgba(96, 165, 250, 0.28);
	--surface-blue-4: rgba(96, 165, 250, 0.36);
	--surface-blue-6: #3b82f6;
	--surface-green-2: rgba(74, 222, 128, 0.16);
	--surface-green-3: rgba(74, 222, 128, 0.24);
	--surface-green-4: rgba(74, 222, 128, 0.32);
	--surface-amber-2: rgba(251, 191, 36, 0.18);
	--surface-amber-3: rgba(251, 191, 36, 0.26);
	--surface-amber-4: rgba(251, 191, 36, 0.34);
	--surface-red-2: rgba(248, 113, 113, 0.18);
	--surface-red-3: rgba(248, 113, 113, 0.26);
	--surface-red-4: rgba(248, 113, 113, 0.36);
	--ink-gray-9: #f8edf4;
	--ink-gray-8: #ffffff;
	--ink-gray-7: #dfcbd8;
	--ink-gray-6: #d0b6c8;
	--ink-gray-5: #c1a4b8;
	--ink-gray-4: #ad8da3;
	--ink-gray-3: rgba(208, 182, 200, 0.22);
	--ink-blue-5: #bfdbfe;
	--ink-blue-7: #dbeafe;
	--ink-green-5: #bbf7d0;
	--ink-green-7: #dcfce7;
	--ink-green-8: #ecfdf5;
	--ink-amber-5: #fde68a;
	--ink-amber-7: #fef3c7;
	--ink-red-5: #fecaca;
	--ink-red-7: #fee2e2;
	--outline-gray-1: #3a2536;
	--outline-gray-2: rgba(208, 182, 200, 0.24);
	--outline-gray-3: rgba(208, 182, 200, 0.38);
	--outline-alpha-gray-1: rgba(255, 255, 255, 0.12);
	--outline-alpha-gray-2: rgba(255, 255, 255, 0.20);
	--focus-outline-default: 2px solid rgba(208, 182, 200, 0.78);
	background-color: #221620 !important;
	border-right-color: #3a2536 !important;
	color: var(--ink-gray-6);
}

:root[data-theme='dark'] nav[data-slot='sidebar'] [data-slot='sidebar-item'][data-state='active'] {
	--ink-gray-7: #ffffff;
	box-shadow: 0 1px 2px rgba(0, 0, 0, 0.24) !important;
}
""".strip()


def inject_crm_sidebar_theme(response=None, request=None) -> None:
	"""Inject the CRM sidebar theme CSS into Frappe CRM HTML responses before </head>."""
	if not response or not request:
		return
	path = getattr(request, "path", "") or ""
	if path != "/crm" and not path.startswith("/crm/"):
		return
	if (
		getattr(response, "status_code", None) != 200
		or getattr(response, "direct_passthrough", False)
		or getattr(response, "is_streamed", False)
	):
		return
	content_type = getattr(response, "content_type", "") or ""
	if "text/html" not in content_type.lower():
		return
	try:
		body = response.get_data(as_text=True)
	except Exception:
		return
	if not body or CRM_SIDEBAR_STYLE_ID in body or "</head>" not in body:
		return
	style_tag = f'<style id="{CRM_SIDEBAR_STYLE_ID}">\n{CRM_SIDEBAR_CSS}\n</style>\n'
	response.set_data(body.replace("</head>", f"{style_tag}</head>", 1))

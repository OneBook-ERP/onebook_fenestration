export function printPdfUrl(
	doctype: string,
	name: string,
	format: string,
	extraParams?: Record<string, string>,
): string {
	const q = new URLSearchParams({ doctype, name, format, no_letterhead: '0', ...extraParams })
	return `/api/method/frappe.utils.print_format.download_pdf?${q}`
}

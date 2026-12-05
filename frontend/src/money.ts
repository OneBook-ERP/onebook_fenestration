const formatters = new Map<string, Intl.NumberFormat>();

export function formatMoney(
	amount: number | null | undefined,
	currency = "INR"
): string {
	const code = (currency || "INR").trim() || "INR";
	let fmt = formatters.get(code);
	if (!fmt) {
		try {
			fmt = new Intl.NumberFormat(code === "INR" ? "en-IN" : "en-US", {
				style: "currency",
				currency: code,
			});
		} catch {
			fmt = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" });
		}
		formatters.set(code, fmt);
	}
	return fmt.format(amount ?? 0);
}

import { flushPromises, mount } from '@vue/test-utils'
import { Combobox, toast } from 'frappe-ui'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { getDealProjectPrefill, getQuotationDetails, makeQuotation, quoteStatus, repriceProject, setProjectField } from '@/api'
import QuotePanel from './QuotePanel.vue'

vi.mock('frappe-ui', async (orig) => ({
	...(await orig<object>()),
	toast: { success: vi.fn(), error: vi.fn() },
}))
vi.mock('@/api', async (orig) => ({
	...(await orig<object>()),
	getDealProjectPrefill: vi.fn(),
	getQuotationDetails: vi.fn(),
	makeQuotation: vi.fn(),
	quoteStatus: vi.fn(),
	repriceProject: vi.fn(),
	setProjectField: vi.fn(),
}))

const base = { name: 'FP-1', crm_deal: 'CRM-DEAL-1', customer: 'CUST-1', transport_charges: 0, quotation: null as string | null }

async function setup(info = base) {
	const w = mount(QuotePanel, { props: { project: 'FP-1', info } })
	await flushPromises()
	return w
}
const btn = (w: ReturnType<typeof mount>, label: string) => w.findAll('button, a').find((b) => b.text() === label)!

beforeEach(() => {
	vi.clearAllMocks()
	vi.mocked(getDealProjectPrefill).mockResolvedValue({
		crm_deal: 'CRM-DEAL-1',
		deal_label: 'Horizon Estates LLP',
		project_title: 'Horizon Estates LLP',
		organization: 'Horizon Estates LLP',
		lead_name: 'Rohan',
		status: 'Won',
		site_address: '',
		fen_partner_type: 'Dealer',
		customer: 'CUST-1',
	})
	vi.mocked(getQuotationDetails).mockResolvedValue(null)
	vi.mocked(quoteStatus).mockResolvedValue({ quotation: null })
	vi.mocked(setProjectField).mockResolvedValue({})
})

describe('QuotePanel', () => {
	it('removes Customer selection and displays a non-editable Deal field with organization then lead_name fallback', async () => {
		const w = await setup()
		// No Customer dropdown/Combobox remains in Commercial Settings
		expect(w.findAllComponents(Combobox)).toHaveLength(0)
		const dealEl = w.get('[data-testid="commercial-settings-deal"]')
		expect(dealEl.attributes('aria-readonly')).toBe('true')
		expect(dealEl.text()).toBe('Horizon Estates LLP')

		// When Deal has no organization, falls back to lead_name
		vi.mocked(getDealProjectPrefill).mockResolvedValueOnce({
			crm_deal: 'CRM-DEAL-2',
			deal_label: 'Miss Meera',
			project_title: 'Miss Meera',
			organization: '',
			lead_name: 'Miss Meera',
			status: 'Qualification',
			site_address: '',
			fen_partner_type: 'Own Client',
			customer: '',
		})
		await w.setProps({ info: { ...base, crm_deal: 'CRM-DEAL-2', customer: null } })
		await flushPromises()
		expect(w.get('[data-testid="commercial-settings-deal"]').text()).toBe('Miss Meera')

		// Legacy project with no crm_deal falls back cleanly
		await w.setProps({ info: { ...base, crm_deal: null, customer: 'Legacy Buyer' } })
		await flushPromises()
		expect(w.get('[data-testid="commercial-settings-deal"]').text()).toBe('Legacy Buyer')
		await w.setProps({ info: { ...base, crm_deal: null, customer: null } })
		await flushPromises()
		expect(w.get('[data-testid="commercial-settings-deal"]').text()).toBe('No deal linked')
	})

	it('saves transport charges on blur', async () => {
		vi.useFakeTimers()
		const w = await setup()
		const input = w.get('input[type="number"]')
		await input.setValue('1500')
		await input.trigger('blur')
		await vi.advanceTimersByTimeAsync(500)
		vi.useRealTimers()
		expect(setProjectField).toHaveBeenCalledWith('FP-1', 'transport_charges', 1500)
	})

	it('Create quotation calls make_quotation and shows status with grand total', async () => {
		vi.mocked(makeQuotation).mockResolvedValue({ ok: true, quotation: 'QTN-1' })
		const w = await setup()
		vi.mocked(quoteStatus).mockResolvedValue({ quotation: 'QTN-1', docstatus: 0, grand_total: 118000 })
		await btn(w, 'Create quotation').trigger('click')
		await flushPromises()
		expect(makeQuotation).toHaveBeenCalledWith('FP-1')
		expect(toast.success).toHaveBeenCalledWith('Quotation QTN-1 created')
		expect(w.text()).toContain('Draft')
		expect(w.text()).toContain('₹1,18,000.00')
		expect(btn(w, 'Update quotation')).toBeTruthy()
		expect(w.emitted('changed')).toBeTruthy()
	})

	it('shows the gate message when make_quotation refuses', async () => {
		vi.mocked(makeQuotation).mockResolvedValue({ ok: false, message: 'W01 has errors' })
		const w = await setup()
		await btn(w, 'Create quotation').trigger('click')
		await flushPromises()
		expect(toast.error).toHaveBeenCalledWith('W01 has errors')
		expect(w.get('[data-testid="quote-error"]').text()).toContain('W01 has errors')
		expect(toast.success).not.toHaveBeenCalled()
	})

	it('labels Update and announces updated when a draft exists', async () => {
		vi.mocked(quoteStatus).mockResolvedValue({ quotation: 'QTN-1', docstatus: 0, grand_total: 100 })
		vi.mocked(makeQuotation).mockResolvedValue({ ok: true, quotation: 'QTN-1' })
		const w = await setup({ ...base, quotation: 'QTN-1' })
		await btn(w, 'Update quotation').trigger('click')
		await flushPromises()
		expect(toast.success).toHaveBeenCalledWith('Quotation QTN-1 updated')
	})

	it('links the three PDFs; disabled without a quotation', async () => {
		vi.mocked(quoteStatus).mockResolvedValue({ quotation: 'QTN-1', docstatus: 1, grand_total: 100 })
		const w = await setup({ ...base, quotation: 'QTN-1' })
		expect(w.text()).toContain('Submitted')
		const q = 'no_letterhead=0'
		expect(btn(w, 'Quotation').attributes('href')).toBe(
			`/api/method/frappe.utils.print_format.download_pdf?doctype=Quotation&name=QTN-1&format=Fenestration+Quotation&${q}`,
		)
		expect(btn(w, 'Elevation Report').attributes('href')).toContain('doctype=Fenestration+Project&name=FP-1&format=Fenestration+Elevation')
		expect(btn(w, 'Estimate Confirmation').attributes('href')).toContain('format=Fenestration+Estimate+Confirmation')
		expect(btn(w, 'Assembly Summary').attributes('href')).toContain(
			'download_pdf?doctype=Fenestration+Project&name=FP-1&format=Fenestration+Assembly+Summary',
		)
		expect(btn(w, 'Assembly Detail').attributes('href')).toContain(
			'doctype=Fenestration+Project&name=FP-1&format=Fenestration+Assembly+Detail',
		)
		vi.mocked(quoteStatus).mockResolvedValue({ quotation: null })
		const none = await setup()
		expect(btn(none, 'Quotation').attributes('href')).toBeUndefined()
		expect(btn(none, 'Quotation').attributes('disabled')).toBeDefined()
		expect(btn(none, 'Elevation Report').attributes('href')).toBeTruthy()
	})

	it('Reprice calls the API, toasts and emits repriced', async () => {
		vi.mocked(repriceProject).mockResolvedValue({ repriced: 3, failed: [{ design: 'WD-9', message: 'x' }] })
		const w = await setup()
		await btn(w, 'Reprice').trigger('click')
		await flushPromises()
		expect(repriceProject).toHaveBeenCalledWith('FP-1')
		expect(toast.success).toHaveBeenCalledWith('Repriced 3 designs, 1 failed')
		expect(w.emitted('repriced')).toBeTruthy()
	})

	it('retries the transport save after a failed one', async () => {
		vi.useFakeTimers()
		vi.mocked(setProjectField).mockRejectedValueOnce(new Error('denied'))
		const w = await setup()
		const input = w.get('input[type="number"]')
		await input.setValue('900')
		await input.trigger('blur')
		await vi.advanceTimersByTimeAsync(500)
		expect(toast.error).toHaveBeenCalledWith('denied')
		await input.trigger('blur')
		await vi.advanceTimersByTimeAsync(500)
		vi.useRealTimers()
		expect(setProjectField).toHaveBeenCalledTimes(2)
	})

	it('toasts a status refresh failure without unhandled rejection', async () => {
		vi.mocked(quoteStatus).mockRejectedValue(new Error('status down'))
		const w = await setup({ ...base, quotation: 'QTN-1' })
		expect(toast.error).toHaveBeenCalledWith('status down')
		expect(w.exists()).toBe(true)
	})

	it('reports make_quotation success even when the status refresh fails', async () => {
		vi.mocked(makeQuotation).mockResolvedValue({ ok: true, quotation: 'QTN-1' })
		const w = await setup()
		vi.mocked(quoteStatus).mockRejectedValue(new Error('status down'))
		await btn(w, 'Create quotation').trigger('click')
		await flushPromises()
		expect(toast.success).toHaveBeenCalledWith('Quotation QTN-1 created')
		expect(toast.error).toHaveBeenCalledWith('status down')
		expect(toast.error).not.toHaveBeenCalledWith('Quotation failed')
	})

	it('refreshes status once after make_quotation', async () => {
		vi.mocked(makeQuotation).mockResolvedValue({ ok: true, quotation: 'QTN-1' })
		const w = await setup()
		vi.mocked(quoteStatus).mockClear()
		vi.mocked(quoteStatus).mockResolvedValue({ quotation: 'QTN-1', docstatus: 0, grand_total: 1 })
		await btn(w, 'Create quotation').trigger('click')
		await flushPromises()
		await w.setProps({ info: { ...base, quotation: 'QTN-1' } })
		await flushPromises()
		expect(quoteStatus).toHaveBeenCalledTimes(1)
	})

	it('ignores stale in-flight deal lookup responses and prefers quoteStatus deal_display_name', async () => {
		let resolveSlow!: (v: Awaited<ReturnType<typeof getDealProjectPrefill>>) => void
		vi.mocked(getDealProjectPrefill).mockImplementationOnce(
			() => new Promise((r) => { resolveSlow = r })
		)
		const w = await setup()
		vi.mocked(getDealProjectPrefill).mockResolvedValueOnce({
			crm_deal: 'CRM-DEAL-NEW',
			deal_label: 'Lead Only Name',
			project_title: 'Lead Only Name',
			organization: '',
			lead_name: 'Lead Only Name',
			status: 'Qualification',
			site_address: '',
			fen_partner_type: 'Own Client',
			customer: '',
		})
		await w.setProps({ info: { ...base, crm_deal: 'CRM-DEAL-NEW', customer: null } })
		await flushPromises()
		expect(w.get('[data-testid="commercial-settings-deal"]').text()).toBe('Lead Only Name')
		// Old request finishes late -> must not clobber the newer deal
		resolveSlow({
			crm_deal: 'CRM-DEAL-1',
			deal_label: 'Stale Org',
			project_title: 'Stale Org',
			organization: 'Stale Org',
			lead_name: 'Stale Lead',
			status: 'Won',
			site_address: '',
			fen_partner_type: 'Dealer',
			customer: 'CUST-1',
		})
		await flushPromises()
		expect(w.get('[data-testid="commercial-settings-deal"]').text()).toBe('Lead Only Name')
	})

	it('prefers quoteStatus deal_organization, then deal_lead_name, then deal_display_name over prefill', async () => {
		vi.mocked(quoteStatus).mockResolvedValue({
			quotation: null,
			crm_deal: 'CRM-DEAL-1',
			deal_organization: 'Status Org Name',
			deal_lead_name: 'Status Lead Name',
			deal_display_name: 'Status Display Name',
		})
		const w = await setup()
		expect(w.get('[data-testid="commercial-settings-deal"]').text()).toBe('Status Org Name')

		vi.mocked(quoteStatus).mockResolvedValue({
			quotation: 'QTN-1',
			docstatus: 0,
			grand_total: 100,
			crm_deal: 'CRM-DEAL-1',
			deal_organization: '',
			deal_lead_name: 'Status Lead Name',
			deal_display_name: 'Status Display Name',
		})
		await w.setProps({ info: { ...base, quotation: 'QTN-1' } })
		await flushPromises()
		expect(w.get('[data-testid="commercial-settings-deal"]').text()).toBe('Status Lead Name')

		vi.mocked(quoteStatus).mockResolvedValue({
			quotation: 'QTN-2',
			docstatus: 0,
			grand_total: 200,
			crm_deal: 'CRM-DEAL-1',
			deal_organization: '',
			deal_lead_name: '',
			deal_display_name: 'Fallback Deal Label',
		})
		await w.setProps({ info: { ...base, quotation: 'QTN-2' } })
		await flushPromises()
		expect(w.get('[data-testid="commercial-settings-deal"]').text()).toBe('Fallback Deal Label')
	})

	it('resets detailsLoading when a newer refreshStatus has no quotation', async () => {
		let resolveDetails!: (v: Awaited<ReturnType<typeof getQuotationDetails>>) => void
		vi.mocked(quoteStatus)
			.mockResolvedValueOnce({ quotation: 'QTN-1', docstatus: 0, grand_total: 100 })
			.mockResolvedValueOnce({ quotation: null })
		vi.mocked(getQuotationDetails).mockImplementationOnce(
			() => new Promise((r) => { resolveDetails = r })
		)
		const w = await setup({ ...base, quotation: 'QTN-1' })
		// Trigger newer refresh with quotation: null while slow details fetch is still pending
		await w.setProps({ info: { ...base, quotation: null } })
		await flushPromises()
		expect(w.text()).not.toContain('Loading quotation details')
		resolveDetails({
			name: 'QTN-1',
			fen_project: 'PROJ-1',
			quotation_to: 'CRM Deal',
			party_name: 'CRM-DEAL-1',
			customer_name: 'Stale',
			address_display: '',
			contact_display: '',
			contact_mobile: '',
			contact_email: '',
			transaction_date: '2026-12-04',
			valid_till: '2026-12-14',
			docstatus: 0,
			status: 'Draft',
			currency: 'INR',
			net_total: 100,
			total_taxes_and_charges: 0,
			grand_total: 100,
			rounding_adjustment: 0,
			rounded_total: 100,
			in_words: '',
			tc_name: '',
			terms: '',
			items: [],
		})
		await flushPromises()
		expect(w.text()).not.toContain('Loading quotation details')
	})

	it('shows the rounded total when present, else the grand total', async () => {
		vi.mocked(quoteStatus).mockResolvedValue({ quotation: 'QTN-1', docstatus: 0, grand_total: 1000.4, rounded_total: 1000 })
		const w = await setup({ ...base, quotation: 'QTN-1' })
		expect(w.get('[data-testid="quote-status"]').text()).toContain('₹1,000.00')
		expect(w.get('[data-testid="quote-status"]').text()).not.toContain('1,000.40')
	})

	it('warns which designs changed since the quotation', async () => {
		vi.mocked(quoteStatus).mockResolvedValue({
			quotation: 'QTN-1',
			docstatus: 0,
			grand_total: 100,
			is_stale: true,
			stale: { changed: ['W01'], added: ['W09'], removed: ['W02 — 2 sash'], transport_changed: true },
		})
		const w = await setup({ ...base, quotation: 'QTN-1' })
		const alert = w.get('[data-testid="quote-stale"]')
		expect(alert.text()).toContain('Designs changed since quotation')
		for (const text of ['W01', 'W09', 'W02 — 2 sash', 'Transport']) expect(alert.text()).toContain(text)
		expect(btn(w, 'Update quotation')).toBeTruthy()
	})

	it('hides the stale warning for a fresh quotation', async () => {
		vi.mocked(quoteStatus).mockResolvedValue({
			quotation: 'QTN-1',
			docstatus: 0,
			grand_total: 100,
			is_stale: false,
			stale: { changed: [], added: [], removed: [], transport_changed: false },
		})
		const w = await setup({ ...base, quotation: 'QTN-1' })
		expect(w.find('[data-testid="quote-stale"]').exists()).toBe(false)
	})

	it('prompts for a new quotation revision when a submitted quotation is stale', async () => {
		vi.mocked(quoteStatus).mockResolvedValue({
			quotation: 'QTN-1',
			docstatus: 1,
			grand_total: 100,
			is_stale: true,
			stale: { changed: ['W02'], added: [], removed: [], transport_changed: false },
		})
		const w = await setup({ ...base, quotation: 'QTN-1' })
		const alert = w.get('[data-testid="quote-stale"]')
		expect(alert.text()).toContain('Submitted')
		expect(alert.text()).toContain('New quotation revision')
		expect(btn(w, 'New quotation revision')).toBeTruthy()
	})

	it('renders read-only quotation details and an Edit in ERPNext link when details load', async () => {
		vi.mocked(quoteStatus).mockResolvedValue({
			quotation: 'QTN-1',
			docstatus: 0,
			grand_total: 15985,
			is_stale: false,
			stale: { changed: [], added: [], removed: [], transport_changed: false },
		})
		vi.mocked(getQuotationDetails).mockResolvedValue({
			name: 'QTN-1',
			fen_project: 'FP-2026-00001',
			status: 'Draft',
			docstatus: 0,
			customer_name: 'Go builder',
			transaction_date: '2026-11-18',
			valid_till: '2026-12-18',
			currency: 'INR',
			net_total: 15485.38,
			total_taxes_and_charges: 499.62,
			grand_total: 15985.26,
			rounding_adjustment: -0.26,
			rounded_total: 15985,
			in_words: 'Fifteen Thousand Nine Hundred Eighty Five',
			tc_name: 'Standard',
			address_display: 'Salem, TN',
			contact_display: 'Ravi',
			contact_mobile: '9999999999',
			contact_email: 'ravi@example.com',
			terms: '50% advance with PO<br>Balance on delivery &amp; check',
			items: [
				{
					idx: 4,
					item_code: 'W01',
					item_name: 'Fixed 1200x1200',
					description: 'CS400-v1 &amp; Mill Finish<br>6mm Glass',
					fen_window_design: 'WD-1',
					qty: 1,
					uom: 'Nos',
					rate: 7230.11,
					amount: 7230.11,
				},
			],
			taxes: [
				{
					idx: 1,
					charge_type: 'On Net Total',
					account_head: 'IGST',
					description: 'IGST @ 18%',
					rate: 18,
					tax_amount: 499.62,
					total: 15985,
				},
				{
					idx: 2,
					charge_type: 'On Net Total',
					account_head: 'SGST',
					description: 'Output Tax SGST @ 9.0',
					rate: 9,
					tax_amount: 250,
					total: 16235,
				},
				{
					idx: 3,
					charge_type: 'On Item Quantity',
					account_head: 'Cess',
					description: 'Fixed Fee',
					rate: 10,
					tax_amount: 20,
					total: 16255,
				},
			],
		})
		const w = await setup({ ...base, quotation: 'QTN-1' })
		const card = w.get('[data-testid="quotation-details-card"]')
		expect(card.text()).toContain('Go builder')
		expect(card.text()).toContain('Fixed 1200x1200')
		expect(card.text()).toContain('Grand Total')
		expect(card.text()).toContain('Rounding Adjustment')
		expect(card.text()).toContain('Rounded Total')
		// Sequential numbering starts at 1 regardless of sparse Frappe idx
		expect(card.find('tbody tr td').text()).toBe('1')
		expect(card.text()).toContain('CS400-v1 & Mill Finish')
		expect(card.text()).toContain('Balance on delivery & check')
		// No duplicated percentage for %, @ 9.0, or On Item Quantity rows
		expect(card.text()).not.toContain('(18%)')
		expect(card.text()).not.toContain('(9%)')
		expect(card.text()).not.toContain('(10%)')
		const editLink = card.find('a[href="/app/quotation/QTN-1"]')
		expect(editLink.exists()).toBe(true)
		expect(editLink.text()).toContain('Edit in ERPNext')
	})

	it('renders empty items state, respects non-INR currency, and shows design order changed alert', async () => {
		vi.mocked(quoteStatus).mockResolvedValue({
			quotation: 'QTN-USD',
			docstatus: 0,
			grand_total: 500,
			is_stale: true,
			stale: { changed: [], added: [], removed: [], transport_changed: false, order_changed: true },
		})
		vi.mocked(getQuotationDetails).mockResolvedValue({
			name: 'QTN-USD',
			fen_project: 'FP-2026-00001',
			quotation_to: 'CRM Deal',
			status: 'Draft',
			docstatus: 0,
			customer_name: 'Export Client',
			address_display: '',
			contact_display: '',
			contact_mobile: '',
			contact_email: '',
			transaction_date: '2026-11-18',
			valid_till: '2026-12-18',
			currency: 'USD',
			net_total: 500,
			total_taxes_and_charges: 0,
			grand_total: 500,
			rounding_adjustment: 0,
			rounded_total: 500,
			in_words: '',
			tc_name: '',
			terms: '',
			items: [],
			taxes: [],
		})
		const w = await setup({ ...base, quotation: 'QTN-USD' })
		expect(w.get('[data-testid="quote-stale"]').text()).toContain('Design order changed')
		const card = w.get('[data-testid="quotation-details-card"]')
		expect(card.text()).toContain('Deal & Billing')
		expect(card.text()).toContain('No items on this quotation.')
		expect(card.text()).toContain('$500.00')
		expect(card.text()).not.toContain('Rounding Adjustment')
	})
})

import { flushPromises, mount } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'
import { reactive } from 'vue'
import { createMemoryHistory, createRouter } from 'vue-router'
import { routes } from '@/router'
import ProjectWorkspace from './ProjectWorkspace.vue'

vi.mock('@/api', async (orig) => ({
	...(await orig<object>()),
	quoteStatus: vi.fn().mockResolvedValue({ quotation: null }),
}))
const designReload = vi.fn()
const mockLists: Record<string, any> = {
	'Fenestration Project': reactive({
		data: [{ name: 'FP-1', project_title: 'Pending', default_series_version: 'CS400-V01' }],
		reload: () => {},
		list: { loading: false },
	}),
	'Window Design': reactive({
		data: null,
		reload: designReload,
		list: { loading: true, error: null },
	}),
}

vi.mock('frappe-ui', async (orig) => ({
	...(await orig<object>()),
	toast: { success: vi.fn(), error: vi.fn() },
	useList: (options: { doctype: string }) =>
		mockLists[options.doctype] ??
		reactive({
			data: [],
			reload: () => {},
			list: { loading: false },
		}),
}))

describe('ProjectWorkspace first load', () => {
	it('shows a loading state and dashes instead of empty copy and zero KPIs', async () => {
		mockLists['Window Design'].data = null
		mockLists['Window Design'].list.loading = true
		mockLists['Window Design'].list.error = null
		const router = createRouter({ history: createMemoryHistory('/fenestration'), routes })
		router.push('/projects/FP-1')
		await router.isReady()
		const w = mount(ProjectWorkspace, { props: { project: 'FP-1' }, global: { plugins: [router] } })
		await flushPromises()
		expect(w.text()).toContain('Loading designs…')
		expect(w.text()).not.toContain('No designs yet.')
		for (const id of ['windows', 'area', 'weight', 'value']) {
			expect(w.get(`[data-testid="kpi-${id}"] dd`).text()).toBe('—')
		}
	})

	it('shows an error state with retry instead of staying stuck loading when designList fails', async () => {
		designReload.mockReset()
		mockLists['Window Design'].data = null
		mockLists['Window Design'].list.loading = false
		mockLists['Window Design'].list.error = new Error('Network timeout')
		const router = createRouter({ history: createMemoryHistory('/fenestration'), routes })
		router.push('/projects/FP-1')
		await router.isReady()
		const w = mount(ProjectWorkspace, { props: { project: 'FP-1' }, global: { plugins: [router] } })
		await flushPromises()
		expect(w.text()).not.toContain('Loading designs…')
		const errBox = w.get('[data-testid="designs-error-state"]')
		expect(errBox.text()).toContain('Could not load designs.')
		await errBox.get('button').trigger('click')
		expect(designReload).toHaveBeenCalledTimes(1)
	})

	it('does not flash Dealer or Not quoted badges while project and quote metadata are still loading', async () => {
		mockLists['Fenestration Project'].data = null
		mockLists['Window Design'].data = null
		mockLists['Window Design'].list.loading = true
		mockLists['Window Design'].list.error = null
		const { quoteStatus } = await import('@/api')
		let resolveQuote!: (val: { quotation: null }) => void
		vi.mocked(quoteStatus).mockImplementationOnce(
			() =>
				new Promise((resolve) => {
					resolveQuote = resolve
				})
		)
		const router = createRouter({ history: createMemoryHistory('/fenestration'), routes })
		router.push('/projects/FP-1')
		await router.isReady()
		const w = mount(ProjectWorkspace, { props: { project: 'FP-1' }, global: { plugins: [router] } })
		await flushPromises()

		expect(w.find('[data-testid="project-title-skeleton"]').exists()).toBe(true)
		expect(w.find('[data-testid="quote-badge-skeleton"]').exists()).toBe(true)
		expect(w.find('[data-testid="partner-badge-skeleton"]').exists()).toBe(true)
		expect(w.find('[data-testid="share-with-hilux-btn"]').exists()).toBe(false)
		expect(w.find('[data-testid="quote-badge"]').exists()).toBe(false)
		expect(w.text()).not.toContain('Dealer · Turnkey Manufacturing')
		expect(w.text()).not.toContain('Not quoted')

		mockLists['Fenestration Project'].data = [
			{
				name: 'FP-1',
				project_title: 'Horizon Estates LLP',
				default_series_version: 'CS400-V01',
				fen_partner_type: 'Own Client',
			},
		]
		resolveQuote({ quotation: null })
		await flushPromises()

		expect(w.find('[data-testid="project-title-skeleton"]').exists()).toBe(false)
		expect(w.get('[data-testid="partner-type-badge"]').text()).toContain('Own Client')
		expect(w.find('[data-testid="share-with-hilux-btn"]').exists()).toBe(false)
		expect(w.get('[data-testid="quote-badge"]').text()).toBe('Not quoted')
	})
})

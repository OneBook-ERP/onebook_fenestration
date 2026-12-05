"""CRM Form & List Script payloads owned by onebook_fenestration.

Uses Frappe CRM's native `actions`, `tabs`, and Frappe UI semantic CSS tokens
so Dark Mode and Light Mode stay 100% native without modifying apps/crm.
"""

ENHANCER_BOOTSTRAP_JS = r"""
		const ensureFenUiEnhancer = () => {
			const STYLE_ID = 'fen-crm-ui-style'
			const VERSION = 8
			const css = `
[data-fen-priority] {
	display: inline-flex !important;
	align-items: center;
	gap: 6px;
	padding: 2px 8px 2px 7px;
	border-radius: 9999px;
	font-size: 12px !important;
	line-height: 16px !important;
	font-weight: 500 !important;
	width: fit-content;
	max-width: 100%;
	white-space: nowrap;
	vertical-align: middle;
}
[data-fen-priority]::before {
	content: '';
	width: 6px;
	height: 6px;
	border-radius: 9999px;
	flex-shrink: 0;
}
[data-fen-priority='High'] {
	background: var(--surface-red-2, rgba(239, 68, 68, 0.16)) !important;
	color: var(--ink-red-7, #f87171) !important;
}
[data-fen-priority='High']::before {
	background: var(--surface-red-7, #ef4444);
}
[data-fen-priority='Medium'] {
	background: var(--surface-amber-2, rgba(245, 158, 11, 0.16)) !important;
	color: var(--ink-amber-7, #fbbf24) !important;
}
[data-fen-priority='Medium']::before {
	background: var(--surface-amber-7, #f59e0b);
}
[data-fen-priority='Low'] {
	background: var(--surface-green-2, rgba(16, 185, 129, 0.16)) !important;
	color: var(--ink-green-7, #34d399) !important;
}
[data-fen-priority='Low']::before {
	background: var(--surface-green-7, #10b981);
}
button[data-fen-cta='create-project'] {
	background: var(--surface-gray-10, var(--surface-gray-7, #171717)) !important;
	color: var(--ink-base, var(--ink-white, #ffffff)) !important;
	border: none !important;
	font-weight: 500 !important;
	transition: opacity 140ms ease;
}
button[data-fen-cta='create-project']:hover {
	opacity: 0.9;
}
button[data-fen-cta='create-project'] svg {
	color: currentColor !important;
}
.fen-deal-projects-bar {
	margin-bottom: 14px;
	border: 1px solid var(--outline-gray-1, #ededed);
	border-radius: 8px;
	background: var(--surface-base, var(--surface-white, #ffffff));
	overflow: hidden;
}
.fen-deal-projects-header {
	display: flex;
	align-items: center;
	justify-content: space-between;
	padding: 6px 12px;
	background: var(--surface-gray-1, #f8f8f8);
	border-bottom: 1px solid var(--outline-gray-1, #ededed);
	font-size: 11px;
	font-weight: 600;
	text-transform: uppercase;
	letter-spacing: 0.04em;
	color: var(--ink-gray-5, #7c7c7c);
}
.fen-project-row {
	display: flex;
	align-items: center;
	justify-content: space-between;
	gap: 12px;
	padding: 9px 12px;
	text-decoration: none;
	color: inherit;
	transition: background-color 140ms ease;
}
.fen-project-row + .fen-project-row {
	border-top: 1px solid var(--outline-gray-1, #ededed);
}
.fen-project-row:hover {
	background: var(--surface-gray-1, #f8f8f8);
}
.fen-project-main {
	display: flex;
	align-items: center;
	gap: 8px;
	min-width: 0;
	flex: 1;
}
.fen-project-title {
	font-size: 13px;
	font-weight: 500;
	color: var(--ink-gray-9, #171717);
	overflow: hidden;
	text-overflow: ellipsis;
	white-space: nowrap;
}
.fen-project-code {
	font-size: 12px;
	color: var(--ink-gray-5, #7c7c7c);
	white-space: nowrap;
	flex-shrink: 0;
}
.fen-project-meta {
	display: flex;
	align-items: center;
	gap: 8px;
	flex-shrink: 0;
}
.fen-project-pill {
	display: inline-flex;
	align-items: center;
	padding: 2px 8px;
	border-radius: 9999px;
	font-size: 12px;
	font-weight: 500;
	line-height: 16px;
	white-space: nowrap;
}
.fen-project-arrow {
	display: inline-flex;
	align-items: center;
	justify-content: center;
	width: 26px;
	height: 26px;
	border-radius: 6px;
	background: var(--surface-gray-2, #f3f3f3);
	color: var(--ink-gray-7, #383838);
	flex-shrink: 0;
	transition: background-color 140ms ease, color 140ms ease;
}
.fen-project-row:hover .fen-project-arrow {
	background: var(--surface-gray-3, #e8e8e8);
	color: var(--ink-gray-9, #171717);
}
.fen-view-btn {
	height: 28px;
	padding: 0 10px;
	border-radius: 6px;
	border: none;
	background: var(--surface-gray-2, #f3f3f3);
	color: var(--ink-gray-8, #383838);
	font-size: 13px;
	font-weight: 500;
	text-decoration: none;
	display: inline-flex;
	align-items: center;
	gap: 5px;
	flex-shrink: 0;
	transition: background-color 140ms ease;
}
.fen-view-btn:hover {
	background: var(--surface-gray-3, #e8e8e8);
}
.fen-quote-card {
	display: flex;
	align-items: center;
	justify-content: space-between;
	gap: 14px;
	padding: 12px 14px;
	border-radius: 8px;
	text-decoration: none;
	color: inherit;
	transition: background-color 140ms ease;
}
.fen-quote-card:hover {
	background: var(--surface-gray-1, #f8f8f8);
}
`
			let styleEl = document.getElementById(STYLE_ID)
			if (!styleEl) {
				styleEl = document.createElement('style')
				styleEl.id = STYLE_ID
				document.head.appendChild(styleEl)
			}
			if (window.__fenCrmEnhancerVersion !== VERSION || styleEl.textContent !== css) {
				styleEl.textContent = css
			}

			if (window.__fenCrmEnhancerVersion === VERSION && window.__fenCrmEnhancerScan) {
				window.__fenCrmEnhancerScan()
				return
			}
			window.__fenCrmEnhancerVersion = VERSION

			const PRIORITIES = new Set(['High', 'Medium', 'Low'])

			const setPriorityAttr = (el, val) => {
				if (!el) return
				if (PRIORITIES.has(val)) {
					if (el.dataset.fenPriority !== val) el.dataset.fenPriority = val
				} else if (el.dataset.fenPriority) {
					delete el.dataset.fenPriority
				}
			}

			const scan = () => {
				// 1. Style Priority column cells across ListView & GroupBy tables
				const headers = document.querySelectorAll('div.grid.bg-surface-gray-2')
				headers.forEach((header) => {
					const headerChildren = Array.from(header.children)
					let priorityIdx = -1
					for (let i = 0; i < headerChildren.length; i++) {
						const txt = (headerChildren[i].textContent || '').trim().toLowerCase()
						if (txt === 'priority') {
							priorityIdx = i
							break
						}
					}
					if (priorityIdx < 0) return
					const container = header.parentElement
					if (!container) return
					const rows = container.querySelectorAll('div.grid[style*="grid-template-columns"]')
					rows.forEach((row) => {
						if (row === header) return
						const cell = row.children[priorityIdx]
						if (!cell) return
						const target = cell.querySelector('.truncate') || cell
						const val = (target.textContent || '').trim()
						setPriorityAttr(target, val)
					})
				})

				// 2. Style Priority badges inside Kanban cards
				const kanbanFields = document.querySelectorAll('[data-column] [data-name] .truncate')
				kanbanFields.forEach((el) => {
					if (el.children.length > 0) return
					const val = (el.textContent || '').trim()
					if (PRIORITIES.has(val)) setPriorityAttr(el, val)
					else if (el.dataset.fenPriority) delete el.dataset.fenPriority
				})

				// 3. Tag "Create New Project" CTA button and suppress any legacy "Create Quotation" button (desktop + mobile)
				document.querySelectorAll('header button, .sm\\:hidden button').forEach((btn) => {
					const txt = (btn.textContent || '').trim()
					if (txt === 'Create New Project' || txt === __('Create New Project')) {
						if (btn.dataset.fenCta !== 'create-project') {
							btn.dataset.fenCta = 'create-project'
						}
					} else if (btn.dataset.fenCta === 'create-project') {
						delete btn.dataset.fenCta
					}
					if (txt === 'Create Quotation' || txt === __('Create Quotation')) {
						btn.style.display = 'none'
					}
				})

				// 4. Mount or refresh the linked Fenestration Projects mini bar inside Deal Data tab
				const pathname = window.location.pathname || ''
				if (!pathname.includes('/deals/')) {
					document.querySelectorAll('[data-fen-deal-projects]').forEach((el) => el.remove())
				} else if (window.__fenRenderDealProjectsBar) {
					window.__fenRenderDealProjectsBar()
				}
			}

			window.__fenCrmEnhancerScan = scan

			if (!window.__fenCrmEnhancerObserver) {
				let rafId = 0
				const schedule = () => {
					if (rafId) return
					rafId = window.requestAnimationFrame(() => {
						rafId = 0
						if (window.__fenCrmEnhancerScan) window.__fenCrmEnhancerScan()
					})
				}
				const obs = new MutationObserver(schedule)
				obs.observe(document.body, {
					childList: true,
					subtree: true,
					characterData: true,
				})
				window.__fenCrmEnhancerObserver = obs
			}
			scan()
		}
"""

DEAL_QUOTATION_SCRIPT_NAME = "OneBook Fenestration Deal Quotation"
LEAD_LIST_UI_SCRIPT_NAME = "OneBook Fenestration Lead List UI"
DEAL_LIST_UI_SCRIPT_NAME = "OneBook Fenestration Deal List UI"
TASK_LIST_UI_SCRIPT_NAME = "OneBook Fenestration Task List UI"
LEAD_FORM_UI_SCRIPT_NAME = "OneBook Fenestration Lead Form UI"

DEAL_QUOTATION_FORM_SCRIPT = (
	r"""class CRMDeal {
	onLoad() {
"""
	+ ENHANCER_BOOTSTRAP_JS
	+ r"""
		ensureFenUiEnhancer()
		if (this.doc.__newDocument) return

		const dealId = this.doc.name
		const self = this
		window.__fenCurrentDealId = dealId
		window.__fenDealProjectsCache = window.__fenDealProjectsCache || {}

		const formatMoney = (amount, currency) => {
			const num = Number(amount) || 0
			try {
				return new Intl.NumberFormat(undefined, {
					style: 'currency',
					currency: currency || 'INR',
					maximumFractionDigits: 2,
				}).format(num)
			} catch {
				return (currency || 'INR') + ' ' + num.toFixed(2)
			}
		}

		const STATUS_BADGE = {
			Draft: { bg: 'var(--surface-gray-2)', fg: 'var(--ink-gray-7)' },
			Open: { bg: 'var(--surface-blue-2)', fg: 'var(--ink-blue-7)' },
			Replied: { bg: 'var(--surface-blue-2)', fg: 'var(--ink-blue-7)' },
			Ordered: { bg: 'var(--surface-green-2)', fg: 'var(--ink-green-7)' },
			'Partially Ordered': { bg: 'var(--surface-amber-2)', fg: 'var(--ink-amber-7)' },
			Lost: { bg: 'var(--surface-red-2)', fg: 'var(--ink-red-7)' },
			Cancelled: { bg: 'var(--surface-red-2)', fg: 'var(--ink-red-7)' },
			Expired: { bg: 'var(--surface-amber-2)', fg: 'var(--ink-amber-7)' },
		}

		const PROJECT_STAGE_BADGE = {
			Draft: { bg: 'var(--surface-gray-2)', fg: 'var(--ink-gray-7)' },
			Designing: { bg: 'var(--surface-blue-2)', fg: 'var(--ink-blue-7)' },
			Quotation: { bg: 'var(--surface-amber-2)', fg: 'var(--ink-amber-7)' },
			Order: { bg: 'var(--surface-violet-2)', fg: 'var(--ink-violet-7)' },
			Production: { bg: 'var(--surface-green-2)', fg: 'var(--ink-green-7)' },
		}

		const PARTNER_BADGE = {
			Dealer: { bg: 'var(--surface-green-2)', fg: 'var(--ink-green-7)' },
			'Fabrication Partner': { bg: 'var(--surface-blue-2)', fg: 'var(--ink-blue-7)' },
			'Own Client': { bg: 'var(--surface-violet-2)', fg: 'var(--ink-violet-7)' },
		}

		const makeSvgIcon = (paths, size = 14) => {
			const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg')
			svg.setAttribute('width', String(size))
			svg.setAttribute('height', String(size))
			svg.setAttribute('viewBox', '0 0 24 24')
			svg.setAttribute('fill', 'none')
			svg.setAttribute('stroke', 'currentColor')
			svg.setAttribute('stroke-width', '1.8')
			svg.setAttribute('stroke-linecap', 'round')
			svg.setAttribute('stroke-linejoin', 'round')
			svg.style.flexShrink = '0'
			paths.forEach((d) => {
				const p = document.createElementNS('http://www.w3.org/2000/svg', 'path')
				p.setAttribute('d', d)
				svg.appendChild(p)
			})
			return svg
		}

		const makeArrowVNode = (size = 13) =>
			h(
				'svg',
				{
					width: size,
					height: size,
					viewBox: '0 0 24 24',
					fill: 'none',
					stroke: 'currentColor',
					'stroke-width': '1.8',
					'stroke-linecap': 'round',
					'stroke-linejoin': 'round',
					style: 'flex-shrink:0;',
					'aria-hidden': 'true',
				},
				[h('path', { d: 'M5 12h14' }), h('path', { d: 'm12 5 7 7-7 7' })],
			)

		const buildProjectsBarEl = (projects, renderKey) => {
			const wrap = document.createElement('div')
			wrap.className = 'fen-deal-projects-bar'
			wrap.dataset.fenDealProjects = dealId
			wrap.dataset.fenRenderKey = renderKey

			const hdr = document.createElement('div')
			hdr.className = 'fen-deal-projects-header'
			const hdrLeft = document.createElement('span')
			hdrLeft.textContent = projects.length === 1
				? __('Linked Fenestration Project')
				: __('Linked Fenestration Projects ({0})', [projects.length])
			hdr.appendChild(hdrLeft)
			wrap.appendChild(hdr)

			projects.forEach((proj) => {
				const link = document.createElement('a')
				link.className = 'fen-project-row'
				link.href = proj.url || ('/fenestration/projects/' + encodeURIComponent(proj.name))

				const main = document.createElement('div')
				main.className = 'fen-project-main'
				const folderIcon = makeSvgIcon(['M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z'], 15)
				folderIcon.style.color = 'var(--ink-gray-5, #7c7c7c)'
				main.appendChild(folderIcon)

				const titleEl = document.createElement('span')
				titleEl.className = 'fen-project-title'
				titleEl.textContent = proj.project_title || proj.name
				main.appendChild(titleEl)

				if (proj.project_title && proj.project_title !== proj.name) {
					const codeEl = document.createElement('span')
					codeEl.className = 'fen-project-code'
					codeEl.textContent = proj.name
					main.appendChild(codeEl)
				}
				link.appendChild(main)

				const meta = document.createElement('div')
				meta.className = 'fen-project-meta'

				const count = Number(proj.design_count) || 0
				const designPill = document.createElement('span')
				designPill.className = 'fen-project-pill'
				designPill.style.background = 'var(--surface-gray-2, #f3f3f3)'
				designPill.style.color = 'var(--ink-gray-6, #525252)'
				designPill.textContent = count === 1 ? __('1 design') : __('{0} designs', [count])
				meta.appendChild(designPill)

				const stage = proj.stage || 'Draft'
				const st = PROJECT_STAGE_BADGE[stage] || PROJECT_STAGE_BADGE.Draft
				const stagePill = document.createElement('span')
				stagePill.className = 'fen-project-pill'
				stagePill.style.background = st.bg
				stagePill.style.color = st.fg
				stagePill.textContent = __(stage)
				meta.appendChild(stagePill)

				const arrow = document.createElement('span')
				arrow.className = 'fen-project-arrow'
				arrow.setAttribute('aria-label', __('Open Project'))
				arrow.appendChild(makeSvgIcon(['M5 12h14', 'm12 5 7 7-7 7'], 14))
				meta.appendChild(arrow)

				link.appendChild(meta)
				wrap.appendChild(link)
			})

			return wrap
		}

		const isDataTabHeading = (headingEl) => {
			if (!headingEl) return false
			const dataLabel = __('Data')
			const ownText = Array.from(headingEl.childNodes)
				.filter((n) => n.nodeType === 3)
				.map((n) => n.textContent || '')
				.join('')
				.trim()
			if (ownText === dataLabel) return true
			const firstChildText = (headingEl.firstElementChild?.textContent || '').trim()
			return !ownText && firstChildText === dataLabel
		}

		const renderDealProjectsBar = () => {
			if (window.__fenCurrentDealId !== dealId) return
			const pathname = window.location.pathname || ''
			const segments = pathname.split('/').filter(Boolean)
			const dealIdx = segments.indexOf('deals')
			const urlDeal = dealIdx >= 0 ? segments[dealIdx + 1] : ''
			let decodedDeal = ''
			try {
				decodedDeal = decodeURIComponent(urlDeal || '')
			} catch {
				decodedDeal = urlDeal || ''
			}
			if (dealIdx < 0 || (urlDeal !== dealId && decodedDeal !== dealId)) {
				document.querySelectorAll('[data-fen-deal-projects]').forEach((el) => el.remove())
				return
			}
			const projects = window.__fenDealProjectsCache[dealId]
			// Find active DataFields container outside any modal dialog
			const tabPanels = document.querySelectorAll('[role="tabpanel"]:not([hidden])')
			let targetParent = null
			for (const panel of tabPanels) {
				if (panel.closest('[role="dialog"]')) continue
				const headerTitle = panel.querySelector('.text-2xl-semibold')
				if (!isDataTabHeading(headerTitle)) continue
				const pb = panel.querySelector('.pb-8')
				if (pb) {
					targetParent = pb
					break
				}
			}
			if (!targetParent) return

			const existing = targetParent.querySelector('[data-fen-deal-projects]')
			if (!Array.isArray(projects) || !projects.length) {
				if (existing) existing.remove()
				return
			}

			const renderKey = dealId + ':' + JSON.stringify(projects.map((p) => [p.name, p.project_title, p.design_count, p.stage]))
			if (existing && existing.dataset.fenRenderKey === renderKey) return

			const nextBar = buildProjectsBarEl(projects, renderKey)
			if (existing) {
				existing.replaceWith(nextBar)
			} else {
				targetParent.insertBefore(nextBar, targetParent.firstChild)
			}
		}

		window.__fenRenderDealProjectsBar = renderDealProjectsBar
		this._dealId = dealId
		this._renderDealProjectsBar = renderDealProjectsBar

		let projectsSeq = 0
		const loadDealProjects = async () => {
			const seq = ++projectsSeq
			try {
				const rows = await call('onebook_fenestration.crm.quotation.get_deal_projects', {
					crm_deal: dealId,
				})
				if (seq !== projectsSeq) return
				window.__fenDealProjectsCache[dealId] = Array.isArray(rows) ? rows : []
			} catch {
				if (seq !== projectsSeq) return
				if (!Array.isArray(window.__fenDealProjectsCache[dealId])) {
					window.__fenDealProjectsCache[dealId] = []
				}
			}
			renderDealProjectsBar()
		}

		const syncDealNavbarActions = () => {
			const nextActions = (self.actions || []).filter(
				(a) => a && a.label !== __('Create Quotation') && a.label !== __('Create New Project'),
			)
			nextActions.unshift({
				label: __('Create New Project'),
				icon: 'lucide-folder-plus',
				onClick: () => {
					window.location.href = '/fenestration/projects?new=1&crm_deal=' + encodeURIComponent(dealId)
				},
			})
			self.actions = nextActions
			ensureFenUiEnhancer()
		}

		this._syncDealNavbarActions = syncDealNavbarActions
		this._loadDealProjects = loadDealProjects

		// Replace built-in Quotations tab with quotations from linked Fenestration Projects.
		// Clicking any quotation navigates directly to that project's Designs workspace.
		const QuotationsTab = {
			name: 'FenestrationQuotationsTab',
			props: ['doctype', 'docname', 'doc', 'tab'],
			data() {
				return {
					loading: true,
					error: '',
					rows: [],
				}
			},
			mounted() {
				this.load()
				this._onSocket = (data) => {
					if (!data || data.crm_deal === this.docname) this.load()
				}
				if (socket && socket.on) socket.on('crm_quotation_update', this._onSocket)
			},
			beforeUnmount() {
				if (socket && socket.off) socket.off('crm_quotation_update', this._onSocket)
			},
			methods: {
				async load() {
					this.loading = true
					this.error = ''
					try {
						const rows = await call('onebook_fenestration.crm.quotation.get_deal_quotations', {
							crm_deal: this.docname,
						})
						this.rows = Array.isArray(rows) ? rows : []
					} catch (e) {
						this.error =
							(Array.isArray(e?.messages) && e.messages[0]) ||
							e?.message ||
							__('Could not load quotations.')
					} finally {
						this.loading = false
					}
				},
			},
			render() {
				if (this.loading && !this.rows.length) {
					return h('div', { style: 'padding:48px 24px;text-align:center;color:var(--ink-gray-5);font-size:13px;' }, __('Loading...'))
				}

				if (this.error && !this.rows.length) {
					return h('div', { style: 'padding:48px 24px;text-align:center;color:var(--ink-red-7);font-size:13px;' }, this.error)
				}

				if (!this.rows.length) {
					return h('div', { style: 'display:flex;flex-direction:column;height:100%;' }, [
						h(
							'div',
							{ style: 'padding:64px 24px;text-align:center;color:var(--ink-gray-5);display:flex;flex-direction:column;align-items:center;gap:6px;' },
							[
								h('div', { style: 'font-size:14px;font-weight:500;color:var(--ink-gray-8);' }, __('No quotations yet')),
								h(
									'div',
									{ style: 'font-size:13px;color:var(--ink-gray-5);max-width:380px;' },
									__('Create a Fenestration Project for this deal and generate a quotation from its designs to see it here.'),
								),
							],
						),
					])
				}

				const cards = this.rows.map((q, idx) => {
					const st = STATUS_BADGE[q.status] || STATUS_BADGE.Draft
					const pt = PARTNER_BADGE[q.partner_type] || PARTNER_BADGE.Dealer
					const projLabel =
						q.project_title && q.project_title !== q.fen_project
							? q.project_title + ' (' + q.fen_project + ')'
							: q.fen_project
					const designLabel = q.design_count === 1 ? __('1 design') : __('{0} designs', [q.design_count || 0])
					const dateText = q.valid_till
						? __('Valid till {0}', [q.valid_till])
						: q.transaction_date || ''
					const targetUrl = q.url || ('/fenestration/projects/' + encodeURIComponent(q.fen_project))
					return h('div', { key: q.name }, [
						h(
							'a',
							{
								href: targetUrl,
								class: 'fen-quote-card',
							},
							[
								h('div', { style: 'display:flex;flex-direction:column;gap:5px;flex:1;min-width:0;' }, [
									h('div', { style: 'display:flex;flex-wrap:wrap;align-items:center;gap:8px;' }, [
										h('span', { style: 'font-weight:500;font-size:14px;color:var(--ink-gray-9);' }, q.name),
										h(
											'span',
											{
												style: 'font-size:12px;font-weight:500;padding:2px 8px;border-radius:9999px;background:' + st.bg + ';color:' + st.fg + ';',
											},
											__(q.status || 'Draft'),
										),
										q.partner_type
											? h(
													'span',
													{
														style: 'font-size:12px;font-weight:500;padding:2px 8px;border-radius:9999px;background:' + pt.bg + ';color:' + pt.fg + ';',
													},
													__(q.partner_type),
												)
											: null,
									]),
									h('div', { style: 'display:flex;flex-wrap:wrap;align-items:center;gap:6px;font-size:13px;color:var(--ink-gray-6);' }, [
										projLabel ? h('span', { style: 'font-weight:500;color:var(--ink-gray-8);' }, projLabel) : null,
										designLabel ? h('span', { style: 'color:var(--ink-gray-4);' }, '·') : null,
										designLabel ? h('span', null, designLabel) : null,
									]),
									h('div', { style: 'display:flex;align-items:center;gap:6px;font-size:13px;color:var(--ink-gray-6);' }, [
										h(
											'span',
											{ style: 'font-weight:600;color:var(--ink-gray-9);font-variant-numeric:tabular-nums;' },
											formatMoney(q.rounded_total || q.grand_total, q.currency),
										),
										dateText ? h('span', { style: 'color:var(--ink-gray-4);' }, '·') : null,
										dateText ? h('span', null, dateText) : null,
									]),
								]),
								h('span', { class: 'fen-view-btn' }, [
									h('span', null, __('Open Designs')),
									makeArrowVNode(13),
								]),
							],
						),
						idx < this.rows.length - 1
							? h('div', { style: 'height:1px;background:var(--outline-gray-1);margin:0 14px;' })
							: null,
					])
				})

				return h('div', { style: 'display:flex;flex-direction:column;height:100%;' }, [
					h('div', { style: 'padding:12px 16px 20px 16px;' }, cards),
				])
			},
		}

		this.tabs.push({
			name: 'Quotations',
			component: QuotationsTab,
		})

		syncDealNavbarActions()
		loadDealProjects()

		call('crm.fcrm.doctype.erpnext_crm_settings.erpnext_crm_settings.get_customer_link', {
			crm_deal: dealId,
		})
			.then((customerUrl) => {
				if (!customerUrl) return
				const existing = [...(self.actions || [])]
				if (!existing.some((a) => a && a.label === __('View Customer'))) {
					let safeCustomerUrl = ''
					try {
						const parsed = new URL(customerUrl, window.location.origin)
						if (
							parsed.origin === window.location.origin &&
							(parsed.pathname.startsWith('/desk/') || parsed.pathname.startsWith('/app/'))
						) {
							safeCustomerUrl = parsed.pathname + parsed.search + parsed.hash
						}
					} catch {
						safeCustomerUrl = ''
					}
					if (!safeCustomerUrl) return
					existing.push({
						label: __('View Customer'),
						onClick: () => window.open(safeCustomerUrl, '_blank', 'noopener'),
					})
					self.actions = existing
				}
			})
			.catch(() => {})
	}

	onRender() {
		if (this.doc && this.doc.__newDocument) return
		if (this._dealId) window.__fenCurrentDealId = this._dealId
		if (this._renderDealProjectsBar) window.__fenRenderDealProjectsBar = this._renderDealProjectsBar
		if (this._syncDealNavbarActions) this._syncDealNavbarActions()
		if (this._loadDealProjects) this._loadDealProjects()
	}

	status() {
		if (this._loadDealProjects) {
			setTimeout(() => this._loadDealProjects(), 350)
		}
	}

	onSave() {
		if (this._syncDealNavbarActions) this._syncDealNavbarActions()
		if (this._loadDealProjects) this._loadDealProjects()
	}
}
"""
)

LIST_UI_ENHANCER_SCRIPT = (
	r"""function setupList() {
	window.__fenCurrentDealId = null
	window.__fenRenderDealProjectsBar = null
	document.querySelectorAll('[data-fen-deal-projects]').forEach((el) => el.remove())
"""
	+ ENHANCER_BOOTSTRAP_JS
	+ r"""
	ensureFenUiEnhancer()
	return {}
}
"""
)

LEAD_FORM_UI_SCRIPT = (
	r"""class CRMLead {
	onLoad() {
		window.__fenCurrentDealId = null
		window.__fenRenderDealProjectsBar = null
		document.querySelectorAll('[data-fen-deal-projects]').forEach((el) => el.remove())
"""
	+ ENHANCER_BOOTSTRAP_JS
	+ r"""
		ensureFenUiEnhancer()
	}

	onRender() {
		window.__fenCurrentDealId = null
		window.__fenRenderDealProjectsBar = null
		document.querySelectorAll('[data-fen-deal-projects]').forEach((el) => el.remove())
	}
}
"""
)

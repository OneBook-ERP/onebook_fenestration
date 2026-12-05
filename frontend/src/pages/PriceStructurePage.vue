<template>
	<div class="mx-auto max-w-[1180px] px-6 py-6" data-testid="price-structure-page">
		<!-- Header with Breadcrumb -->
		<header
			class="mb-6 flex flex-wrap items-start justify-between gap-4 border-b border-outline-gray-2 pb-5"
		>
			<div class="min-w-0 flex-1">
				<nav
					aria-label="Breadcrumb"
					class="mb-1.5 flex items-center gap-1.5 text-xs text-ink-gray-5"
				>
					<router-link to="/settings" class="hover:text-ink-gray-9">
						Settings
					</router-link>
					<span aria-hidden="true">/</span>
					<router-link to="/settings" class="hover:text-ink-gray-9">
						Price &amp; calculation
					</router-link>
					<span aria-hidden="true">/</span>
					<span class="font-medium text-ink-gray-8">Price structure</span>
				</nav>
				<h1 class="text-xl font-semibold tracking-tight text-ink-gray-9">
					Price structure
				</h1>
				<p class="mt-1 text-[13px] text-ink-gray-5">
					Create, update the overall costing structure for the entire project.
				</p>
			</div>

			<div class="flex shrink-0 items-center gap-2 pt-1">
				<Button
					variant="outline"
					label="Back to Price & calculation"
					route="/settings"
				/>
			</div>
		</header>

		<!-- Clean Up-To-Price-Structure Entry Workspace -->
		<section
			data-testid="price-structure-workspace"
			class="flex flex-col items-center justify-center rounded-xl border border-outline-gray-2 bg-surface-white px-6 py-16 text-center"
		>
			<div
				class="mb-3 flex size-10 items-center justify-center rounded-full bg-surface-gray-1 text-ink-gray-7"
			>
				<span class="lucide-layers-2 size-5" />
			</div>
			<h2 class="text-[15px] font-semibold text-ink-gray-9">
				Price structure workspace ready
			</h2>
			<p class="mt-1.5 max-w-md text-[13px] leading-relaxed text-ink-gray-5">
				Multiple price structures (e.g. Retail Projects, Commercial Projects, Dealer Price),
				cost heads, and custom calculation formulas will be configured here once finalized.
			</p>
		</section>
	</div>
</template>

<script setup lang="ts">
import { Button } from "frappe-ui";
</script>

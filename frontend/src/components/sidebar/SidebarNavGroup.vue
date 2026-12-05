<template>
	<div data-slot="sidebar-nav-group" class="flex flex-col">
		<button
			v-if="!route"
			type="button"
			:aria-expanded="expanded"
			:aria-controls="groupId"
			class="group flex h-[30px] w-full items-center rounded-[7px] px-2 text-left text-sm leading-tighter text-ink-gray-6 transition-colors duration-150 hover:bg-surface-gray-2 hover:text-ink-gray-8 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
			@click="expanded = !expanded"
		>
			<span
				v-if="icon"
				class="grid size-4 shrink-0 place-items-center text-ink-gray-6 group-hover:text-ink-gray-8"
			>
				<span :class="[icon, 'size-4']" />
			</span>
			<span class="min-w-0 flex-1 truncate" :class="icon ? 'ml-2' : ''">{{ label }}</span>
			<span
				class="lucide-chevron-right ml-1.5 size-3.5 shrink-0 text-ink-gray-4 transition-transform duration-200 ease-out group-hover:text-ink-gray-6"
				:class="{ 'rotate-90 text-ink-gray-6': expanded }"
			/>
		</button>

		<div
			v-else
			class="group flex h-[30px] w-full items-center rounded-[7px] px-2 text-sm leading-tighter transition-colors duration-150"
			:class="
				active
					? 'bg-surface-elevation-3 text-ink-gray-8 shadow-sm'
					: 'text-ink-gray-6 hover:bg-surface-gray-2 hover:text-ink-gray-8'
			"
		>
			<button
				type="button"
				:aria-current="active ? 'page' : undefined"
				class="flex h-full min-w-0 flex-1 items-center rounded-[5px] text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
				@click="onHeaderClick"
			>
				<span
					v-if="icon"
					class="grid size-4 shrink-0 place-items-center"
					:class="active ? 'text-ink-gray-8' : 'text-ink-gray-6 group-hover:text-ink-gray-8'"
				>
					<span :class="[icon, 'size-4']" />
				</span>
				<span class="min-w-0 flex-1 truncate" :class="icon ? 'ml-2' : ''">{{ label }}</span>
			</button>

			<button
				type="button"
				:aria-label="`Toggle ${label}`"
				:aria-expanded="expanded"
				:aria-controls="groupId"
				class="ml-1 flex size-5 shrink-0 items-center justify-center rounded text-ink-gray-4 transition-colors hover:text-ink-gray-7 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
				@click.stop="expanded = !expanded"
			>
				<span
					class="lucide-chevron-right size-3.5 transition-transform duration-200 ease-out"
					:class="{ 'rotate-90 text-ink-gray-6': expanded }"
				/>
			</button>
		</div>

		<div
			class="grid transition-[grid-template-rows,opacity] duration-200 ease-[cubic-bezier(0.4,0,0.2,1)]"
			:class="expanded ? 'visible grid-rows-[1fr] opacity-100' : 'invisible grid-rows-[0fr] opacity-0'"
		>
			<div class="overflow-hidden">
				<div
					:id="groupId"
					role="group"
					:aria-label="label"
					:inert="!expanded || undefined"
					class="ml-3.5 mt-0.5 flex flex-col gap-0.5 border-l border-outline-gray-1 pl-2"
				>
					<slot />
				</div>
			</div>
		</div>
	</div>
</template>

<script setup lang="ts">
import { ref, useId, watch } from "vue";
import { useRouter } from "vue-router";

const props = withDefaults(
	defineProps<{
		label: string;
		icon?: string;
		defaultOpen?: boolean;
		route?: string;
		active?: boolean;
		openWhenActive?: boolean;
	}>(),
	{
		defaultOpen: true,
		active: false,
		openWhenActive: false,
	}
);

const router = useRouter();
const groupId = useId();
const expanded = ref(props.defaultOpen || props.openWhenActive);

watch(
	() => props.openWhenActive,
	(shouldOpen) => {
		if (shouldOpen) expanded.value = true;
	},
	{ immediate: true }
);

function onHeaderClick() {
	if (props.route) {
		expanded.value = true;
		void router.push(props.route);
		return;
	}
	expanded.value = !expanded.value;
}
</script>

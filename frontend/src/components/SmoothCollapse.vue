<template>
	<div
		class="smooth-collapse"
		:class="{ 'is-open': open, 'no-anim': animate === false }"
		:inert="!open ? true : undefined"
	>
		<div class="smooth-collapse-inner">
			<slot />
		</div>
	</div>
</template>

<script setup lang="ts">
withDefaults(
	defineProps<{
		open: boolean;
		animate?: boolean;
	}>(),
	{
		animate: true,
	}
);
</script>

<style scoped>
.smooth-collapse {
	display: grid;
	grid-template-rows: 0fr;
	opacity: 0;
	transition: grid-template-rows 240ms cubic-bezier(0.22, 1, 0.36, 1), opacity 190ms ease;
}

.smooth-collapse.no-anim {
	transition: none !important;
}

.smooth-collapse.is-open {
	grid-template-rows: 1fr;
	opacity: 1;
}

.smooth-collapse-inner {
	min-height: 0;
	overflow: hidden;
}

@media (prefers-reduced-motion: reduce) {
	.smooth-collapse {
		transition: none;
	}
}
</style>

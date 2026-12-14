<script setup>
import { computed } from 'vue'

const props = defineProps({
  values: { type: Array, default: () => [] },
})

const W = 96
const H = 30

const line = computed(() => {
  const v = props.values ?? []
  if (v.length < 2) return ''
  const min = Math.min(...v)
  const span = Math.max(...v) - min
  return v
    .map((y, i) => {
      const px = (i / (v.length - 1)) * (W - 4) + 2
      const py = span ? H - 3 - ((y - min) / span) * (H - 6) : H / 2
      return `${px.toFixed(1)},${py.toFixed(1)}`
    })
    .join(' ')
})

const change = computed(() => {
  const v = props.values ?? []
  return v.length < 2 ? 0 : v[v.length - 1] - v[0]
})

const color = computed(() => (change.value > 0 ? '#f87171' : change.value < 0 ? '#60a5fa' : '#9a9aa3'))
const label = computed(() => (change.value > 0 ? '상승' : change.value < 0 ? '하락' : '보합'))
</script>

<template>
  <svg v-if="line" :width="W" :height="H" :viewBox="`0 0 ${W} ${H}`" role="img" :aria-label="`20거래일 ${label}`">
    <polyline :points="line" fill="none" :stroke="color" stroke-width="1.5" stroke-linejoin="round" />
  </svg>
  <span v-else>—</span>
</template>

<script setup>
import { Chart, registerables } from 'chart.js'
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'

Chart.register(...registerables)

const props = defineProps({
  /** /stock/daily/detail 의 rows (일자 × 투자자) */
  rows: { type: Array, default: () => [] },
  periodOptions: { type: Array, required: true },
  /** 직접설정 중이면 '' */
  activePeriod: { type: String, default: '' },
  customSummary: { type: String, default: '' },
  loading: { type: Boolean, default: false },
})
const emit = defineEmits(['select-period', 'custom'])

const SERIES = [
  { type: '외국인', label: '외국인', color: '#60a5fa' },
  { type: '기관계', label: '기관계', color: '#c084fc' },
  { type: '개인', label: '개인', color: '#34d399' },
  { type: '연기금등', label: '연기금', color: '#fbbf24' },
]
const PRICE_COLOR = '#9a9aa3'

const mode = ref('cumulative')
const visible = ref({ 외국인: true, 기관계: true, 개인: true, 연기금등: false })

/** 일자 오름차순 { date, close, qty: { 투자자: 순매수량 } } */
const days = computed(() => {
  const byDate = new Map()
  for (const r of props.rows) {
    if (!byDate.has(r.tradeDate)) byDate.set(r.tradeDate, { date: r.tradeDate, close: null, qty: {} })
    const day = byDate.get(r.tradeDate)
    day.qty[r.investorType] = Number(r.netBuyQty) || 0
    if (r.closePrice != null) day.close = Number(r.closePrice)
  }
  return Array.from(byDate.values()).sort((a, b) => String(a.date).localeCompare(String(b.date)))
})

/** 기간 순매수 합계 (범례 옆 표시) */
const totals = computed(() =>
  Object.fromEntries(
    SERIES.map((s) => [s.type, days.value.reduce((sum, d) => sum + (d.qty[s.type] || 0), 0)])
  )
)

const signed = (v) => `${v > 0 ? '+' : ''}${Number(v).toLocaleString('ko-KR')}`
const compact = new Intl.NumberFormat('ko-KR', { notation: 'compact', maximumFractionDigits: 1 })

const canvas = ref(null)
let chart = null

const render = () => {
  chart?.destroy()
  chart = null
  if (!canvas.value || !days.value.length) return

  const cumulative = mode.value === 'cumulative'
  const flows = SERIES.filter((s) => visible.value[s.type]).map((s) => {
    let sum = 0
    const data = days.value.map((d) => {
      const q = d.qty[s.type] || 0
      sum += q
      return cumulative ? sum : q
    })
    return {
      type: cumulative ? 'line' : 'bar',
      label: s.label,
      data,
      borderColor: s.color,
      backgroundColor: s.color,
      borderWidth: cumulative ? 2 : 0,
      pointRadius: 0,
      pointHoverRadius: 4,
      yAxisID: 'y',
      order: 2,
    }
  })
  const price = {
    type: 'line',
    label: '주가(종가)',
    data: days.value.map((d) => d.close),
    borderColor: PRICE_COLOR,
    backgroundColor: PRICE_COLOR,
    borderDash: [5, 4],
    borderWidth: 1.5,
    pointRadius: 0,
    pointHoverRadius: 4,
    spanGaps: true,
    yAxisID: 'price',
    order: 1,
  }

  chart = new Chart(canvas.value, {
    data: { labels: days.value.map((d) => d.date), datasets: [...flows, price] },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: 'index', intersect: false },
      plugins: {
        legend: { display: false },
        tooltip: {
          backgroundColor: 'rgba(39, 39, 43, 0.97)',
          titleColor: '#f4f4f5',
          bodyColor: '#c4c4cc',
          borderColor: '#3f3f46',
          borderWidth: 1,
          callbacks: {
            label: (c) =>
              c.dataset.yAxisID === 'price'
                ? `주가: ${Number(c.raw).toLocaleString('ko-KR')}원`
                : `${c.dataset.label}: ${signed(c.raw)}주`,
          },
        },
      },
      scales: {
        x: {
          offset: !cumulative,
          grid: { display: false },
          ticks: { color: '#9a9aa3', maxTicksLimit: 8, maxRotation: 0 },
        },
        y: {
          ticks: { color: '#9a9aa3', callback: (v) => compact.format(v) },
          grid: {
            color: (c) => (c.tick.value === 0 ? 'rgba(255,255,255,0.35)' : 'rgba(255,255,255,0.08)'),
          },
          title: { display: true, text: cumulative ? '누적 순매수(주)' : '일별 순매수(주)', color: '#9a9aa3' },
        },
        price: {
          position: 'right',
          grid: { display: false },
          ticks: { color: '#9a9aa3', callback: (v) => Number(v).toLocaleString('ko-KR') },
          title: { display: true, text: '주가(원)', color: '#9a9aa3' },
        },
      },
    },
  })
}

onMounted(render)
watch([days, mode, visible], render, { deep: true, flush: 'post' })
onBeforeUnmount(() => chart?.destroy())
</script>

<template>
  <div class="flow-card">
    <div class="flow-head">
      <h3 class="flow-title">투자자별 순매수 흐름</h3>
      <div class="flow-controls">
        <div class="seg" role="group" aria-label="조회 기간">
          <button
            v-for="p in periodOptions"
            :key="p.key"
            type="button"
            class="seg-btn"
            :class="{ 'seg-btn--on': activePeriod === p.key }"
            :aria-pressed="activePeriod === p.key"
            @click="emit('select-period', p.key)"
          >
            {{ p.label }}
          </button>
          <button
            type="button"
            class="seg-btn"
            :class="{ 'seg-btn--on': customSummary }"
            @click="emit('custom')"
          >
            {{ customSummary || '직접설정' }}
          </button>
        </div>
        <div class="seg" role="group" aria-label="보기 방식">
          <button
            type="button"
            class="seg-btn"
            :class="{ 'seg-btn--on': mode === 'cumulative' }"
            :aria-pressed="mode === 'cumulative'"
            @click="mode = 'cumulative'"
          >
            누적
          </button>
          <button
            type="button"
            class="seg-btn"
            :class="{ 'seg-btn--on': mode === 'daily' }"
            :aria-pressed="mode === 'daily'"
            @click="mode = 'daily'"
          >
            일별
          </button>
        </div>
      </div>
    </div>

    <div class="flow-legend">
      <label v-for="s in SERIES" :key="s.type" class="flow-legend__item">
        <input v-model="visible[s.type]" type="checkbox" :style="{ accentColor: s.color }" />
        <span>{{ s.label }}</span>
        <span v-if="days.length" :class="totals[s.type] < 0 ? 'qty-down' : 'qty-up'">
          {{ signed(totals[s.type]) }}
        </span>
      </label>
      <span class="flow-legend__price">┄ 주가(종가)</span>
    </div>

    <p v-if="!days.length" class="flow-empty">
      {{ loading ? '데이터를 불러오는 중입니다.' : '선택한 기간에 데이터가 없습니다.' }}
    </p>
    <div v-show="days.length" class="flow-canvas" :class="{ 'flow-canvas--loading': loading }">
      <canvas ref="canvas" />
    </div>
  </div>
</template>

<style scoped>
.flow-card {
  margin-bottom: 1.25rem;
  padding: 1.25rem;
  background: #1b1b1f;
  border: 1px solid #2e2e34;
  border-radius: 12px;
}

.flow-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
}

.flow-title {
  margin: 0;
  font-size: 0.9375rem;
  font-weight: 700;
}

.flow-controls {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
}

.seg {
  display: flex;
  flex-wrap: wrap;
  gap: 2px;
  padding: 2px;
  background: #2a2a30;
  border-radius: 8px;
}

.seg-btn {
  padding: 0.35rem 0.75rem;
  border: 0;
  border-radius: 6px;
  background: transparent;
  font-size: 0.75rem;
  font-weight: 600;
  color: #9a9aa3;
}

.seg-btn--on {
  background: #2563eb;
  color: #fff;
}

.flow-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 1.25rem;
  margin: 0.9rem 0;
  font-size: 0.8125rem;
  color: #d4d4d8;
}

.flow-legend__item {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  cursor: pointer;
  font-variant-numeric: tabular-nums;
}

.flow-legend__price {
  color: #9a9aa3;
}

.qty-up {
  color: #f87171;
}

.qty-down {
  color: #60a5fa;
}

.flow-canvas {
  position: relative;
  height: 320px;
}

.flow-canvas--loading {
  opacity: 0.5;
}

.flow-empty {
  margin: 0;
  padding: 3rem 0;
  text-align: center;
  font-size: 0.8125rem;
  color: #7c7c86;
}
</style>

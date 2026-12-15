<script setup>
import { formatEok } from './formatEok.js'
import { Chart, registerables } from 'chart.js'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'

Chart.register(...registerables)

/**
 * @typedef {{ label: string, revenue: number|null, operatingIncome: number|null, netIncome: number|null, roe: number|null, pbr: number|null }} ChartPoint
 */

const props = defineProps({
  /** 연도 오름차순(또는 분기 시간순) */
  series: {
    type: Array,
    default: () => [],
  },
  viewMode: {
    type: String,
    default: 'annual',
  },
})

const revEl = ref(null)
const opEl = ref(null)
const niEl = ref(null)
const roeEl = ref(null)
const pbrEl = ref(null)

/** @type {Chart|null} */
let chartRev = null
/** @type {Chart|null} */
let chartOp = null
/** @type {Chart|null} */
let chartNi = null
/** @type {Chart|null} */
let chartRoe = null
/** @type {Chart|null} */
let chartPbr = null

const hasEnough = computed(() => props.series.length >= 2)

const destroyCharts = () => {
  chartRev?.destroy()
  chartRev = null
  chartOp?.destroy()
  chartOp = null
  chartNi?.destroy()
  chartNi = null
  chartRoe?.destroy()
  chartRoe = null
  chartPbr?.destroy()
  chartPbr = null
}

const commonOptions = (xRotation = 0) => ({
  responsive: true,
  maintainAspectRatio: false,
  interaction: { mode: 'index', intersect: false },
  plugins: {
    legend: {
      labels: { color: '#9a9aa3', boxWidth: 10, font: { size: 11 } },
    },
    tooltip: {
      backgroundColor: 'rgba(39, 39, 43, 0.97)',
      titleColor: '#f4f4f5',
      bodyColor: '#c4c4cc',
      borderColor: '#3f3f46',
      borderWidth: 1,
    },
  },
  scales: {
    x: {
      ticks: { color: '#9a9aa3', maxRotation: xRotation, minRotation: xRotation },
      grid: { color: 'rgba(255, 255, 255, 0.08)' },
    },
    y: {
      ticks: { color: '#9a9aa3' },
      grid: { color: 'rgba(255, 255, 255, 0.08)' },
    },
  },
})

const isMoney = (unit) => unit === '억원'
const toEok = (v) => (v == null || !Number.isFinite(v) ? null : v / 1e8)

/** 항목 하나짜리 막대그래프. 세로축은 0 부터 (음수는 아래로) */
function buildBar(el, labels, data, title, unit, color, xRotation) {
  if (!el || labels.length < 2) return null
  const base = commonOptions(xRotation)
  return new Chart(el, {
    type: 'bar',
    data: {
      labels,
      datasets: [{ label: title, data, backgroundColor: color, borderRadius: 4, maxBarThickness: 34 }],
    },
    options: {
      ...base,
      plugins: {
        ...base.plugins,
        // 항목이 하나라 범례 대신 제목으로 구분
        legend: { display: false },
        tooltip: {
          ...base.plugins.tooltip,
          callbacks: {
            label: (c) => {
              if (c.parsed.y == null) return '—'
              if (isMoney(unit)) return `${formatEok(c.parsed.y)}원`
              return `${c.parsed.y.toLocaleString('ko-KR', { maximumFractionDigits: 2 })} ${unit}`
            },
          },
        },
        title: { display: true, text: isMoney(unit) ? title : `${title} (${unit})`, color: '#f4f4f5', font: { size: 13, weight: '600' } },
      },
      scales: {
        x: { ...base.scales.x, grid: { display: false } },
        y: {
          ...base.scales.y,
          beginAtZero: true,
          ticks: isMoney(unit)
            ? { ...base.scales.y.ticks, callback: (v) => (v === 0 ? '0' : formatEok(v)) }
            : base.scales.y.ticks,
        },
      },
    },
  })
}

const xRot = computed(() => (props.viewMode === 'quarterly' ? 40 : 0))

const redraw = () => {
  destroyCharts()
  if (!hasEnough.value) return

  const labels = props.series.map((r) => r.label)
  const rot = xRot.value

  const values = (key) => props.series.map((r) => toEok(r[key]))
  chartRev = buildBar(revEl.value, labels, values('revenue'), '매출액', '억원', '#34d399', rot)
  chartOp = buildBar(opEl.value, labels, values('operatingIncome'), '영업이익', '억원', '#fbbf24', rot)
  chartNi = buildBar(niEl.value, labels, values('netIncome'), '당기순이익', '억원', '#60a5fa', rot)

  const ratio = (key) => props.series.map((r) => r[key])
  chartRoe = buildBar(roeEl.value, labels, ratio('roe'), 'ROE', '%', '#4ade80', rot)
  // PBR 은 과거 주가가 아니라 지금 시가총액을 각 시점 자본으로 나눈 값
  chartPbr = buildBar(pbrEl.value, labels, ratio('pbr'), 'PBR · 현재 시가총액 기준', '배', '#c084fc', rot)
}

watch(
  () => [props.series, props.viewMode],
  () => {
    nextTick(redraw)
  },
  { deep: true }
)

onMounted(() => {
  nextTick(redraw)
})

onBeforeUnmount(() => {
  destroyCharts()
})
</script>

<template>
  <section v-if="hasEnough" class="charts-card">
    <div class="charts-grid charts-grid--triple">
      <div class="chart-box">
        <canvas ref="revEl" />
      </div>
      <div class="chart-box">
        <canvas ref="opEl" />
      </div>
      <div class="chart-box">
        <canvas ref="niEl" />
      </div>
    </div>
    <div class="charts-grid charts-grid--pair">
      <div class="chart-box">
        <canvas ref="roeEl" />
      </div>
      <div class="chart-box">
        <canvas ref="pbrEl" />
      </div>
    </div>
  </section>
  <section v-else-if="series.length" class="charts-card charts-card--hint">
    <p v-if="viewMode === 'annual'" class="charts-hint">
      연간 그래프는 사업보고(11011)가 2개 연도 이상일 때 표시됩니다.
    </p>
    <p v-else class="charts-hint">
      분기 그래프는 분기·연간 공시로 만들어진 시계열이 2개 시점 이상일 때 표시됩니다.
    </p>
  </section>
</template>

<style scoped>
.charts-card {
  padding: 1rem 1.25rem 1.25rem;
  margin-bottom: 1.25rem;
  background: #1b1b1f;
  border: 1px solid #2e2e34;
  border-radius: 0.75rem;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06);
}

.charts-card--hint {
  padding: 1rem 1.25rem;
}

.charts-hint {
  margin: 0;
  font-size: 0.875rem;
  color: #9a9aa3;
}

.charts-grid {
  display: grid;
  gap: 1.25rem;
}

@media (min-width: 900px) {
  .charts-grid--triple {
    grid-template-columns: repeat(3, 1fr);
  }

  .charts-grid--pair {
    grid-template-columns: repeat(2, 1fr);
  }
}

.charts-grid--pair {
  margin-top: 1.25rem;
}

.chart-box {
  position: relative;
  height: 240px;
  min-height: 200px;
}
</style>

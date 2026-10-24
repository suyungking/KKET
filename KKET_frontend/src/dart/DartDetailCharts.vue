<script setup>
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
const ratioEl = ref(null)

/** @type {Chart|null} */
let chartRev = null
/** @type {Chart|null} */
let chartOp = null
/** @type {Chart|null} */
let chartNi = null
/** @type {Chart|null} */
let chartRatio = null

const hasEnough = computed(() => props.series.length >= 2)

const destroyCharts = () => {
  chartRev?.destroy()
  chartRev = null
  chartOp?.destroy()
  chartOp = null
  chartNi?.destroy()
  chartNi = null
  chartRatio?.destroy()
  chartRatio = null
}

const commonOptions = (xRotation = 0) => ({
  responsive: true,
  maintainAspectRatio: false,
  interaction: { mode: 'index', intersect: false },
  plugins: {
    legend: {
      labels: { color: '#64748b', boxWidth: 10, font: { size: 11 } },
    },
    tooltip: {
      backgroundColor: 'rgba(255, 255, 255, 0.97)',
      titleColor: '#0f172a',
      bodyColor: '#475569',
      borderColor: 'rgba(226, 232, 240, 0.95)',
      borderWidth: 1,
    },
  },
  scales: {
    x: {
      ticks: { color: '#64748b', maxRotation: xRotation, minRotation: xRotation },
      grid: { color: 'rgba(15, 23, 42, 0.06)' },
    },
    y: {
      ticks: { color: '#64748b' },
      grid: { color: 'rgba(15, 23, 42, 0.06)' },
    },
  },
})

const toEok = (v) => (v == null || !Number.isFinite(v) ? null : v / 1e8)

/**
 * @param {HTMLCanvasElement|null} el
 * @param {string[]} labels
 * @param {(number|null)[]} data
 * @param {string} datasetLabel
 * @param {string} title
 * @param {string} borderColor
 * @param {number} xRotation
 */
function buildSingleLine(el, labels, data, datasetLabel, title, borderColor, xRotation) {
  if (!el || labels.length < 2) return null
  return new Chart(el, {
    type: 'line',
    data: {
      labels,
      datasets: [
        {
          label: datasetLabel,
          data,
          borderColor,
          backgroundColor: `${borderColor}33`,
          tension: 0.25,
          fill: false,
          pointRadius: 3,
        },
      ],
    },
    options: {
      ...commonOptions(xRotation),
      plugins: {
        ...commonOptions(xRotation).plugins,
        title: {
          display: true,
          text: title,
          color: '#0f172a',
          font: { size: 13, weight: '600' },
        },
      },
      scales: {
        ...commonOptions(xRotation).scales,
        y: {
          ...commonOptions(xRotation).scales.y,
          title: { display: true, text: '억원', color: '#64748b', font: { size: 10 } },
        },
      },
    },
  })
}

const suffix = computed(() => (props.viewMode === 'annual' ? '(사업보고)' : '(분기)'))
const xRot = computed(() => (props.viewMode === 'quarterly' ? 40 : 0))

const redraw = () => {
  destroyCharts()
  if (!hasEnough.value) return

  const labels = props.series.map((r) => r.label)
  const rot = xRot.value

  chartRev = buildSingleLine(
    revEl.value,
    labels,
    props.series.map((r) => toEok(r.revenue)),
    '매출액 (억원)',
    `매출액 추이 ${suffix.value}`,
    '#34d399',
    rot
  )
  chartOp = buildSingleLine(
    opEl.value,
    labels,
    props.series.map((r) => toEok(r.operatingIncome)),
    '영업이익 (억원)',
    `영업이익 추이 ${suffix.value}`,
    '#fbbf24',
    rot
  )
  chartNi = buildSingleLine(
    niEl.value,
    labels,
    props.series.map((r) => toEok(r.netIncome)),
    '당기순이익 (억원)',
    `당기순이익 추이 ${suffix.value}`,
    '#60a5fa',
    rot
  )

  if (!ratioEl.value) return
  const base = commonOptions(rot)
  chartRatio = new Chart(ratioEl.value, {
    type: 'line',
    data: {
      labels,
      datasets: [
        {
          label: 'ROE (%)',
          data: props.series.map((r) => r.roe),
          borderColor: '#4ade80',
          backgroundColor: 'rgba(74, 222, 128, 0.12)',
          tension: 0.25,
          pointRadius: 3,
          yAxisID: 'y',
        },
        {
          label: 'PBR (배)',
          data: props.series.map((r) => r.pbr),
          borderColor: '#c084fc',
          backgroundColor: 'rgba(192, 132, 252, 0.12)',
          tension: 0.25,
          pointRadius: 3,
          yAxisID: 'y1',
        },
      ],
    },
    options: {
      ...base,
      plugins: {
        ...base.plugins,
        title: {
          display: true,
          text: `ROE · PBR 추이 ${suffix.value}`,
          color: '#0f172a',
          font: { size: 13, weight: '600' },
        },
      },
      scales: {
        x: base.scales.x,
        y: {
          type: 'linear',
          position: 'left',
          ticks: { color: '#64748b' },
          grid: { color: 'rgba(15, 23, 42, 0.06)' },
          title: { display: true, text: 'ROE (%)', color: '#64748b', font: { size: 10 } },
        },
        y1: {
          type: 'linear',
          position: 'right',
          ticks: { color: '#64748b' },
          grid: { drawOnChartArea: false },
          title: { display: true, text: 'PBR (배)', color: '#64748b', font: { size: 10 } },
        },
      },
    },
  })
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
    <div class="chart-box chart-box--wide">
      <canvas ref="ratioEl" />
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
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 0.75rem;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06);
}

.charts-card--hint {
  padding: 1rem 1.25rem;
}

.charts-hint {
  margin: 0;
  font-size: 0.875rem;
  color: #64748b;
}

.charts-grid {
  display: grid;
  gap: 1.25rem;
}

@media (min-width: 900px) {
  .charts-grid--triple {
    grid-template-columns: repeat(3, 1fr);
  }
}

.chart-box {
  position: relative;
  height: 240px;
  min-height: 200px;
}

.chart-box--wide {
  margin-top: 1.25rem;
  height: 260px;
  min-height: 220px;
}
</style>

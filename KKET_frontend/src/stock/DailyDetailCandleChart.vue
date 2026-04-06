<script setup>
import {
  Chart,
  registerables,
} from 'chart.js'
import { CandlestickController, CandlestickElement } from 'chartjs-chart-financial'
import zoomPlugin from 'chartjs-plugin-zoom'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'

Chart.register(...registerables, CandlestickController, CandlestickElement, zoomPlugin)

/**
 * @typedef {{ x: number, o: number, h: number, l: number, c: number }} CandlePoint
 */

const props = defineProps({
  /** 시간순(과거→최신) OHLC, x = epoch ms */
  points: {
    type: Array,
    default: () => [],
  },
  /** 'replace' | 'prepend' — prepend 시 X축 뷰를 유지하며 데이터만 앞에 붙임 */
  extendMode: {
    type: String,
    default: 'replace',
  },
  hasMorePast: {
    type: Boolean,
    default: true,
  },
  loadingOlder: {
    type: Boolean,
    default: false,
  },
})

const emit = defineEmits(['need-older'])

const canvasEl = ref(null)
/** 툴팁·틱 라벨용 (인덱스 → YYYY-MM-DD) */
const candleLabels = ref([])

/** @type {Chart | null} */
let chart = null
const lastPointCount = ref(0)

const hasData = computed(() => props.points.length > 0)

const LOAD_PAST_THRESHOLD = 18

const formatWon = (n) => {
  if (n == null || !Number.isFinite(Number(n))) return '—'
  return `${Number(n).toLocaleString('ko-KR')}원`
}

const formatDayTitle = (ms) => {
  if (ms == null) return ''
  const d = new Date(ms)
  if (Number.isNaN(d.getTime())) return ''
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

const destroyChart = () => {
  chart?.destroy()
  chart = null
}

const mapPointsToChartData = (points) => {
  const labels = points.map((p) => formatDayTitle(p.x))
  const data = points.map((p, i) => ({
    x: i,
    o: p.o,
    h: p.h,
    l: p.l,
    c: p.c,
  }))
  return { labels, data }
}

const chartOptions = (n) => ({
  responsive: true,
  maintainAspectRatio: false,
  interaction: { mode: 'index', intersect: false },
  plugins: {
    zoom: {
      limits: {
        x: { min: -0.5, max: n - 0.5, minRange: 2 },
      },
      pan: {
        enabled: true,
        mode: 'x',
        onPanComplete: ({ chart: ch }) => {
          if (!props.hasMorePast || props.loadingOlder) return
          const xScale = ch?.scales?.x
          if (!xScale || !Number.isFinite(xScale.min)) return
          if (xScale.min < LOAD_PAST_THRESHOLD) {
            emit('need-older')
          }
        },
      },
      zoom: {
        wheel: { enabled: true, speed: 0.12 },
        pinch: { enabled: true },
        mode: 'x',
      },
    },
    legend: { display: false },
    tooltip: {
      displayColors: false,
      backgroundColor: 'rgba(15, 23, 42, 0.94)',
      titleColor: '#e2e8f0',
      bodyColor: '#cbd5e1',
      borderColor: 'rgba(148, 163, 184, 0.25)',
      borderWidth: 1,
      padding: 10,
      callbacks: {
        title(items) {
          const labels = candleLabels.value
          const idx = Math.round(Number(items[0]?.parsed?.x))
          if (!Number.isFinite(idx) || idx < 0 || idx >= labels.length) return ''
          return labels[idx]
        },
        label(ctx) {
          const p = ctx.raw
          if (!p || typeof p !== 'object') return ''
          return [`고가 ${formatWon(p.h)}`, `저가 ${formatWon(p.l)}`, `종가 ${formatWon(p.c)}`]
        },
      },
    },
  },
  scales: {
    x: {
      type: 'linear',
      min: -0.5,
      max: n - 0.5,
      ticks: {
        color: '#94a3b8',
        maxRotation: 0,
        autoSkip: true,
        maxTicksLimit: 14,
        stepSize: 1,
        callback(value) {
          const labels = candleLabels.value
          const i = Number(value)
          if (!Number.isInteger(i) || i < 0 || i >= labels.length) return ''
          const s = labels[i]
          if (!s) return ''
          const parts = s.split('-')
          return parts.length === 3 ? `${Number(parts[1])}/${Number(parts[2])}` : s
        },
      },
      grid: { color: 'rgba(148, 163, 184, 0.12)' },
    },
    y: {
      ticks: {
        color: '#94a3b8',
        callback: (v) => (Number.isFinite(v) ? Number(v).toLocaleString('ko-KR') : v),
      },
      grid: { color: 'rgba(148, 163, 184, 0.12)' },
    },
  },
})

const buildChart = () => {
  destroyChart()
  if (!canvasEl.value || !props.points.length) return

  const { labels, data } = mapPointsToChartData(props.points)
  candleLabels.value = labels
  const n = data.length
  lastPointCount.value = n

  chart = new Chart(canvasEl.value, {
    type: 'candlestick',
    data: {
      datasets: [
        {
          label: '일봉',
          data,
          borderColors: {
            up: '#60a5fa',
            down: '#f87171',
            unchanged: '#94a3b8',
          },
          backgroundColors: {
            up: 'rgba(96, 165, 250, 0.35)',
            down: 'rgba(248, 113, 113, 0.35)',
            unchanged: 'rgba(148, 163, 184, 0.35)',
          },
        },
      ],
    },
    options: chartOptions(n),
  })
}

const applyPrepend = () => {
  if (!chart || !canvasEl.value || !props.points.length) return

  const prevN = lastPointCount.value
  const { labels, data } = mapPointsToChartData(props.points)
  const n = data.length
  if (n <= prevN) {
    buildChart()
    return
  }

  const delta = n - prevN
  const scale = chart.scales.x
  const oldMin = scale.min
  const oldMax = scale.max

  candleLabels.value = labels
  chart.data.datasets[0].data = data

  const zl = chart.options.plugins?.zoom?.limits
  if (zl?.x) {
    zl.x.max = n - 0.5
  }

  scale.min = oldMin + delta
  scale.max = oldMax + delta
  chart.update('none')
  lastPointCount.value = n
}

const syncChart = () => {
  if (!canvasEl.value) return

  const n = props.points.length
  if (n === 0) {
    destroyChart()
    candleLabels.value = []
    lastPointCount.value = 0
    return
  }

  if (!chart) {
    buildChart()
    return
  }

  if (props.extendMode === 'prepend' && n > lastPointCount.value) {
    applyPrepend()
    return
  }

  buildChart()
}

/** 부모가 매 렌더마다 points 배열 참조를 새로 만들면 차트가 매번 재생성되어 팬/줌이 먹지 않음 → 내용 지문만 감시 (extendMode 제외: prepend 후 replace만 바뀌면 재빌드 금지) */
const pointsSyncKey = computed(() => {
  const pts = props.points
  const n = pts.length
  if (!n) return '0'
  const a = pts[0]
  const b = pts[n - 1]
  return `${n}|${a.x}|${a.c}|${b.x}|${b.c}`
})

watch(pointsSyncKey, () => nextTick(syncChart), { flush: 'post' })

onMounted(() => nextTick(syncChart))
onBeforeUnmount(() => destroyChart())
</script>

<template>
  <div v-if="hasData" class="candle-card">
    <div class="candle-card__head">
      <span class="candle-card__title">일봉</span>
      <span class="candle-card__hint">
        아래 투자자 기간과 별개 · 휠 확대·축소 · 드래그 이동 · 왼쪽 끝에서 과거 자동 로드
      </span>
    </div>
    <div class="candle-card__chart" :class="{ 'candle-card__chart--loading': loadingOlder }">
      <canvas ref="canvasEl" />
    </div>
  </div>
  <div v-else class="candle-card candle-card--empty">
    <p class="candle-card__empty">이 기간에 표시할 가격 데이터가 없습니다.</p>
  </div>
</template>

<style scoped>
.candle-card {
  margin-bottom: 1.25rem;
  padding: 1rem 1.25rem 1.15rem;
  background: rgba(30, 41, 59, 0.85);
  border: 1px solid rgba(148, 163, 184, 0.2);
  border-radius: 0.75rem;
  backdrop-filter: blur(8px);
}

.candle-card__head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem 1rem;
  margin-bottom: 0.75rem;
}

.candle-card__title {
  font-size: 0.9375rem;
  font-weight: 700;
  color: #f1f5f9;
}

.candle-card__hint {
  flex: 1;
  min-width: 12rem;
  font-size: 0.75rem;
  color: #64748b;
  line-height: 1.4;
}

.candle-card__chart {
  position: relative;
  height: min(360px, 48vh);
  min-height: 220px;
}

.candle-card__chart--loading {
  opacity: 0.85;
  pointer-events: none;
}

.candle-card--empty {
  padding: 1.25rem;
}

.candle-card__empty {
  margin: 0;
  font-size: 0.875rem;
  color: #94a3b8;
  text-align: center;
}
</style>

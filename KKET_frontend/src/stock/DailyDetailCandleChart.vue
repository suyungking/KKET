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
/** 틱 라벨용 (인덱스 → YYYY-MM-DD) */
const candleLabels = ref([])

/** @type {Chart | null} */
let chart = null
const lastPointCount = ref(0)

const hasData = computed(() => props.points.length > 0)

const LOAD_PAST_THRESHOLD = 18
/** 기간 버튼을 눌렀을 때 최근 캔들 오른쪽에 비워 두는 비율 */
const RIGHT_PADDING_RATIO = 0.1
/** 직접 끌어서 만들 수 있는 최대 여백 (화면 폭 대비) */
const MAX_RIGHT_SPACE_RATIO = 0.5

const UP = '#f04452'
const DOWN = '#3b82f6'
const FLAT = '#94a3b8'

/** 거래일 수 기준 보기 범위 (0 = 불러온 전체) */
const RANGES = [
  { key: '1m', label: '1개월', bars: 21 },
  { key: '3m', label: '3개월', bars: 63 },
  { key: '6m', label: '6개월', bars: 126 },
  { key: '1y', label: '1년', bars: 250 },
  { key: 'all', label: '전체', bars: 0 },
]
/** 이동평균선 기본값. 사용자가 바꾼 설정은 브라우저에 저장 */
const MA_DEFAULTS = [
  { days: 5, color: '#facc15', on: true },
  { days: 20, color: '#c084fc', on: true },
  { days: 60, color: '#34d399', on: true },
  { days: 120, color: '#fb923c', on: true },
  { days: 240, color: '#e4e4e7', on: true },
]
const MA_STORAGE_KEY = 'kket.maLines'
const MA_MIN = 2
const MA_MAX = 600

const clampDays = (value, fallback) => {
  const n = Math.round(Number(value))
  return Number.isFinite(n) && value !== '' ? Math.min(MA_MAX, Math.max(MA_MIN, n)) : fallback
}

const loadMaLines = () => {
  let saved = []
  try {
    saved = JSON.parse(localStorage.getItem(MA_STORAGE_KEY)) || []
  } catch {
    /* 저장소를 못 쓰거나 값이 깨졌으면 기본값 */
  }
  return MA_DEFAULTS.map((d, i) => ({
    days: clampDays(saved[i]?.days, d.days),
    color: /^#[0-9a-f]{6}$/i.test(saved[i]?.color) ? saved[i].color : d.color,
    on: typeof saved[i]?.on === 'boolean' ? saved[i].on : d.on,
  }))
}
const range = ref('6m')
const maLines = ref(loadMaLines())
const settingsOpen = ref(false)
const settingsRoot = ref(null)

/** 팝업 바깥을 누르거나 Esc 를 누르면 닫기 */
const closeOnOutside = (e) => {
  if (settingsOpen.value && !settingsRoot.value?.contains(e.target)) settingsOpen.value = false
}
const closeOnEscape = (e) => {
  if (e.key === 'Escape') settingsOpen.value = false
}
const hoverIndex = ref(null)

/** 상단 정보줄: 커서가 가리키는 날, 없으면 최신일 */
const info = computed(() => {
  const pts = props.points
  if (!pts.length) return null
  const i = hoverIndex.value != null && pts[hoverIndex.value] ? hoverIndex.value : pts.length - 1
  const p = pts[i]
  const diff = p.prevClose == null ? null : p.c - p.prevClose
  return { ...p, date: formatDayTitle(p.x), diff, rate: diff == null || !p.prevClose ? null : (diff / p.prevClose) * 100 }
})

const hasVolume = computed(() => props.points.some((p) => p.volume != null))

const num = (n) => (n == null || !Number.isFinite(Number(n)) ? '—' : Number(n).toLocaleString('ko-KR'))
const compact = new Intl.NumberFormat('ko-KR', { notation: 'compact', maximumFractionDigits: 1 })
const signClass = (v) => (v > 0 ? 'up' : v < 0 ? 'down' : '')

const movingAverage = (points, days) => {
  let sum = 0
  return points.map((p, i) => {
    sum += p.c
    if (i >= days) sum -= points[i - days].c
    return { x: i, y: i >= days - 1 ? Math.round(sum / days) : null }
  })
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

const mapPointsToChartData = (points) => ({
  labels: points.map((p) => formatDayTitle(p.x)),
  datasets: [
    points.map((p, i) => ({ x: i, o: p.o, h: p.h, l: p.l, c: p.c })),
    ...maLines.value.map((m) => movingAverage(points, m.days)),
    points.map((p, i) => ({ x: i, y: p.volume })),
  ],
})

/** 보이는 구간의 가격·거래량에 맞춰 세로축 조정 */
const fitY = (ch) => {
  const x = ch.options.scales.x
  const from = Math.max(0, Math.ceil(x.min))
  const to = Math.min(props.points.length - 1, Math.floor(x.max))
  let lo = Infinity
  let hi = -Infinity
  let vol = 0
  for (let i = from; i <= to; i++) {
    const p = props.points[i]
    if (!p) continue
    lo = Math.min(lo, p.l)
    hi = Math.max(hi, p.h)
    vol = Math.max(vol, p.volume || 0)
  }
  if (!Number.isFinite(lo)) return
  const pad = (hi - lo) * 0.06 || hi * 0.02
  ch.options.scales.y.min = Math.max(0, lo - pad)
  ch.options.scales.y.max = hi + pad
  if (ch.options.scales.volume) ch.options.scales.volume.max = (vol || 1) * 1.15
}

const onViewChange = (ch) => {
  let { min, max } = ch.scales.x
  // 오른쪽 빈 공간은 화면의 절반까지만
  const over = max - (props.points.length - 0.5 + (max - min) * MAX_RIGHT_SPACE_RATIO)
  if (over > 0) {
    min = Math.max(-0.5, min - over)
    max -= over
  }
  ch.options.scales.x.min = min
  ch.options.scales.x.max = max
  range.value = ''
  fitY(ch)
  ch.update('none')
}

/** 커서 위치에 세로 점선 */
const crosshair = {
  id: 'crosshair',
  afterDatasetsDraw(ch) {
    const i = hoverIndex.value
    if (i == null) return
    const px = ch.scales.x.getPixelForValue(i)
    const { left, right, top, bottom } = ch.chartArea
    if (px < left || px > right) return
    const { ctx } = ch
    ctx.save()
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.35)'
    ctx.setLineDash([4, 4])
    ctx.beginPath()
    ctx.moveTo(px, top)
    ctx.lineTo(px, bottom)
    ctx.stroke()
    ctx.restore()
  },
}

/** 최신 종가 위치에 가로 점선과 가격표 */
const lastPriceLine = {
  id: 'lastPriceLine',
  afterDatasetsDraw(ch) {
    const last = props.points[props.points.length - 1]
    if (!last) return
    const y = ch.scales.y
    const py = y.getPixelForValue(last.c)
    if (py < y.top || py > y.bottom) return
    const color = last.prevClose == null || last.c === last.prevClose ? FLAT : last.c > last.prevClose ? UP : DOWN
    const { left, right } = ch.chartArea
    const { ctx } = ch
    ctx.save()
    ctx.strokeStyle = color
    ctx.setLineDash([3, 3])
    ctx.beginPath()
    ctx.moveTo(left, py)
    ctx.lineTo(right, py)
    ctx.stroke()
    ctx.fillStyle = color
    ctx.fillRect(right, py - 10, y.width, 20)
    ctx.fillStyle = '#fff'
    ctx.font = '600 11px system-ui, sans-serif'
    ctx.textBaseline = 'middle'
    ctx.fillText(num(last.c), right + 6, py)
    ctx.restore()
  },
}

const setHover = (ch, i) => {
  if (hoverIndex.value === i) return
  hoverIndex.value = i
  ch.draw()
}

const chartOptions = (n, showVolume) => ({
  responsive: true,
  maintainAspectRatio: false,
  animation: false,
  events: ['mousemove', 'mouseout', 'touchstart', 'touchmove'],
  onHover: (e, _elements, ch) => {
    const i = Math.round(ch.scales.x.getValueForPixel(e.x))
    setHover(ch, e.type === 'mouseout' || i < 0 || i >= props.points.length ? null : i)
  },
  plugins: {
    zoom: {
      limits: {
        x: { min: -0.5, max: n * 2, minRange: 10 },
      },
      pan: {
        enabled: true,
        mode: 'x',
        onPan: ({ chart: ch }) => onViewChange(ch),
        onPanComplete: ({ chart: ch }) => {
          if (!props.hasMorePast || props.loadingOlder) return
          if (ch.scales.x.min < LOAD_PAST_THRESHOLD) emit('need-older')
        },
      },
      zoom: {
        wheel: { enabled: true, speed: 0.12 },
        pinch: { enabled: true },
        mode: 'x',
        onZoom: ({ chart: ch }) => onViewChange(ch),
      },
    },
    legend: { display: false },
    tooltip: { enabled: false },
  },
  scales: {
    x: {
      type: 'linear',
      offset: false,
      min: -0.5,
      max: n - 0.5,
      ticks: {
        color: '#9a9aa3',
        maxRotation: 0,
        autoSkip: true,
        maxTicksLimit: 10,
        callback(value) {
          const s = candleLabels.value[Number(value)]
          if (!Number.isInteger(Number(value)) || !s) return ''
          const [y, m, d] = s.split('-')
          return `${y.slice(2)}.${m}.${d}`
        },
      },
      grid: { display: false },
    },
    y: {
      position: 'right',
      stack: 'price',
      stackWeight: 4,
      weight: 1,
      afterFit: (axis) => {
        axis.width = 72
      },
      ticks: {
        color: '#9a9aa3',
        includeBounds: false,
        callback: (v) => Number(v).toLocaleString('ko-KR'),
      },
      grid: { color: 'rgba(255, 255, 255, 0.06)' },
    },
    ...(showVolume
      ? {
          volume: {
            position: 'right',
            stack: 'price',
            stackWeight: 1,
            weight: 2,
            beginAtZero: true,
            afterFit: (axis) => {
              axis.width = 72
            },
            ticks: { color: '#7c7c86', maxTicksLimit: 3, includeBounds: false, callback: (v) => compact.format(v) },
            grid: { color: 'rgba(255, 255, 255, 0.06)' },
          },
        }
      : {}),
  },
})

const applyRange = (key) => {
  range.value = key
  if (!chart) return
  const n = props.points.length
  const bars = RANGES.find((r) => r.key === key)?.bars || n
  const shown = Math.min(bars, n)
  chart.options.scales.x.min = n - shown - 0.5
  chart.options.scales.x.max = n - 0.5 + Math.max(2, Math.round(shown * RIGHT_PADDING_RATIO))
  fitY(chart)
  chart.update('none')
}

const candleColor = (i) => {
  const p = props.points[i]
  if (!p) return FLAT
  return p.c > p.o ? UP : p.c < p.o ? DOWN : FLAT
}

const buildChart = () => {
  destroyChart()
  if (!canvasEl.value || !props.points.length) return

  const { labels, datasets } = mapPointsToChartData(props.points)
  candleLabels.value = labels
  const n = labels.length
  lastPointCount.value = n
  hoverIndex.value = null

  const colors = { up: UP, down: DOWN, unchanged: FLAT }
  const [candles, ...rest] = datasets
  const volume = rest.pop()

  chart = new Chart(canvasEl.value, {
    type: 'candlestick',
    data: {
      datasets: [
        { label: '일봉', data: candles, borderColors: colors, backgroundColors: colors, borderColor: colors, backgroundColor: colors, yAxisID: 'y', order: 2 },
        ...maLines.value.map((m, i) => ({
          type: 'line',
          label: `${m.days}일선`,
          data: rest[i],
          borderColor: m.color,
          borderWidth: 1.2,
          pointRadius: 0,
          hidden: !m.on,
          yAxisID: 'y',
          order: 1,
        })),
        ...(hasVolume.value
          ? [
              {
                type: 'bar',
                label: '거래량',
                data: volume,
                backgroundColor: (c) => `${candleColor(c.dataIndex)}99`,
                barPercentage: 0.9,
                categoryPercentage: 0.9,
                yAxisID: 'volume',
                order: 3,
              },
            ]
          : []),
      ],
    },
    options: chartOptions(n, hasVolume.value),
    plugins: [crosshair, lastPriceLine],
  })
  applyRange(range.value || '6m')
}

/** 설정이 바뀌면 보고 있던 범위를 유지한 채 선만 갱신 */
const applyMaLines = () => {
  try {
    localStorage.setItem(MA_STORAGE_KEY, JSON.stringify(maLines.value))
  } catch {
    /* 저장 실패해도 화면에는 적용 */
  }
  if (!chart) return
  maLines.value.forEach((m, i) => {
    const set = chart.data.datasets[1 + i]
    set.label = `${m.days}일선`
    set.data = movingAverage(props.points, m.days)
    set.borderColor = m.color
    chart.setDatasetVisibility(1 + i, m.on)
    set.hidden = !m.on
  })
  chart.update('none')
}

watch(maLines, applyMaLines, { deep: true })

const onDaysChange = (line, event) => {
  line.days = clampDays(event.target.value, line.days)
  event.target.value = line.days
}

const resetMaLines = () => {
  maLines.value = MA_DEFAULTS.map((d) => ({ ...d }))
}

const applyPrepend = () => {
  if (!chart || !canvasEl.value || !props.points.length) return

  const prevN = lastPointCount.value
  const { labels, datasets } = mapPointsToChartData(props.points)
  const n = labels.length
  if (n <= prevN) {
    buildChart()
    return
  }

  const delta = n - prevN
  const x = chart.options.scales.x
  const oldMin = chart.scales.x.min
  const oldMax = chart.scales.x.max

  candleLabels.value = labels
  chart.data.datasets.forEach((set, i) => {
    set.data = i < 1 + maLines.value.length ? datasets[i] : datasets[datasets.length - 1]
  })

  const zl = chart.options.plugins?.zoom?.limits
  if (zl?.x) {
    zl.x.max = n * 2
  }

  x.min = oldMin + delta
  x.max = oldMax + delta
  fitY(chart)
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
  return `${n}|${a.x}|${a.c}|${b.x}|${b.c}|${a.o}|${b.o}`
})

watch(pointsSyncKey, () => nextTick(syncChart), { flush: 'post' })

onMounted(() => {
  document.addEventListener('pointerdown', closeOnOutside)
  document.addEventListener('keydown', closeOnEscape)
  nextTick(syncChart)
})
onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', closeOnOutside)
  document.removeEventListener('keydown', closeOnEscape)
  destroyChart()
})
</script>

<template>
  <div v-if="hasData" class="candle-card">
    <div class="candle-card__head">
      <span class="candle-card__title">일봉</span>
      <div class="seg" role="group" aria-label="차트 범위">
        <button
          v-for="r in RANGES"
          :key="r.key"
          type="button"
          class="seg-btn"
          :class="{ 'seg-btn--on': range === r.key }"
          :aria-pressed="range === r.key"
          @click="applyRange(r.key)"
        >
          {{ r.label }}
        </button>
      </div>
    </div>

    <dl v-if="info" class="ohlc">
      <div class="ohlc__date">{{ info.date }}</div>
      <div><dt>시가{{ info.openEstimated ? '(추정)' : '' }}</dt><dd>{{ num(info.o) }}</dd></div>
      <div><dt>고가</dt><dd>{{ num(info.h) }}</dd></div>
      <div><dt>저가</dt><dd>{{ num(info.l) }}</dd></div>
      <div>
        <dt>종가</dt>
        <dd :class="signClass(info.diff)">
          {{ num(info.c) }}
          <template v-if="info.rate != null">({{ info.diff > 0 ? '+' : '' }}{{ info.rate.toFixed(2) }}%)</template>
        </dd>
      </div>
      <div><dt>거래량</dt><dd>{{ num(info.volume) }}</dd></div>
    </dl>

    <div class="ma-legend">
      <button
        v-for="(m, i) in maLines"
        :key="i"
        type="button"
        class="ma-btn"
        :class="{ 'ma-btn--off': !m.on }"
        :aria-pressed="m.on"
        @click="m.on = !m.on"
      >
        <i :style="{ background: m.color }" />{{ m.days }}일선
      </button>
      <div ref="settingsRoot" class="ma-settings">
        <button
          type="button"
          class="ma-setting-btn"
          aria-haspopup="dialog"
          :aria-expanded="settingsOpen"
          @click="settingsOpen = !settingsOpen"
        >
          설정
        </button>

        <div v-if="settingsOpen" class="ma-popup" role="dialog" aria-label="이동평균선 설정">
          <div class="ma-popup__head">
            <span>이동평균선 설정</span>
            <button type="button" class="ma-popup__close" aria-label="닫기" @click="settingsOpen = false">×</button>
          </div>
          <div v-for="(m, i) in maLines" :key="i" class="ma-row">
            <input v-model="m.on" type="checkbox" :aria-label="`${m.days}일선 표시`" />
            <input
              type="number"
              class="ma-days"
              :min="MA_MIN"
              :max="MA_MAX"
              :value="m.days"
              :aria-label="`이동평균 ${i + 1} 기간(일)`"
              @change="onDaysChange(m, $event)"
            />
            <span>일선</span>
            <input v-model="m.color" type="color" class="ma-color" :aria-label="`${m.days}일선 색`" />
          </div>
          <div class="ma-popup__foot">
            <button type="button" class="ma-setting-btn" @click="resetMaLines">기본값</button>
          </div>
        </div>
      </div>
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
  background: #1b1b1f;
  border: 1px solid #2e2e34;
  border-radius: 0.75rem;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06);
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
  color: #f4f4f5;
}

.candle-card__chart {
  position: relative;
  height: 440px;
  cursor: crosshair;
}

.candle-card__head {
  justify-content: space-between;
}

.seg {
  display: flex;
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

.ohlc {
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem 1.1rem;
  margin: 0 0 0.5rem;
  font-size: 0.8125rem;
  font-variant-numeric: tabular-nums;
}

.ohlc > div {
  display: flex;
  gap: 0.35rem;
}

.ohlc__date {
  font-weight: 700;
  color: #f4f4f5;
}

.ohlc dt {
  color: #7c7c86;
}

.ohlc dd {
  margin: 0;
  color: #d4d4d8;
}

.ohlc dd.up {
  color: #f87171;
}

.ohlc dd.down {
  color: #60a5fa;
}

.ma-setting-btn {
  padding: 0.2rem 0.6rem;
  border: 1px solid #3f3f46;
  border-radius: 6px;
  background: transparent;
  font-size: 0.75rem;
  color: #b4b4bc;
}

.ma-settings {
  position: relative;
}

.ma-popup {
  position: absolute;
  top: calc(100% + 6px);
  left: 0;
  z-index: 20;
  display: flex;
  flex-direction: column;
  gap: 0.6rem;
  width: 220px;
  padding: 0.85rem 1rem;
  background: #232328;
  border: 1px solid #3f3f46;
  border-radius: 10px;
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.5);
  font-size: 0.75rem;
  color: #b4b4bc;
}

.ma-popup__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 0.8125rem;
  font-weight: 700;
  color: #f4f4f5;
}

.ma-popup__close {
  padding: 0 0.25rem;
  border: 0;
  background: transparent;
  font-size: 1.1rem;
  line-height: 1;
  color: #9a9aa3;
}

.ma-popup__foot {
  display: flex;
  justify-content: flex-end;
}

.ma-row {
  display: flex;
  align-items: center;
  gap: 0.35rem;
}

.ma-days {
  width: 4.2rem;
  padding: 0.2rem 0.4rem;
  border: 1px solid #3f3f46;
  border-radius: 6px;
  background: #1b1b1f;
  color: #f4f4f5;
  font: inherit;
}

.ma-color {
  margin-left: auto;
  width: 26px;
  height: 22px;
  padding: 0;
  border: 0;
  background: transparent;
  cursor: pointer;
}

.ma-legend {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.75rem;
  margin-bottom: 0.5rem;
}

.ma-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  padding: 0;
  border: 0;
  background: transparent;
  font-size: 0.75rem;
  color: #d4d4d8;
}

.ma-btn i {
  width: 14px;
  height: 2px;
}

.ma-btn--off {
  opacity: 0.35;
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
  color: #9a9aa3;
  text-align: center;
}
</style>

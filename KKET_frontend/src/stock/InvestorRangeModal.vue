<script setup>
import { computed, ref, watch } from 'vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  /** YYYY-MM-DD — 빠른 선택·캘린더 기준일 */
  latestDate: { type: String, default: '' },
})

const emit = defineEmits(['update:modelValue', 'confirm'])

const toDate = (value) => {
  if (!value) return null
  const d = new Date(`${value}T12:00:00`)
  return Number.isNaN(d.getTime()) ? null : d
}

const toYmd = (d) => {
  if (!(d instanceof Date) || Number.isNaN(d.getTime())) return ''
  const y = d.getFullYear()
  const m = `${d.getMonth() + 1}`.padStart(2, '0')
  const day = `${d.getDate()}`.padStart(2, '0')
  return `${y}-${m}-${day}`
}

const addDays = (ymd, delta) => {
  const d = toDate(ymd)
  if (!d) return ''
  d.setDate(d.getDate() + delta)
  return toYmd(d)
}

const addMonths = (ymd, months) => {
  const d = toDate(ymd)
  if (!d) return ''
  d.setMonth(d.getMonth() + months)
  return toYmd(d)
}

const compareYmd = (a, b) => {
  if (!a || !b) return 0
  return a < b ? -1 : a > b ? 1 : 0
}

const tab = ref('custom')
const calendarYear = ref(new Date().getFullYear())
const calendarMonth = ref(new Date().getMonth() + 1)
const rangeStart = ref('')
const rangeEnd = ref('')
/** 0: 다음 클릭이 구간 시작, 1: 다음 클릭이 구간 끝 */
const pickPhase = ref(0)

const weekdayLabels = ['일', '월', '화', '수', '목', '금', '토']

const rangeDisplay = computed(() => {
  const a = rangeStart.value
  const b = rangeEnd.value
  if (!a || !b) return '—'
  const fa = a.replace(/-/g, '/')
  const fb = b.replace(/-/g, '/')
  return `${fa} ~ ${fb}`
})

const monthTitle = computed(() => `${calendarYear.value}년 ${calendarMonth.value}월`)

const calendarCells = computed(() => {
  const y = calendarYear.value
  const m = calendarMonth.value
  const first = new Date(y, m - 1, 1)
  const startPad = first.getDay()
  const daysThis = new Date(y, m, 0).getDate()
  const daysPrev = new Date(y, m - 1, 0).getDate()

  const cells = []
  for (let i = 0; i < startPad; i++) {
    const day = daysPrev - startPad + 1 + i
    const mm = m === 1 ? 12 : m - 1
    const yy = m === 1 ? y - 1 : y
    const ymd = `${yy}-${String(mm).padStart(2, '0')}-${String(day).padStart(2, '0')}`
    cells.push({ ymd, day, inMonth: false })
  }
  for (let d = 1; d <= daysThis; d++) {
    const ymd = `${y}-${String(m).padStart(2, '0')}-${String(d).padStart(2, '0')}`
    cells.push({ ymd, day: d, inMonth: true })
  }
  const tail = 42 - cells.length
  const nextM = m === 12 ? 1 : m + 1
  const nextY = m === 12 ? y + 1 : y
  for (let d = 1; d <= tail; d++) {
    const ymd = `${nextY}-${String(nextM).padStart(2, '0')}-${String(d).padStart(2, '0')}`
    cells.push({ ymd, day: d, inMonth: false })
  }
  return cells
})

const isInRange = (ymd) => {
  const a = rangeStart.value
  const b = rangeEnd.value
  if (!a || !b) return false
  const lo = compareYmd(a, b) <= 0 ? a : b
  const hi = compareYmd(a, b) <= 0 ? b : a
  return compareYmd(ymd, lo) >= 0 && compareYmd(ymd, hi) <= 0
}

const isRangeStart = (ymd) => {
  const a = rangeStart.value
  const b = rangeEnd.value
  if (!a || !b) return false
  const lo = compareYmd(a, b) <= 0 ? a : b
  return ymd === lo
}

const isRangeEnd = (ymd) => {
  const a = rangeStart.value
  const b = rangeEnd.value
  if (!a || !b) return false
  const hi = compareYmd(a, b) <= 0 ? b : a
  return ymd === hi
}

const syncCalendarToEnd = () => {
  const d = toDate(rangeEnd.value || props.latestDate)
  if (!d) return
  calendarYear.value = d.getFullYear()
  calendarMonth.value = d.getMonth() + 1
}

const applyQuick = (key) => {
  const base = props.latestDate
  if (!base) return
  tab.value = key
  if (key === 'day') {
    rangeStart.value = base
    rangeEnd.value = base
  } else if (key === 'week') {
    rangeEnd.value = base
    rangeStart.value = addDays(base, -7)
  } else if (key === 'month') {
    rangeEnd.value = base
    rangeStart.value = addMonths(base, -1)
  }
  pickPhase.value = 0
  syncCalendarToEnd()
}

const onDayClick = (ymd) => {
  tab.value = 'custom'
  if (pickPhase.value === 0) {
    rangeStart.value = ymd
    rangeEnd.value = ymd
    pickPhase.value = 1
  } else {
    const a = rangeStart.value
    if (compareYmd(ymd, a) < 0) {
      rangeEnd.value = a
      rangeStart.value = ymd
    } else {
      rangeEnd.value = ymd
    }
    pickPhase.value = 0
  }
}

const resetRange = () => {
  const base = props.latestDate
  if (!base) return
  applyQuick('month')
  tab.value = 'custom'
}

const close = () => {
  emit('update:modelValue', false)
}

const confirm = () => {
  const a = rangeStart.value
  const b = rangeEnd.value
  if (!a || !b) return
  const lo = compareYmd(a, b) <= 0 ? a : b
  const hi = compareYmd(a, b) <= 0 ? b : a
  emit('confirm', { startDate: lo, endDate: hi })
  emit('update:modelValue', false)
}

watch(
  () => props.modelValue,
  (open) => {
    if (!open) return
    const base = props.latestDate
    if (!base) return
    rangeEnd.value = base
    rangeStart.value = addMonths(base, -1)
    tab.value = 'custom'
    pickPhase.value = 0
    syncCalendarToEnd()
  }
)

const cellWeekendClass = (ymd) => {
  const d = toDate(ymd)
  if (!d) return ''
  const w = d.getDay()
  if (w === 0) return 'is-sun'
  if (w === 6) return 'is-sat'
  return ''
}

const yearShift = (dy) => {
  calendarYear.value += dy
}

const monthShift = (dm) => {
  let m = calendarMonth.value + dm
  let y = calendarYear.value
  while (m < 1) {
    m += 12
    y -= 1
  }
  while (m > 12) {
    m -= 12
    y += 1
  }
  calendarMonth.value = m
  calendarYear.value = y
}
</script>

<template>
  <Teleport to="body">
    <div
      v-if="modelValue"
      class="irm-overlay"
      role="dialog"
      aria-modal="true"
      aria-labelledby="irm-title"
      @click.self="close"
    >
      <div class="irm-panel" @click.stop>
        <div class="irm-head">
          <h2 id="irm-title" class="irm-title">조회기간</h2>
          <button type="button" class="irm-close" aria-label="닫기" @click="close">×</button>
        </div>

        <div class="irm-tabs" role="tablist">
          <button
            type="button"
            role="tab"
            :class="{ 'irm-tab--active': tab === 'day' }"
            @click="applyQuick('day')"
          >
            당일
          </button>
          <button
            type="button"
            role="tab"
            :class="{ 'irm-tab--active': tab === 'week' }"
            @click="applyQuick('week')"
          >
            1주
          </button>
          <button
            type="button"
            role="tab"
            :class="{ 'irm-tab--active': tab === 'month' }"
            @click="applyQuick('month')"
          >
            1개월
          </button>
          <button
            type="button"
            role="tab"
            :class="{ 'irm-tab--active': tab === 'custom' }"
            @click="tab = 'custom'"
          >
            직접설정
          </button>
        </div>

        <div class="irm-range-box">{{ rangeDisplay }}</div>

        <div class="irm-cal-head">
          <button type="button" class="irm-nav" aria-label="이전 해" @click="yearShift(-1)">≪</button>
          <button type="button" class="irm-nav" aria-label="다음 해" @click="yearShift(1)">≫</button>
          <span class="irm-cal-title">{{ monthTitle }}</span>
          <button type="button" class="irm-nav" aria-label="이전 달" @click="monthShift(-1)">‹</button>
          <button type="button" class="irm-nav" aria-label="다음 달" @click="monthShift(1)">›</button>
        </div>

        <div class="irm-weekdays">
          <span v-for="w in weekdayLabels" :key="w" class="irm-wd">{{ w }}</span>
        </div>

        <div class="irm-grid">
          <button
            v-for="(c, idx) in calendarCells"
            :key="`${c.ymd}-${idx}`"
            type="button"
            class="irm-cell"
            :class="[
              { 'irm-cell--muted': !c.inMonth },
              { 'irm-cell--in-range': isInRange(c.ymd) },
              { 'irm-cell--from': isRangeStart(c.ymd) },
              { 'irm-cell--to': isRangeEnd(c.ymd) },
              cellWeekendClass(c.ymd),
            ]"
            @click="onDayClick(c.ymd)"
          >
            {{ c.day }}
          </button>
        </div>

        <div class="irm-actions">
          <button type="button" class="irm-btn irm-btn--ghost" @click="resetRange">초기화</button>
          <button
            type="button"
            class="irm-btn irm-btn--primary"
            :disabled="!rangeStart || !rangeEnd"
            @click="confirm"
          >
            확인
          </button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.irm-overlay {
  position: fixed;
  inset: 0;
  z-index: 80;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 1rem;
  background: rgba(15, 23, 42, 0.72);
  backdrop-filter: blur(6px);
}

.irm-panel {
  width: 100%;
  max-width: 380px;
  border-radius: 0.75rem;
  border: 1px solid rgba(148, 163, 184, 0.25);
  background: linear-gradient(165deg, #1e293b 0%, #0f172a 100%);
  box-shadow: 0 24px 48px rgba(0, 0, 0, 0.45);
  padding: 0 0 1rem;
}

.irm-head {
  display: flex;
  align-items: center;
  justify-content: center;
  position: relative;
  padding: 1rem 2.5rem 0.75rem;
}

.irm-title {
  margin: 0;
  font-size: 1.05rem;
  font-weight: 700;
  color: #f8fafc;
}

.irm-close {
  position: absolute;
  right: 0.65rem;
  top: 0.55rem;
  width: 2.25rem;
  height: 2.25rem;
  border: none;
  border-radius: 0.35rem;
  background: transparent;
  color: #e2e8f0;
  font-size: 1.5rem;
  line-height: 1;
  cursor: pointer;
}

.irm-close:hover {
  background: rgba(148, 163, 184, 0.15);
}

.irm-tabs {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 0.35rem;
  padding: 0 1rem 0.75rem;
}

.irm-tabs button {
  padding: 0.5rem 0.25rem;
  font-size: 0.78rem;
  font-weight: 600;
  color: #e2e8f0;
  background: rgba(15, 23, 42, 0.55);
  border: 1px solid rgba(148, 163, 184, 0.2);
  border-radius: 0.35rem;
  cursor: pointer;
}

.irm-tab--active {
  border-color: #facc15 !important;
  color: #facc15 !important;
  box-shadow: 0 0 0 1px rgba(250, 204, 21, 0.35);
}

.irm-range-box {
  margin: 0 1rem 0.85rem;
  padding: 0.65rem 0.85rem;
  border-radius: 0.4rem;
  background: rgba(15, 23, 42, 0.65);
  border: 1px solid rgba(148, 163, 184, 0.18);
  font-size: 0.875rem;
  font-weight: 600;
  color: #f1f5f9;
  text-align: center;
}

.irm-cal-head {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.35rem;
  flex-wrap: wrap;
  padding: 0 0.75rem 0.5rem;
}

.irm-cal-title {
  flex: 1;
  min-width: 6.5rem;
  text-align: center;
  font-size: 0.9375rem;
  font-weight: 700;
  color: #f8fafc;
}

.irm-nav {
  padding: 0.25rem 0.45rem;
  font-size: 0.85rem;
  color: #cbd5e1;
  background: rgba(30, 41, 59, 0.8);
  border: 1px solid rgba(148, 163, 184, 0.2);
  border-radius: 0.3rem;
  cursor: pointer;
}

.irm-nav:hover {
  border-color: rgba(250, 204, 21, 0.4);
  color: #facc15;
}

.irm-weekdays {
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  gap: 2px;
  padding: 0 0.75rem 0.35rem;
  text-align: center;
  font-size: 0.7rem;
  font-weight: 600;
  color: #94a3b8;
}

.irm-wd:first-child {
  color: #f87171;
}

.irm-wd:last-child {
  color: #60a5fa;
}

.irm-grid {
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  gap: 2px;
  padding: 0 0.75rem 0.75rem;
}

.irm-cell {
  aspect-ratio: 1;
  max-height: 2.5rem;
  border: none;
  border-radius: 0.3rem;
  font-size: 0.78rem;
  font-weight: 600;
  color: #e2e8f0;
  background: rgba(30, 41, 59, 0.35);
  cursor: pointer;
  position: relative;
}

.irm-cell--muted {
  opacity: 0.38;
}

.irm-cell.is-sun:not(.irm-cell--muted) {
  color: #f87171;
}

.irm-cell.is-sat:not(.irm-cell--muted) {
  color: #60a5fa;
}

.irm-cell--in-range {
  background: rgba(250, 204, 21, 0.22);
}

.irm-cell--from,
.irm-cell--to {
  box-shadow: inset 0 0 0 2px #facc15;
  color: #facc15;
}

.irm-cell:hover:not(:disabled) {
  background: rgba(250, 204, 21, 0.12);
}

.irm-actions {
  display: flex;
  gap: 0.65rem;
  padding: 0.35rem 1rem 0;
}

.irm-btn {
  flex: 1;
  padding: 0.65rem 0.75rem;
  font-size: 0.875rem;
  font-weight: 700;
  border-radius: 0.4rem;
  cursor: pointer;
  border: 1px solid transparent;
}

.irm-btn--ghost {
  background: rgba(51, 65, 85, 0.65);
  border-color: rgba(148, 163, 184, 0.25);
  color: #e2e8f0;
}

.irm-btn--ghost:hover {
  background: rgba(71, 85, 105, 0.85);
}

.irm-btn--primary {
  background: #facc15;
  color: #0f172a;
  border-color: #eab308;
}

.irm-btn--primary:hover {
  filter: brightness(1.05);
}

.irm-btn--primary:disabled {
  opacity: 0.45;
  cursor: not-allowed;
  filter: none;
}
</style>

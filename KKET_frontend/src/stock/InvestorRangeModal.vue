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

/** 로컬 기준 오늘 YYYY-MM-DD — 미래 일자 선택 불가 */
const todayYmd = computed(() => toYmd(new Date()))

const isAfterToday = (ymd) => ymd && compareYmd(ymd, todayYmd.value) > 0

const capToToday = (ymd) => {
  if (!ymd) return ymd
  return isAfterToday(ymd) ? todayYmd.value : ymd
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
  const raw = props.latestDate
  if (!raw) return
  const base = capToToday(raw)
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
  if (isAfterToday(ymd)) return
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
  const max = todayYmd.value
  let a = capToToday(rangeStart.value)
  let b = capToToday(rangeEnd.value)
  if (!a || !b) return
  let lo = compareYmd(a, b) <= 0 ? a : b
  let hi = compareYmd(a, b) <= 0 ? b : a
  if (compareYmd(lo, max) > 0) lo = max
  if (compareYmd(hi, max) > 0) hi = max
  if (compareYmd(lo, hi) > 0) hi = lo
  emit('confirm', { startDate: lo, endDate: hi })
  emit('update:modelValue', false)
}

watch(
  () => props.modelValue,
  (open) => {
    if (!open) return
    const raw = props.latestDate
    if (!raw) return
    const base = capToToday(raw)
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

const canGoNextCalendarMonth = computed(() => {
  const cy = calendarYear.value
  const cm = calendarMonth.value
  const t = todayYmd.value
  const ty = Number(t.slice(0, 4))
  const tm = Number(t.slice(5, 7))
  if (cy < ty) return true
  if (cy > ty) return false
  return cm < tm
})

const canGoNextCalendarYear = computed(() => calendarYear.value < Number(todayYmd.value.slice(0, 4)))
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
          <button type="button" class="irm-nav" aria-label="이전 해" @click="yearShift(-1)">&lt;&lt;</button>
          <button type="button" class="irm-nav" aria-label="이전 달" @click="monthShift(-1)">&lt;</button>
          <span class="irm-cal-title">{{ monthTitle }}</span>
          <button
            type="button"
            class="irm-nav"
            aria-label="다음 달"
            :disabled="!canGoNextCalendarMonth"
            @click="monthShift(1)"
          >
            &gt;
          </button>
          <button
            type="button"
            class="irm-nav"
            aria-label="다음 해"
            :disabled="!canGoNextCalendarYear"
            @click="yearShift(1)"
          >
            &gt;&gt;
          </button>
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
              { 'irm-cell--future': isAfterToday(c.ymd) },
              { 'irm-cell--in-range': isInRange(c.ymd) && !isAfterToday(c.ymd) },
              { 'irm-cell--from': isRangeStart(c.ymd) && !isAfterToday(c.ymd) },
              { 'irm-cell--to': isRangeEnd(c.ymd) && !isAfterToday(c.ymd) },
              cellWeekendClass(c.ymd),
            ]"
            :disabled="isAfterToday(c.ymd)"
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
  background: rgba(15, 23, 42, 0.35);
  backdrop-filter: blur(4px);
}

.irm-panel {
  width: 100%;
  max-width: 380px;
  border-radius: 0.75rem;
  border: 1px solid #2e2e34;
  background: #1b1b1f;
  box-shadow: 0 20px 40px rgba(15, 23, 42, 0.12);
  padding: 0 0 1rem;
}

.irm-head {
  display: flex;
  align-items: center;
  justify-content: center;
  position: relative;
  padding: 0.75rem 2.75rem;
  min-height: 2.75rem;
  box-sizing: border-box;
}

.irm-title {
  margin: 0;
  font-size: 1.05rem;
  font-weight: 700;
  color: #f4f4f5;
  line-height: 1.3;
}

.irm-close {
  position: absolute;
  right: 0.5rem;
  top: 50%;
  transform: translateY(-50%);
  display: flex;
  align-items: center;
  justify-content: center;
  width: 2.25rem;
  height: 2.25rem;
  padding: 0;
  border: none;
  border-radius: 0.35rem;
  background: transparent;
  color: #9a9aa3;
  font-size: 1.375rem;
  line-height: 0;
  cursor: pointer;
}

.irm-close:hover {
  background: #2a2a30;
  color: #f4f4f5;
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
  color: #d4d4d8;
  background: #232328;
  border: 1px solid #2e2e34;
  border-radius: 0.35rem;
  cursor: pointer;
}

.irm-tab--active {
  border-color: #2563eb !important;
  color: #93c5fd !important;
  background: #1d2a44 !important;
  box-shadow: 0 0 0 1px rgba(37, 99, 235, 0.25);
}

.irm-range-box {
  margin: 0 1rem 0.85rem;
  padding: 0.65rem 0.85rem;
  border-radius: 0.4rem;
  background: #232328;
  border: 1px solid #2e2e34;
  font-size: 0.875rem;
  font-weight: 600;
  color: #f4f4f5;
  text-align: center;
}

.irm-cal-head {
  display: grid;
  grid-template-columns: auto auto 1fr auto auto;
  align-items: center;
  gap: 0.35rem 0.4rem;
  padding: 0 0.75rem 0.5rem;
}

.irm-cal-title {
  min-width: 0;
  text-align: center;
  font-size: 0.9375rem;
  font-weight: 700;
  color: #f4f4f5;
}

.irm-nav {
  min-width: 2rem;
  padding: 0.25rem 0.35rem;
  font-size: 0.8rem;
  font-weight: 700;
  color: #b4b4bc;
  background: #1b1b1f;
  border: 1px solid #2e2e34;
  border-radius: 0.3rem;
  cursor: pointer;
}

.irm-nav:hover:not(:disabled) {
  border-color: #3b5f9e;
  color: #93c5fd;
}

.irm-nav:disabled {
  opacity: 0.38;
  cursor: not-allowed;
  color: #7c7c86;
}

.irm-weekdays {
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  gap: 2px;
  padding: 0 0.75rem 0.35rem;
  text-align: center;
  font-size: 0.7rem;
  font-weight: 600;
  color: #7c7c86;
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
  color: #d4d4d8;
  background: #232328;
  cursor: pointer;
  position: relative;
}

.irm-cell--muted {
  opacity: 0.38;
}

.irm-cell:disabled,
.irm-cell--future {
  opacity: 0.32;
  cursor: not-allowed;
  background: #2a2a30;
  color: #7c7c86;
}

.irm-cell.is-sun:not(.irm-cell--muted):not(:disabled) {
  color: #f87171;
}

.irm-cell.is-sat:not(.irm-cell--muted):not(:disabled) {
  color: #60a5fa;
}

.irm-cell--in-range {
  background: #24375c;
}

.irm-cell--from,
.irm-cell--to {
  box-shadow: inset 0 0 0 2px #2563eb;
  color: #93c5fd;
}

.irm-cell:hover:not(:disabled) {
  background: #1d2a44;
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
  background: #1b1b1f;
  border-color: #2e2e34;
  color: #b4b4bc;
}

.irm-btn--ghost:hover {
  background: #232328;
  border-color: #3f3f46;
}

.irm-btn--primary {
  background: #2563eb;
  color: #fff;
  border-color: #1d4ed8;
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

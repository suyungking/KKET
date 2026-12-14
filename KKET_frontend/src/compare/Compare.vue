<script setup>
import axios from 'axios'
import { nextTick, computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import CompareChart from './CompareChart.vue'
import { MAX_COMPARE, compareList, isCompared, removeCompare, toggleCompare } from './compareStore.js'
import {
  computeTtmNetIncome,
  equityForRoe,
  findPriorYearSameRepr,
  pickFsRows,
  pickHeadlineRow,
} from '../dart/financialMetrics.js'

const SUPPLY_DAYS = 20
const PERIODS = [
  { key: 21, label: '1개월' },
  { key: 63, label: '3개월' },
  { key: 126, label: '6개월' },
  { key: 250, label: '1년' },
]

const router = useRouter()
const period = ref(63)
/** 종목코드별 조회 결과 */
const loaded = ref({})
const error = ref('')
const loading = ref(false)

const isoDate = (d) => d.toISOString().slice(0, 10)

const fetchStock = async (stock) => {
  const start = new Date()
  start.setMonth(start.getMonth() - 16)
  const [detail, daily] = await Promise.all([
    axios.get('/api/dart/detail', { params: { corpCode: stock.corpCode } }),
    axios.get('/api/stock/daily/detail', {
      params: { stockCode: stock.stockCode, startDate: isoDate(start) },
    }),
  ])
  const byDate = new Map()
  for (const row of daily.data?.rows ?? []) {
    if (!byDate.has(row.tradeDate)) byDate.set(row.tradeDate, { close: null, qty: {} })
    const day = byDate.get(row.tradeDate)
    if (row.closePrice != null) day.close = Number(row.closePrice)
    day.qty[row.investorType] = Number(row.netBuyQty)
  }
  return { fin: pickFsRows(detail.data ?? []), byDate }
}

watch(
  () => compareList.value.map((s) => s.stockCode).join(),
  async () => {
    const missing = compareList.value.filter((s) => !loaded.value[s.stockCode])
    if (!missing.length) return
    loading.value = true
    error.value = ''
    const results = await Promise.allSettled(missing.map(fetchStock))
    results.forEach((r, i) => {
      if (r.status === 'fulfilled') loaded.value = { ...loaded.value, [missing[i].stockCode]: r.value }
      else error.value = `${missing[i].stockName} 조회에 실패했습니다.`
    })
    loading.value = false
  },
  { immediate: true }
)

const stocks = computed(() => compareList.value.filter((s) => loaded.value[s.stockCode]))

/** 모든 종목에 데이터가 있는 마지막 거래일 — 가격·수급을 같은 날짜로 비교 */
const baseDate = computed(() => {
  const lasts = stocks.value
    .map((s) => [...loaded.value[s.stockCode].byDate.keys()].sort().at(-1))
    .filter(Boolean)
  return lasts.sort()[0] ?? ''
})

const allDates = computed(() => {
  const set = new Set()
  stocks.value.forEach((s) => {
    for (const d of loaded.value[s.stockCode].byDate.keys()) if (d <= baseDate.value) set.add(d)
  })
  return [...set].sort()
})

const chartDates = computed(() => allDates.value.slice(-period.value))

/** 시작일 종가를 100 으로 환산 */
const chartSeries = computed(() =>
  stocks.value.map((s) => {
    const { byDate } = loaded.value[s.stockCode]
    const closes = chartDates.value.map((d) => byDate.get(d)?.close || null)
    const first = closes.find((v) => v != null)
    return {
      name: s.stockName,
      color: s.color,
      values: closes.map((v) => (v != null && first ? (v / first) * 100 : null)),
    }
  })
)

const growth = (cur, prev) => {
  if (cur == null || prev == null || Number(prev) === 0) return null
  return ((cur - prev) * 100) / Math.abs(prev)
}

const metricsOf = (stock, series) => {
  const { fin, byDate } = loaded.value[stock.stockCode]
  const h = pickHeadlineRow(fin)
  const prev = findPriorYearSameRepr(fin, h)
  const close = byDate.get(baseDate.value)?.close || null
  const equity = Number(equityForRoe(h)) || 0
  const ttm = h ? computeTtmNetIncome(fin, h).value : null
  const shares = Number(h?.istcTotqy) || 0

  const recent = allDates.value.slice(-SUPPLY_DAYS)
  const amount = (investor) => {
    let sum = null
    for (const d of recent) {
      const day = byDate.get(d)
      if (day?.qty[investor] != null && day.close) sum = (sum ?? 0) + day.qty[investor] * day.close
    }
    return sum
  }

  const income = (row) => row?.netIncomeParent ?? row?.netIncomeTotal ?? null
  const net = income(h)
  const prevNet = income(prev)
  let netGrowth = growth(net, prevNet)
  let netGrowthText = null
  if (net != null && prevNet != null && prevNet <= 0) {
    netGrowth = null
    netGrowthText = net > 0 ? '흑자전환' : '적자 지속'
  }

  const last = [...(series?.values ?? [])].reverse().find((v) => v != null)
  return {
    close,
    per: close && shares && ttm ? (close * shares) / ttm : null,
    pbr: close && shares && equity > 0 ? (close * shares) / equity : null,
    roe: equity > 0 && ttm != null ? (ttm * 100) / equity : null,
    debtRatio: equity > 0 && h.totalLiabilities != null ? (h.totalLiabilities * 100) / equity : null,
    revenueGrowth: growth(h?.revenue, prev?.revenue),
    netGrowth,
    netGrowthText,
    priceChange: last == null ? null : last - 100,
    foreignAmt: amount('외국인'),
    pensionAmt: amount('연기금등'),
  }
}

const fixed = (v, d = 2) => (v == null ? '—' : Number(v).toFixed(d))
const percent = (v) => (v == null ? '—' : `${v.toFixed(1)}%`)
const signed = (v) => (v == null ? '—' : `${v > 0 ? '+' : ''}${v.toFixed(1)}%`)
const won = (v) => (v == null ? '—' : `${v.toLocaleString('ko-KR')}원`)
const amountText = (v) => {
  if (v == null) return '—'
  const eok = v / 1e8
  const abs = Math.abs(eok)
  const sign = v > 0 ? '+' : v < 0 ? '-' : ''
  if (abs >= 10000) return `${sign}${(abs / 10000).toFixed(2)}조`
  return `${sign}${abs.toLocaleString('ko-KR', { maximumFractionDigits: abs < 10 ? 1 : 0 })}억`
}

/** best: 'low' | 'high'. ok: 최고 후보가 될 수 있는 값 (적자 PER 등 제외) */
const ROWS = computed(() => [
  { key: 'close', label: '종가', hint: '기준일', format: won },
  { key: 'per', label: 'PER', hint: '주가수익비율', format: fixed, best: 'low', ok: (v) => v > 0 },
  { key: 'pbr', label: 'PBR', hint: '주가순자산비율', format: fixed, best: 'low', ok: (v) => v > 0 },
  { key: 'roe', label: 'ROE', hint: '자기자본이익률', format: percent, best: 'high' },
  { key: 'debtRatio', label: '부채비율', hint: '부채 ÷ 자본', format: percent, best: 'low' },
  { key: 'revenueGrowth', label: '매출성장률', hint: '전년 같은 분기 대비', format: signed, best: 'high' },
  { key: 'netGrowth', label: '순이익성장률', hint: '전년 같은 분기 대비', format: signed, best: 'high' },
  {
    key: 'priceChange',
    label: '주가 등락',
    hint: `최근 ${PERIODS.find((p) => p.key === period.value).label}`,
    format: signed,
    best: 'high',
  },
  { key: 'foreignAmt', label: '외국인 순매수', hint: `${SUPPLY_DAYS}일 · 추정 금액`, format: amountText, best: 'high', ok: (v) => v > 0 },
  { key: 'pensionAmt', label: '연기금 순매수', hint: `${SUPPLY_DAYS}일 · 추정 금액`, format: amountText, best: 'high', ok: (v) => v > 0 },
])

const columns = computed(() =>
  stocks.value.map((s, i) => ({ stock: s, m: metricsOf(s, chartSeries.value[i]) }))
)

/** 행마다 종목별 순위 (비교 대상이 2개 이상일 때만). 같은 값은 같은 순위 */
const rankOf = computed(() => {
  const out = {}
  for (const row of ROWS.value) {
    if (!row.best || columns.value.length < 2) continue
    const candidates = columns.value
      .map((c) => ({ code: c.stock.stockCode, v: c.m[row.key] }))
      .filter((c) => c.v != null && (!row.ok || row.ok(c.v)))
    out[row.key] = Object.fromEntries(
      candidates.map((c) => {
        const ahead = candidates.filter((o) => (row.best === 'low' ? o.v < c.v : o.v > c.v)).length
        return [c.code, ahead + 1]
      }),
    )
  }
  return out
})

const rankFor = (key, code) => rankOf.value[key]?.[code]

/** 마우스를 올렸을 때: 2개 비교는 앞선 쪽만 "비교 우위", 3개부터는 순위 */
const tipFor = (key, code) => {
  const rank = rankFor(key, code)
  if (!rank) return null
  if (columns.value.length >= 3) return `${rank}위`
  return rank === 1 ? '비교 우위' : null
}

/* ---- 종목 추가 검색 ---- */
const keyword = ref('')
const found = ref([])
const searched = ref(false)
let searchSeq = 0
const active = ref(-1)
const resultsEl = ref(null)

/** 이미 담은 종목은 건너뛰고 고를 수 있는 위치 */
const selectable = () => found.value.map((s, i) => (isCompared(s.stockCode) ? -1 : i)).filter((i) => i >= 0)

watch(active, () =>
  nextTick(() => resultsEl.value?.querySelector('.is-active')?.scrollIntoView({ block: 'nearest' })),
)

watch(keyword, async (value) => {
  const q = value.trim()
  const seq = ++searchSeq
  searched.value = false
  active.value = -1
  if (!q) {
    found.value = []
    return
  }
  try {
    const res = await axios.get('/api/dart/companies', { params: { searchValue: q, size: 50 } })
    if (seq !== searchSeq) return
    const lower = q.toLowerCase()
    // 이름이 검색어로 시작하는 종목을 먼저, 그다음 짧은 이름 순
    const rank = (s) => (s.stockName?.toLowerCase().startsWith(lower) ? 0 : 1)
    found.value = [...(res.data.list ?? [])]
      .sort((a, b) => rank(a) - rank(b) || a.stockName.length - b.stockName.length)
      .slice(0, 30)
    searched.value = true
    active.value = selectable()[0] ?? -1
  } catch {
    if (seq === searchSeq) found.value = []
  }
})

const add = (item) => {
  if (!isCompared(item.stockCode)) toggleCompare(item)
  keyword.value = ''
}

/** ↑↓ 로 고르고 Enter 로 추가, Esc 로 닫기 */
const onSearchKey = (e) => {
  if (e.isComposing) return // 한글 조합 중 키는 조합이 끝난 뒤 다시 들어옴
  if (e.key === 'Escape') {
    keyword.value = ''
    return
  }
  if (!['ArrowDown', 'ArrowUp', 'Enter'].includes(e.key)) return
  e.preventDefault()
  if (!searched.value) return // 목록이 지금 입력과 맞을 때만
  if (e.key === 'Enter') {
    if (active.value >= 0) add(found.value[active.value])
    return
  }
  const list = selectable()
  if (!list.length) return
  const at = list.indexOf(active.value)
  const step = e.key === 'ArrowDown' ? 1 : -1
  active.value = list[(at + step + list.length) % list.length]
}

const goDetail = (s) => router.push({ path: `/dart/${s.corpCode}`, query: { stockName: s.stockName } })
</script>

<template>
  <section class="cmp-page">
    <div class="cmp-inner">
      <header class="cmp-hero">
        <h1>종목 비교</h1>
        <p>최대 {{ MAX_COMPARE }}개 종목을 한눈에 비교해 보세요.</p>
      </header>

      <div class="cmp-picker">
        <span v-for="s in compareList" :key="s.stockCode" class="cmp-chip">
          <i :style="{ background: s.color }" />{{ s.stockName }}
          <button type="button" :aria-label="`${s.stockName} 빼기`" @click="removeCompare(s.stockCode)">×</button>
        </span>
        <div v-if="compareList.length < MAX_COMPARE" class="cmp-search">
          <input :value="keyword" @input="keyword = $event.target.value" type="search" autocomplete="off" placeholder="종목명으로 추가" aria-label="비교할 종목 검색" @keydown="onSearchKey" />
          <ul v-if="found.length || searched" ref="resultsEl" class="cmp-results">
            <li v-for="(item, i) in found" :key="item.stockCode">
              <button
                type="button"
                :class="{ 'is-active': active === i }"
                :disabled="isCompared(item.stockCode)"
                @mouseenter="!isCompared(item.stockCode) && (active = i)"
                @click="add(item)"
              >
                {{ item.stockName }} <small>{{ item.stockCode }}</small>
              </button>
            </li>
            <li v-if="!found.length" class="cmp-results__empty">검색 결과가 없습니다.</li>
          </ul>
        </div>
      </div>

      <p v-if="error" class="cmp-error">{{ error }}</p>
      <p v-if="loading" class="cmp-empty">불러오는 중입니다.</p>
      <p v-if="!compareList.length" class="cmp-empty">
        위에서 종목을 검색하거나, <RouterLink to="/dart">재무 화면</RouterLink>의 목록에서 체크해 담아 주세요.
      </p>

      <template v-if="columns.length">
        <div class="cmp-card">
          <div class="cmp-card__head">
            <h2>항목 비교</h2>
            <span>{{ baseDate || '—' }} 기준</span>
          </div>
          <div class="cmp-table-wrap">
            <table class="cmp-table">
              <thead>
                <tr>
                  <th scope="col">항목</th>
                  <th v-for="c in columns" :key="c.stock.stockCode" scope="col">
                    <button type="button" class="cmp-name" @click="goDetail(c.stock)">
                      <i :style="{ background: c.stock.color }" />{{ c.stock.stockName }}
                    </button>
                  </th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in ROWS" :key="row.key">
                  <th scope="row">
                    {{ row.label
                    }}<span v-if="row.best" class="cmp-dir" :title="row.best === 'low' ? '낮을수록 유리' : '높을수록 유리'">
                      {{ row.best === 'low' ? '↓' : '↑' }}
                    </span>
                    <small v-if="row.hint">{{ row.hint }}</small>
                  </th>
                  <td
                    v-for="c in columns"
                    :key="c.stock.stockCode"
                    :class="{ 'cmp-best': rankFor(row.key, c.stock.stockCode) === 1 }"
                  >
                    <span
                      class="cmp-value"
                      :data-tip="tipFor(row.key, c.stock.stockCode)"
                    >
                      {{ row.key === 'netGrowth' && c.m.netGrowthText ? c.m.netGrowthText : row.format(c.m[row.key]) }}
                    </span>
                    <span v-if="tipFor(row.key, c.stock.stockCode)" class="cmp-sr">
                      ({{ tipFor(row.key, c.stock.stockCode) }})
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <div class="cmp-card">
          <div class="cmp-card__head">
            <h2>주가 흐름</h2>
            <div class="seg" role="tablist" aria-label="기간">
              <button
                v-for="p in PERIODS"
                :key="p.key"
                type="button"
                role="tab"
                :aria-selected="period === p.key"
                :class="{ 'seg--on': period === p.key }"
                @click="period = p.key"
              >
                {{ p.label }}
              </button>
            </div>
          </div>
          <CompareChart :dates="chartDates" :series="chartSeries" />
        </div>
      </template>
    </div>
  </section>
</template>

<style scoped>
.cmp-inner {
  max-width: 1080px;
  margin: 0 auto;
  padding: 2rem 1.25rem 3rem;
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.cmp-hero h1 {
  margin: 0 0 0.35rem;
  font-size: 1.75rem;
  color: #f4f4f5;
}

.cmp-hero p,
.cmp-empty {
  margin: 0;
  color: #9a9aa3;
  font-size: 0.875rem;
}

.cmp-empty a {
  color: #60a5fa;
}

.cmp-error {
  margin: 0;
  color: #f87171;
  font-size: 0.875rem;
}

.cmp-picker {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.6rem;
}

.cmp-chip {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  padding: 0.4rem 0.6rem 0.4rem 0.8rem;
  border: 1px solid #3f3f46;
  border-radius: 9999px;
  background: #232328;
  font-size: 0.875rem;
  color: #f4f4f5;
}

.cmp-chip i,
.cmp-name i {
  width: 9px;
  height: 9px;
  border-radius: 2px;
}

.cmp-chip button {
  border: 0;
  background: none;
  color: #9a9aa3;
  font-size: 1rem;
  line-height: 1;
  cursor: pointer;
}

.cmp-search {
  position: relative;
}

.cmp-search input {
  width: 14rem;
  padding: 0.5rem 0.75rem;
  border: 1px solid #3f3f46;
  border-radius: 8px;
  background: #1b1b1f;
  color: #f4f4f5;
  font-size: 0.875rem;
}

.cmp-results {
  position: absolute;
  top: calc(100% + 4px);
  left: 0;
  z-index: 20;
  width: 100%;
  max-height: 300px;
  overflow-y: auto;
  margin: 0;
  padding: 0.3rem;
  list-style: none;
  background: #232328;
  border: 1px solid #3f3f46;
  border-radius: 8px;
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.5);
}

.cmp-results button {
  width: 100%;
  padding: 0.4rem 0.5rem;
  border: 0;
  border-radius: 6px;
  background: none;
  text-align: left;
  color: #f4f4f5;
  cursor: pointer;
}

.cmp-results button.is-active {
  background: #34343c;
}

.cmp-results button:disabled {
  color: #71717a;
  cursor: default;
}

.cmp-results small,
.cmp-results__empty {
  color: #9a9aa3;
  font-size: 0.75rem;
}

.cmp-results__empty {
  padding: 0.4rem 0.5rem;
}

.cmp-card {
  background: #1b1b1f;
  border: 1px solid #2e2e34;
  border-radius: 1rem;
  padding: 1.1rem 1.25rem;
}

.cmp-card__head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  margin-bottom: 0.75rem;
}

.cmp-card__head h2 {
  margin: 0;
  font-size: 1rem;
  color: #f4f4f5;
}

.cmp-card__head h2 small,
.cmp-card__head > span {
  font-size: 0.75rem;
  font-weight: 500;
  color: #9a9aa3;
}

.cmp-table-wrap {
  overflow-x: auto;
}

.cmp-table {
  width: 100%;
  min-width: 520px;
  border-collapse: collapse;
  table-layout: fixed;
  font-variant-numeric: tabular-nums;
}

.cmp-table th,
.cmp-table td {
  padding: 0.7rem 0.75rem;
  border-bottom: 1px solid #2e2e34;
  text-align: right;
}

.cmp-table th:first-child {
  width: 11rem;
  text-align: left;
}

.cmp-table tbody th {
  font-size: 0.875rem;
  font-weight: 600;
  color: #e4e4e7;
}

.cmp-table tbody th small {
  display: block;
  margin-top: 0.15rem;
  font-size: 0.6875rem;
  font-weight: 400;
  letter-spacing: 0.02em;
  color: #71717a;
}

.cmp-table td {
  font-size: 0.9375rem;
  color: #c4c4cc;
}

.cmp-table td.cmp-best {
  color: #fff;
  font-weight: 700;
}

/* 가장 유리한 값은 가는 금색 밑줄로만 표시 */
.cmp-best .cmp-value {
  display: inline-block;
  padding-bottom: 3px;
  border-bottom: 2px solid #d4af6a;
}

.cmp-value[data-tip] {
  position: relative;
  display: inline-block;
  cursor: help;
}

/* 값에 마우스를 올리면 설명 */
.cmp-value[data-tip]::after {
  content: attr(data-tip);
  position: absolute;
  right: 0;
  bottom: calc(100% + 6px);
  z-index: 10;
  padding: 0.35rem 0.6rem;
  border: 1px solid #3f3f46;
  border-radius: 6px;
  background: #2a2a30;
  font-size: 0.75rem;
  font-weight: 500;
  color: #f4f4f5;
  white-space: nowrap;
  pointer-events: none;
  visibility: hidden;
}

.cmp-value[data-tip]:hover::after {
  visibility: visible;
}

.cmp-sr {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
}

.cmp-dir {
  margin-left: 0.3rem;
  font-size: 0.75rem;
  font-weight: 500;
  color: #d4af6a;
  cursor: help;
}

.cmp-name {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  border: 0;
  background: none;
  font-size: 0.9375rem;
  font-weight: 700;
  color: #f4f4f5;
  cursor: pointer;
}

.seg {
  display: inline-flex;
  gap: 2px;
  padding: 3px;
  background: #232328;
  border-radius: 8px;
}

.seg button {
  padding: 0.3rem 0.7rem;
  border: 0;
  border-radius: 6px;
  background: none;
  font-size: 0.75rem;
  color: #9a9aa3;
  cursor: pointer;
}

.seg button.seg--on {
  background: #2563eb;
  color: #fff;
}
</style>

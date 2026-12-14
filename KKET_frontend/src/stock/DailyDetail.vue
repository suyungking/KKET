<script setup>
import axios from 'axios'
import { computed, nextTick, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import DailyDetailCandleChart from './DailyDetailCandleChart.vue'
import InvestorRangeModal from './InvestorRangeModal.vue'
import InvestorFlowChart from './InvestorFlowChart.vue'

const route = useRoute()
const router = useRouter()

const stockCode = computed(() => route.params.stockCode)
const detail = ref({
  stockCode: '',
  stockName: '',
  market: '',
  corpCode: '',
  latestTradeDate: '',
  startDate: '',
  endDate: '',
  rows: []
})
/** 일봉 차트 전용 (넓은 구간 + 팬 시 앞쪽 병합). 투자자 표와 독립 */
const candleRows = ref([])
/** 투자자별 표 전용 — 드롭다운·직접설정 기간만 반영 */
const investorRows = ref([])
const loading = ref(false)
const loadingInvestor = ref(false)
const loadingOlder = ref(false)
const error = ref('')
const presetKey = ref('1m')
const investorRangeSummary = ref('')
const rangeModalOpen = ref(false)

/** 연기금등 기간 합계 (직접설정) */
const pensionRangeModalOpen = ref(false)
const pensionRangeSummary = ref('')
const pensionNetQty = ref(null)
const loadingPension = ref(false)
const pensionError = ref('')

/** 일봉 최초 로드 시 최신일 기준 개월 수 (투자자 1·3·6개월과 무관) */
const CHART_INITIAL_MONTHS = 36
const PENSION_INVESTOR_TYPE = '연기금등'

const periodOptions = [
  { key: '1w', label: '1주', days: 7 },
  { key: '1m', label: '1개월', months: 1 },
  { key: '3m', label: '3개월', months: 3 },
  { key: '6m', label: '6개월', months: 6 },
]
/** 차트에 과거 구간을 앞에 붙였을 때만 'prepend', 그 외 'replace' */
const candleExtendMode = ref('replace')
const pastExhausted = ref(false)

const displayStockName = computed(() => {
  return route.query.stockName || detail.value.stockName || ''
})

const headerStockCode = computed(() => {
  const sc = stockCode.value
  if (sc == null || sc === '') return ''
  const t = String(sc).trim()
  if (/^\d+$/.test(t) && t.length > 0 && t.length < 6) return t.padStart(6, '0')
  return t
})

const headerMarketLabel = computed(() => {
  const m = detail.value.market
  if (m == null || String(m).trim() === '') return ''
  const u = String(m).trim().toUpperCase()
  if (u === 'KOSPI') return '코스피'
  if (u === 'KOSDAQ') return '코스닥'
  if (u === 'KONEX') return '코넥스'
  return String(m).trim()
})

/** TB_STOCK.corp_code — DART 상세 경로에 사용 */
const dartCorpCode = computed(() => {
  const c = detail.value.corpCode
  if (c == null) return ''
  const t = String(c).trim()
  return t
})

const goToDartDetail = () => {
  const code = dartCorpCode.value
  if (!code) return
  const name = displayStockName.value
  router.push({
    path: `/dart/${code}`,
    query: name ? { stockName: name } : {}
  })
}

const preferredInvestorTypeOrder = [
  '외국인',
  '기관계',
  '개인',
  '금융투자',
  '투신',
  '보험',
  '은행',
  '기타금융',
  '연기금등',
  '사모펀드',
  '기타법인',
]

const excludedInvestorTypes = new Set(['기타', '기타 단체'])

const investorTypeColumns = computed(() => {
  const fromData = new Set(
    (investorRows.value || [])
      .map((row) => row.investorType)
      .filter((t) => t && !excludedInvestorTypes.has(t))
  )

  // 2) 요구한 11개 타입은 데이터 유무와 관계없이 항상 포함
  const all = new Set(preferredInvestorTypeOrder)
  for (const t of fromData) {
    all.add(t)
  }

  const columns = Array.from(all)
  const orderIndex = new Map(preferredInvestorTypeOrder.map((name, idx) => [name, idx]))

  return columns.sort((a, b) => {
    const ai = orderIndex.has(a) ? orderIndex.get(a) : Number.MAX_SAFE_INTEGER
    const bi = orderIndex.has(b) ? orderIndex.get(b) : Number.MAX_SAFE_INTEGER
    if (ai !== bi) return ai - bi
    return String(a).localeCompare(String(b), 'ko-KR')
  })
})

const groupRowsByDate = (rawRows) => {
  const grouped = new Map()

  for (const row of rawRows || []) {
    if (!grouped.has(row.tradeDate)) {
      grouped.set(row.tradeDate, {
        tradeDate: row.tradeDate,
        closePrice: row.closePrice ?? null,
        highPrice: row.highPrice ?? null,
        lowPrice: row.lowPrice ?? null,
        openPrice: row.openPrice ?? null,
        volume: row.volume ?? null,
        tradeValue: row.tradeValue ?? null,
        values: {}
      })
    }

    const current = grouped.get(row.tradeDate)

    // 동일 일자에 여러 investorType row가 있어도 가격은 동일하다고 가정하고,
    // null인 경우에만 새 값으로 채운다.
    if (current.closePrice == null && row.closePrice != null) {
      current.closePrice = row.closePrice
    }
    if (current.highPrice == null && row.highPrice != null) {
      current.highPrice = row.highPrice
    }
    if (current.lowPrice == null && row.lowPrice != null) {
      current.lowPrice = row.lowPrice
    }

    current.values[row.investorType] = row.netBuyQty
  }

  return Array.from(grouped.values())
}

const groupedRows = computed(() => groupRowsByDate(investorRows.value))

/** 최신 일자가 위로 */
const groupedRowsDisplay = computed(() =>
  [...groupedRows.value].sort((a, b) => String(b.tradeDate).localeCompare(String(a.tradeDate)))
)

/** 차트용: 과거→최신. 시가가 없는 과거 데이터는 전일 종가로 대신하고 openEstimated 표시 */
const candleChartPoints = computed(() => {
  const rows = [...groupRowsByDate(candleRows.value)].sort((a, b) =>
    String(a.tradeDate).localeCompare(String(b.tradeDate))
  )
  const out = []
  for (let i = 0; i < rows.length; i++) {
    const r = rows[i]
    const h = Number(r.highPrice)
    const l = Number(r.lowPrice)
    const c = Number(r.closePrice)
    if (![h, l, c].every(Number.isFinite)) continue
    const prevC = i > 0 ? Number(rows[i - 1].closePrice) : c
    const openEstimated = r.openPrice == null
    const o = openEstimated ? (Number.isFinite(prevC) ? prevC : c) : Number(r.openPrice)
    const t = new Date(`${r.tradeDate}T12:00:00`).getTime()
    out.push({
      x: t,
      o,
      h,
      l,
      c,
      openEstimated,
      prevClose: i > 0 && Number.isFinite(prevC) ? prevC : null,
      volume: r.volume == null ? null : Number(r.volume),
      tradeValue: r.tradeValue == null ? null : Number(r.tradeValue),
    })
  }
  return out
})

const headerLatestClose = computed(() => {
  const pts = candleChartPoints.value
  if (!pts.length) return null
  const c = pts[pts.length - 1]?.c
  return Number.isFinite(Number(c)) ? Number(c) : null
})

const headerPrevClose = computed(() => {
  const pts = candleChartPoints.value
  if (pts.length < 2) return null
  const c = pts[pts.length - 2]?.c
  return Number.isFinite(Number(c)) ? Number(c) : null
})

/** 전일 종가 대비 등락률(%) — 일봉 시계열 기준 */
const headerPriceDodPercent = computed(() => {
  const cur = headerLatestClose.value
  const prev = headerPrevClose.value
  if (cur == null || prev == null || prev === 0) return null
  return ((cur - prev) / prev) * 100
})

const formatHeaderWon = (n) => {
  if (n == null || !Number.isFinite(Number(n))) return '—'
  return `₩${Number(n).toLocaleString('ko-KR')}`
}

const formatDeltaPercent = (v) => {
  if (v == null || Number.isNaN(Number(v))) return ''
  const sign = Number(v) >= 0 ? '▲' : '▼'
  return `${sign} ${Math.abs(Number(v)).toFixed(1)}%`
}

/** 종가 등락(라이트): 상승 빨강 · 하락 파랑 */
const priceDeltaClass = (v) => {
  if (v == null || Number.isNaN(Number(v))) return 'delta-price--muted'
  return Number(v) >= 0 ? 'delta-price--up' : 'delta-price--down'
}

const selectPresetValue = computed(() =>
  investorRangeSummary.value ? '_custom_applied_' : presetKey.value
)

const formatNumber = (value) => {
  if (value === null || value === undefined) return '-'
  return Number(value).toLocaleString('ko-KR')
}

const getSignClass = (value) => {
  if (value === null || value === undefined) return 'zero'
  const num = Number(value)
  if (Number.isNaN(num) || num === 0) return 'zero'
  return num < 0 ? 'negative' : 'positive'
}

/** 연기금 합계 표시: +1,234 / -235 / 0 */
const formatSignedQty = (value) => {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '—'
  const num = Number(value)
  if (num === 0) return '0'
  const abs = Math.abs(num).toLocaleString('ko-KR')
  return num > 0 ? `+${abs}` : `-${abs}`
}

const toDate = (value) => {
  if (!value) return null
  return new Date(`${value}T00:00:00`)
}

const toDateString = (date) => {
  if (!(date instanceof Date) || Number.isNaN(date.getTime())) return ''
  const year = date.getFullYear()
  const month = `${date.getMonth() + 1}`.padStart(2, '0')
  const day = `${date.getDate()}`.padStart(2, '0')
  return `${year}-${month}-${day}`
}

const buildStartDate = (baseDate, months) => {
  const date = toDate(baseDate)
  if (!date) return ''
  date.setMonth(date.getMonth() - months)
  return toDateString(date)
}

const subtractCalendarDays = (dateStr, days) => {
  const date = toDate(dateStr)
  if (!date) return ''
  date.setDate(date.getDate() - days)
  return toDateString(date)
}

const rowKey = (row) => `${row.tradeDate}\0${row.investorType ?? ''}`

const mergeDetailRows = (existing, incoming) => {
  const map = new Map()
  for (const r of existing || []) {
    map.set(rowKey(r), r)
  }
  for (const r of incoming || []) {
    map.set(rowKey(r), r)
  }
  return Array.from(map.values())
}

const applyDetailMeta = (data) => {
  detail.value = {
    ...detail.value,
    ...data,
    rows: []
  }
}

const clearPage = () => {
  candleRows.value = []
  investorRows.value = []
  pensionRangeSummary.value = ''
  pensionNetQty.value = null
  pensionError.value = ''
  applyDetailMeta({
    stockCode: stockCode.value,
    stockName: '',
    market: '',
    corpCode: '',
    latestTradeDate: '',
    startDate: '',
    endDate: '',
    rows: []
  })
}

/** 종목 진입: 메타+투자자(1개월) 후 일봉(넓은 구간) 별도 로드 */
const loadStockPage = async () => {
  loading.value = true
  error.value = ''
  candleExtendMode.value = 'replace'
  pastExhausted.value = false
  presetKey.value = '1m'
  investorRangeSummary.value = ''
  pensionRangeSummary.value = ''
  pensionNetQty.value = null
  pensionError.value = ''

  try {
    const { data } = await axios.get('/api/stock/daily/detail', {
      params: { stockCode: stockCode.value }
    })

    applyDetailMeta(data)
    investorRows.value = data.rows || []

    const latest = data.latestTradeDate || data.endDate
    if (!latest) {
      candleRows.value = []
      return
    }

    const chartStart = buildStartDate(latest, CHART_INITIAL_MONTHS)
    const { data: chartData } = await axios.get('/api/stock/daily/detail', {
      params: {
        stockCode: stockCode.value,
        startDate: chartStart,
        endDate: latest
      }
    })
    candleRows.value = chartData.rows || []
  } catch (err) {
    error.value = err.message || '일별 수급 상세 조회 실패'
    clearPage()
  } finally {
    loading.value = false
  }
}

let investorRequestSeq = 0

/** 투자자 그래프·표 기간 변경 (일봉 데이터는 그대로) */
const fetchInvestorRange = async (startDate, endDate) => {
  if (!stockCode.value || !startDate || !endDate) return

  const seq = ++investorRequestSeq
  loadingInvestor.value = true
  error.value = ''
  try {
    const { data } = await axios.get('/api/stock/daily/detail', {
      params: {
        stockCode: stockCode.value,
        startDate,
        endDate
      }
    })
    if (seq === investorRequestSeq) investorRows.value = data.rows || []
  } catch (err) {
    if (seq === investorRequestSeq) error.value = err.message || '투자자 수급 조회 실패'
  } finally {
    if (seq === investorRequestSeq) loadingInvestor.value = false
  }
}

const applyInvestorPreset = async ({ months, days }) => {
  const baseDate = detail.value.latestTradeDate || detail.value.endDate
  if (!baseDate) return

  const endDate = baseDate
  // 1주는 기준일 포함 7일, 나머지는 개월 단위
  const startDate = days ? subtractCalendarDays(baseDate, days - 1) : buildStartDate(baseDate, months)
  await fetchInvestorRange(startDate, endDate)
}

const selectPreset = (key) => {
  const opt = periodOptions.find((o) => o.key === key)
  if (!opt) return
  presetKey.value = key
  investorRangeSummary.value = ''
  applyInvestorPreset(opt)
}

const onPresetSelectChange = (e) => {
  const el = e.target
  const k = el instanceof HTMLSelectElement ? el.value : ''
  if (k === '_custom_applied_') return
  if (k === 'custom') {
    rangeModalOpen.value = true
    nextTick(() => {
      if (el instanceof HTMLSelectElement) {
        el.value = selectPresetValue.value
      }
    })
    return
  }
  selectPreset(k)
}

const onInvestorRangeConfirm = async ({ startDate, endDate }) => {
  error.value = ''
  investorRangeSummary.value = `${startDate.replace(/-/g, '/')} ~ ${endDate.replace(/-/g, '/')}`
  await fetchInvestorRange(startDate, endDate)
}

/** 연기금등 순매수량 기간 합계 */
const fetchPensionNetQty = async (startDate, endDate) => {
  if (!stockCode.value || !startDate || !endDate) return

  loadingPension.value = true
  pensionError.value = ''
  try {
    const { data } = await axios.get('/api/stock/daily/detail', {
      params: {
        stockCode: stockCode.value,
        startDate,
        endDate
      }
    })
    const rows = data.rows || []
    let sum = 0
    let has = false
    for (const row of rows) {
      if (row.investorType !== PENSION_INVESTOR_TYPE) continue
      const n = Number(row.netBuyQty)
      if (!Number.isFinite(n)) continue
      sum += n
      has = true
    }
    pensionNetQty.value = has ? sum : 0
  } catch (err) {
    pensionError.value = err.message || '연기금 수급 조회 실패'
    pensionNetQty.value = null
  } finally {
    loadingPension.value = false
  }
}

const onPensionRangeConfirm = async ({ startDate, endDate }) => {
  pensionRangeSummary.value = `${startDate.replace(/-/g, '/')} ~ ${endDate.replace(/-/g, '/')}`
  await fetchPensionNetQty(startDate, endDate)
}

/** 차트 팬으로 과거 끝에 가까우면: candleRows 앞에만 병합 */
const fetchOlderForChart = async () => {
  if (loadingOlder.value || pastExhausted.value || !stockCode.value) return

  const grouped = [...groupRowsByDate(candleRows.value)].sort((a, b) =>
    String(a.tradeDate).localeCompare(String(b.tradeDate))
  )
  const oldest = grouped[0]?.tradeDate
  if (!oldest) return

  const chunkEnd = subtractCalendarDays(oldest, 1)
  if (!chunkEnd) return

  const chunkStart = buildStartDate(chunkEnd, 1)
  if (!chunkStart || chunkStart > chunkEnd) {
    pastExhausted.value = true
    return
  }

  loadingOlder.value = true
  try {
    const { data } = await axios.get('/api/stock/daily/detail', {
      params: {
        stockCode: stockCode.value,
        startDate: chunkStart,
        endDate: chunkEnd
      }
    })

    const incoming = data.rows || []
    if (incoming.length === 0) {
      pastExhausted.value = true
      return
    }

    const beforeKeys = new Set((candleRows.value || []).map(rowKey))
    const merged = mergeDetailRows(candleRows.value, incoming)
    const added = incoming.filter((r) => !beforeKeys.has(rowKey(r)))
    if (added.length === 0) {
      pastExhausted.value = true
      return
    }

    candleExtendMode.value = 'prepend'
    candleRows.value = merged
  } catch {
    /* 차트 보조 — 무시 */
  } finally {
    loadingOlder.value = false
    await nextTick()
    await nextTick()
    candleExtendMode.value = 'replace'
  }
}

watch(
  stockCode,
  () => loadStockPage(),
  { immediate: true }
)


</script>

<template>
  <section class="daily-detail daily-detail--light">
    <div class="daily-detail__inner">

    <header class="card card--header">
      <div class="header-main">
        <div class="header-title-stack">
          <h1 class="page-title">{{ displayStockName || '일별 수급 상세' }}</h1>
          <p v-if="headerStockCode" class="header-market-line">
            <template v-if="headerMarketLabel">{{ headerMarketLabel }} </template>
            <span class="header-market-line__code">{{ headerStockCode }}</span>
          </p>
          <button
            v-if="dartCorpCode && !error"
            type="button"
            class="btn-dart-link"
            aria-label="DART 공시·재무 기업정보로 이동"
            @click="goToDartDetail"
          >
            기업정보
          </button>
        </div>
      </div>
      <div class="header-aside">
        <div v-if="!error && headerLatestClose != null" class="header-price-block">
          <p class="header-price">
            <span class="header-price__won">{{ formatHeaderWon(headerLatestClose) }}</span>
            <span
              v-if="headerPriceDodPercent != null && !Number.isNaN(headerPriceDodPercent)"
              class="header-price__delta"
              :class="priceDeltaClass(headerPriceDodPercent)"
            >
              {{ formatDeltaPercent(headerPriceDodPercent) }}
            </span>
          </p>
        </div>
      </div>
    </header>

    <p v-if="error" class="error">{{ error }}</p>

    <InvestorRangeModal
      v-model="rangeModalOpen"
      :latest-date="detail.latestTradeDate || detail.endDate || ''"
      @confirm="onInvestorRangeConfirm"
    />
    <InvestorRangeModal
      v-model="pensionRangeModalOpen"
      :latest-date="detail.latestTradeDate || detail.endDate || ''"
      @confirm="onPensionRangeConfirm"
    />

    <DailyDetailCandleChart
      v-if="!error"
      :points="candleChartPoints"
      :extend-mode="candleExtendMode"
      :has-more-past="!pastExhausted"
      :loading-older="loadingOlder"
      @need-older="fetchOlderForChart"
    />

    <InvestorFlowChart
      v-if="!error"
      :rows="investorRows"
      :period-options="periodOptions"
      :active-period="investorRangeSummary ? '' : presetKey"
      :custom-summary="investorRangeSummary"
      :loading="loading || loadingInvestor"
      @select-period="selectPreset"
      @custom="rangeModalOpen = true"
    />

    <div v-if="!error" class="table-card">
      <div class="investor-toolbar">
        <span class="investor-toolbar__title">투자자별 수급</span>
        <div class="investor-toolbar__controls">
          <div class="period-select-wrap">
            <select
              class="period-select"
              aria-label="투자자별 조회 기간"
              :value="selectPresetValue"
              @change="onPresetSelectChange"
            >
              <option
                v-if="investorRangeSummary"
                value="_custom_applied_"
                disabled
              >
                직접설정 · {{ investorRangeSummary }}
              </option>
              <option v-for="p in periodOptions" :key="p.key" :value="p.key">
                {{ p.label }}
              </option>
              <option value="custom">직접설정</option>
            </select>
          </div>
        </div>
      </div>
      <div
        v-if="(loading || loadingInvestor) && groupedRowsDisplay.length === 0"
        class="loading-inline"
      >
        데이터를 불러오는 중입니다.
      </div>
      <div
        v-else
        class="table-wrap"
        :class="{
          'table-wrap--loading':
            (loading || loadingInvestor) && groupedRowsDisplay.length > 0,
        }"
      >
      <table>
        <thead>
          <tr>
            <th class="th-date">일자</th>
            <th v-for="investorType in investorTypeColumns" :key="investorType">
              {{ investorType }}
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in groupedRowsDisplay" :key="row.tradeDate">
            <td class="td-date">{{ row.tradeDate }}</td>
            <td
              v-for="investorType in investorTypeColumns"
              :key="`${row.tradeDate}-${investorType}`"
              :class="getSignClass(row.values[investorType])"
            >
              {{ formatNumber(row.values[investorType]) }}
            </td>
          </tr>
          <tr v-if="groupedRowsDisplay.length === 0 && !loading && !loadingInvestor">
            <td :colspan="investorTypeColumns.length + 1">선택한 기간에 데이터가 없습니다.</td>
          </tr>
        </tbody>
      </table>
      </div>
    </div>

    <div v-if="!error" class="table-card pension-card">
      <div class="investor-toolbar">
        <span class="investor-toolbar__title">연기금 수급량</span>
        <div class="investor-toolbar__controls">
          <button
            type="button"
            class="btn-pension-range"
            @click="pensionRangeModalOpen = true"
          >
            직접설정
          </button>
          <span v-if="pensionRangeSummary" class="pension-range-chip">
            {{ pensionRangeSummary }}
          </span>
        </div>
      </div>
      <div class="pension-body">
        <p v-if="pensionError" class="pension-error">{{ pensionError }}</p>
        <p v-else-if="loadingPension" class="loading-inline pension-loading">
          데이터를 불러오는 중입니다.
        </p>
        <p v-else-if="!pensionRangeSummary" class="pension-hint">
          기간을 직접설정하면 해당 구간 연기금(연기금등) 순매수 합계가 표시됩니다.
        </p>
        <p
          v-else
          class="pension-total"
          :class="getSignClass(pensionNetQty)"
        >
          {{ formatSignedQty(pensionNetQty) }}
        </p>
      </div>
    </div>
    </div>
  </section>
</template>

<style scoped>
.daily-detail--light {
  min-height: 100vh;
  width: 100%;
  text-align: left;
  background: #121214;
  color: #f4f4f5;
}

.daily-detail__inner {
  max-width: none;
  width: 100%;
  margin: 0 auto;
  padding: 1.5rem clamp(1rem, 3vw, 2.5rem) 2.5rem;
  box-sizing: border-box;
}



.card {
  background: #1b1b1f;
  border: 1px solid #2e2e34;
  border-radius: 0.75rem;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06);
}

.card--header {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
  padding: 1.35rem 1.5rem;
  margin-bottom: 1.25rem;
}

@media (min-width: 900px) {
  .card--header {
    flex-direction: row;
    align-items: center;
    justify-content: space-between;
  }
}

.header-main {
  min-width: 0;
  flex: 1;
  text-align: left;
  display: flex;
  align-items: center;
}

.header-title-stack {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
  align-items: flex-start;
}

.header-market-line {
  margin: 0;
  font-size: 0.875rem;
  font-weight: 500;
  color: #9a9aa3;
}

.header-market-line__code {
  margin-left: 0.4rem;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 0.875rem;
  color: #d4d4d8;
  font-weight: 600;
}

.btn-dart-link {
  margin-top: 0.65rem;
  display: inline-flex;
  align-items: center;
  padding: 0.45rem 0.85rem;
  font-size: 0.8125rem;
  font-weight: 600;
  color: #93c5fd;
  background: #1d2a44;
  border: 1px solid #2b4573;
  border-radius: 0.5rem;
  cursor: pointer;
  transition:
    background 0.15s ease,
    border-color 0.15s ease,
    color 0.15s ease;
}

.btn-dart-link:hover {
  background: #24375c;
  border-color: #3b5f9e;
  color: #93c5fd;
}

.header-main .page-title {
  text-align: left;
}

.page-title {
  margin: 0;
  font-size: 1.75rem;
  font-weight: 700;
  letter-spacing: -0.02em;
  line-height: 1.15;
  color: #f4f4f5;
}

@media (min-width: 640px) {
  .page-title {
    font-size: 2rem;
  }
}

.header-aside {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  align-items: stretch;
}

@media (min-width: 900px) {
  .header-aside {
    align-items: flex-end;
    max-width: 22rem;
  }
}

.header-price-block {
  text-align: left;
}

@media (min-width: 900px) {
  .header-price-block {
    text-align: right;
  }
}

.header-price {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: flex-start;
  gap: 0.45rem 0.65rem;
  margin: 0;
}

@media (min-width: 900px) {
  .header-price {
    justify-content: flex-end;
  }
}

.header-price__won {
  font-size: 1.75rem;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: #f4f4f5;
}

.header-price__delta {
  font-size: 0.95rem;
  font-weight: 600;
}

.delta-price--up {
  color: #f87171;
}

.delta-price--down {
  color: #60a5fa;
}

.delta-price--muted {
  color: #9a9aa3;
}

.period-select-wrap {
  position: relative;
  min-width: 8.5rem;
}

.period-select-wrap::after {
  content: '';
  position: absolute;
  right: 0.65rem;
  top: 50%;
  width: 0;
  height: 0;
  border-left: 4px solid transparent;
  border-right: 4px solid transparent;
  border-top: 5px solid #64748b;
  transform: translateY(-25%);
  pointer-events: none;
}

.period-select {
  width: 100%;
  appearance: none;
  padding: 0.55rem 2rem 0.55rem 0.85rem;
  font-size: 0.875rem;
  font-weight: 600;
  color: #f4f4f5;
  background: #232328;
  border: 1px solid #2e2e34;
  border-radius: 0.35rem;
  cursor: pointer;
  outline: none;
}

.period-select:hover {
  border-color: #3f3f46;
}

.period-select:focus {
  border-color: #2563eb;
  box-shadow: 0 0 0 2px rgba(37, 99, 235, 0.2);
}

.period-select option {
  background: #1b1b1f;
  color: #f4f4f5;
}

.error {
  margin-bottom: 16px;
  color: #f87171;
}

.loading-inline {
  padding: 2rem;
  text-align: center;
  color: #9a9aa3;
  font-size: 0.9375rem;
}

.table-card {
  background: #1b1b1f;
  border: 1px solid #2e2e34;
  border-radius: 0.75rem;
  overflow: hidden;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06);
}

.investor-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem 1rem;
  padding: 0.85rem 1.25rem;
  border-bottom: 1px solid #2e2e34;
  background: #232328;
}

.investor-toolbar__title {
  font-size: 0.9375rem;
  font-weight: 700;
  color: #f4f4f5;
}

.investor-toolbar__controls {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem 0.75rem;
}

.table-wrap {
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
}

.table-wrap--loading {
  opacity: 0.72;
  transition: opacity 0.15s ease;
}

table {
  width: 100%;
  min-width: 960px;
  border-collapse: collapse;
  font-size: 0.8125rem;
}

th,
td {
  padding: 0.65rem 0.75rem;
  border-bottom: 1px solid #2e2e34;
  text-align: center;
}

th {
  background: #2a2a30;
  color: #d4d4d8;
  white-space: nowrap;
  font-weight: 600;
}

.th-date {
  width: 1%;
  white-space: nowrap;
}

tbody tr {
  background: #1b1b1f;
}

tbody tr:nth-child(even) {
  background: #232328;
}

tbody tr:hover {
  background: #1d2a44;
}

.td-date {
  color: #b4b4bc;
  white-space: nowrap;
}

.positive {
  color: #f87171;
}

.negative {
  color: #60a5fa;
}

.zero {
  color: #9a9aa3;
}

.pension-card {
  margin-top: 1.25rem;
}

.btn-pension-range {
  padding: 0.5rem 0.9rem;
  font-size: 0.8125rem;
  font-weight: 600;
  color: #93c5fd;
  background: #1d2a44;
  border: 1px solid #2b4573;
  border-radius: 0.35rem;
  cursor: pointer;
}

.btn-pension-range:hover {
  background: #24375c;
  border-color: #3b5f9e;
}

.pension-range-chip {
  font-size: 0.75rem;
  font-weight: 600;
  color: #b4b4bc;
  padding: 0.35rem 0.65rem;
  border-radius: 0.35rem;
  background: #1b1b1f;
  border: 1px solid #2e2e34;
}

.pension-body {
  padding: 1.25rem 1.35rem 1.5rem;
  text-align: center;
}

.pension-hint {
  margin: 0;
  font-size: 0.875rem;
  color: #9a9aa3;
  line-height: 1.5;
}

.pension-loading {
  padding: 0.75rem 0;
}

.pension-error {
  margin: 0;
  font-size: 0.875rem;
  color: #f87171;
}

.pension-total {
  margin: 0;
  font-size: 1.75rem;
  font-weight: 800;
  letter-spacing: -0.02em;
  font-variant-numeric: tabular-nums;
}
</style>

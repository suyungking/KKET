<script setup>
import axios from 'axios'
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import DartDetailCharts from './DartDetailCharts.vue'
import {
  computePerDenominatorNetIncome,
  findPriorYearSameRepr,
  pickHeadlineRow,
} from './financialMetrics.js'

const route = useRoute()
const corpCode = computed(() => route.params.corpCode)
const details = ref([])
/** 백엔드 DartDetailPageDTO.headline (없으면 클라이언트 산출) */
const headlineKpi = ref(null)
const error = ref('')
const router = useRouter()
/** 거래일 오름차순 · 종가 있는 날만 (전일比용) */
const dailyCloseSeries = ref([])

const back = () => {
  router.back()
}

const stockName = computed(() => {
  return route.query.stockName || details.value[0]?.stockName || ''
})

const headerStockCode = computed(() => {
  const sc = details.value[0]?.stockCode
  if (sc == null || sc === '') return ''
  const t = String(sc).trim()
  if (/^\d+$/.test(t) && t.length > 0 && t.length < 6) return t.padStart(6, '0')
  return t
})

const headerMarketLabel = computed(() => {
  const m = details.value[0]?.market
  if (m == null || String(m).trim() === '') return ''
  const u = String(m).trim().toUpperCase()
  if (u === 'KOSPI') return '코스피'
  if (u === 'KOSDAQ') return '코스닥'
  if (u === 'KONEX') return '코넥스'
  return String(m).trim()
})

/** 표 셀: 원 → 억원(정수 반올림), 천 단위 콤마 · 음수 빨간색 */
const eokDisplay = (value) => {
  if (value === null || value === undefined || value === '') return { text: '-', negative: false }
  const n = Number(value)
  if (!Number.isFinite(n)) return { text: '-', negative: false }
  const rounded = Math.round(n / 100_000_000)
  if (rounded === 0) return { text: '0', negative: false }
  const negative = rounded < 0
  const absStr = Math.abs(rounded).toLocaleString('ko-KR')
  return { text: negative ? `−${absStr}` : absStr, negative }
}

const toNum = (v) => {
  const n = Number(v)
  return Number.isFinite(n) ? n : null
}

/** 표 기간 셀: 사업보고 연간은 '2025년'만, 분기는 '2025년 1분기' */
const formatTablePeriod = (row) => {
  if (!row) return ''
  if (row.periodLabel === '연간') return `${row.bsnsYear}년`
  return `${row.bsnsYear}년 ${row.periodLabel}`
}

const tableViewMode = ref('annual')

const tableSourceRows = computed(() => {
  const list = details.value
  if (!Array.isArray(list) || !list.length) return []
  const hasOfs = list.some((r) => r.fsDiv === 'OFS')
  if (hasOfs) {
    const ofs = list.filter((r) => r.fsDiv === 'OFS')
    if (ofs.length) return ofs
  }
  return list
})

function annualMinusThreeQuarterStandalone(r11, r13, r12, r14) {
  const keys = ['revenue', 'operatingIncome', 'netIncomeParent', 'netIncomeTotal']
  const o = {}
  for (const k of keys) {
    const a = toNum(r11?.[k])
    const v13 = toNum(r13?.[k])
    const v12 = toNum(r12?.[k])
    const v14 = toNum(r14?.[k])
    o[k] =
      a != null && v13 != null && v12 != null && v14 != null ? a - v13 - v12 - v14 : null
  }
  return o
}

function snapshotBs(row) {
  if (!row) return { totalAssets: null, totalLiabilities: null, totalEquity: null }
  return {
    totalAssets: row.totalAssets ?? null,
    totalLiabilities: row.totalLiabilities ?? null,
    totalEquity: row.totalEquity ?? null,
  }
}

function buildQuarterRowsForYear(yRows, maxY) {
  const by = (c) => yRows.find((r) => String(r.reprtCode) === c)
  const r13 = by('11013')
  const r12 = by('11012')
  const r14 = by('11014')
  const r11 = by('11011')
  const fsDiv = r11?.fsDiv || r14?.fsDiv || r12?.fsDiv || r13?.fsDiv || '—'
  const y = String(maxY)
  const out = []

  if (r13) {
    out.push({
      _key: `${y}-1Q-${fsDiv}`,
      bsnsYear: y,
      fsDiv,
      periodLabel: '1분기',
      revenue: r13.revenue ?? null,
      operatingIncome: r13.operatingIncome ?? null,
      netIncomeParent: r13.netIncomeParent ?? null,
      netIncomeTotal: r13.netIncomeTotal ?? null,
      ...snapshotBs(r13),
      titleHint: '11013',
    })
  }
  if (r12) {
    out.push({
      _key: `${y}-2Q-${fsDiv}`,
      bsnsYear: y,
      fsDiv,
      periodLabel: '2분기',
      revenue: r12.revenue ?? null,
      operatingIncome: r12.operatingIncome ?? null,
      netIncomeParent: r12.netIncomeParent ?? null,
      netIncomeTotal: r12.netIncomeTotal ?? null,
      ...snapshotBs(r12),
      titleHint: '11012',
    })
  }
  if (r14) {
    out.push({
      _key: `${y}-3Q-${fsDiv}`,
      bsnsYear: y,
      fsDiv,
      periodLabel: '3분기',
      revenue: r14.revenue ?? null,
      operatingIncome: r14.operatingIncome ?? null,
      netIncomeParent: r14.netIncomeParent ?? null,
      netIncomeTotal: r14.netIncomeTotal ?? null,
      ...snapshotBs(r14),
      titleHint: '11014',
    })
  }
  if (r11 && r13 && r12 && r14) {
    out.push({
      _key: `${y}-4Q-${fsDiv}`,
      bsnsYear: y,
      fsDiv,
      periodLabel: '4분기',
      ...annualMinusThreeQuarterStandalone(r11, r13, r12, r14),
      ...snapshotBs(r11),
      titleHint: '11011−11013−11012−11014 (연간−1·2·3분기 단독)',
    })
  }
  return out
}

const quarterYearsDesc = computed(() => {
  const source = tableSourceRows.value
  const codes = new Set(['11011', '11012', '11013', '11014'])
  const ys = new Set(
    source.filter((r) => codes.has(String(r.reprtCode))).map((r) => String(r.bsnsYear))
  )
  const sorted = [...ys].sort((a, b) => Number(b) - Number(a))
  return sorted.filter((y) => {
    const yRows = source.filter((r) => r.bsnsYear === y)
    return buildQuarterRowsForYear(yRows, y).length > 0
  })
})

const quarterVisibleYearCount = ref(1)

watch(
  () => [details.value, corpCode.value, tableViewMode.value],
  () => {
    quarterVisibleYearCount.value = 1
  }
)

const quarterBlocksVisible = computed(() => {
  const source = tableSourceRows.value
  const years = quarterYearsDesc.value.slice(0, quarterVisibleYearCount.value)
  return years.map((y) => {
    const yRows = source.filter((r) => r.bsnsYear === y)
    return { year: y, rows: buildQuarterRowsForYear(yRows, y) }
  })
})

const canLoadMoreQuarterYears = computed(
  () => quarterVisibleYearCount.value < quarterYearsDesc.value.length
)

const annualReportOnlyRows = computed(() => {
  return [...tableSourceRows.value]
    .filter((r) => String(r.reprtCode) === '11011')
    .sort((a, b) => Number(b.bsnsYear) - Number(a.bsnsYear))
    .map((r) => ({
      _key: `${r.bsnsYear}-11011-${r.fsDiv}`,
      bsnsYear: r.bsnsYear,
      fsDiv: r.fsDiv,
      periodLabel: '연간',
      revenue: r.revenue ?? null,
      operatingIncome: r.operatingIncome ?? null,
      netIncomeParent: r.netIncomeParent ?? null,
      netIncomeTotal: r.netIncomeTotal ?? null,
      ...snapshotBs(r),
      titleHint: '11011 사업보고',
    }))
})

const tableDisplayRows = computed(() => {
  if (tableViewMode.value === 'quarterly') return []
  return annualReportOnlyRows.value
})

const quarterTableFlatRowCount = computed(() =>
  quarterBlocksVisible.value.reduce((n, b) => n + b.rows.length, 0)
)

const valuationRows = computed(() => {
  const list = details.value
  if (!Array.isArray(list) || !list.length) return []
  const hasOfs = list.some((r) => r.fsDiv === 'OFS')
  if (hasOfs) {
    const ofs = list.filter((r) => r.fsDiv === 'OFS')
    return ofs.length ? ofs : list
  }
  return list
})

const headlineRow = computed(() => pickHeadlineRow(valuationRows.value))

const priorYearSameReprRow = computed(() =>
  findPriorYearSameRepr(valuationRows.value, headlineRow.value)
)

const latestIndicators = computed(() => {
  const latest = headlineRow.value
  const prev = priorYearSameReprRow.value
  if (!latest) {
    return {
      roe: null,
      debtRatio: null,
      revenueGrowth: null,
      netIncomeGrowth: null,
    }
  }

  const equity = Number(latest.totalEquity) || 0
  const liabilities = Number(latest.totalLiabilities) || 0
  const netIncome = Number(latest.netIncomeParent ?? latest.netIncomeTotal) || 0
  const revenue = Number(latest.revenue) || 0

  let roe = null
  if (equity !== 0) {
    roe = (netIncome * 100) / equity
  }

  let debtRatio = null
  if (equity !== 0) {
    debtRatio = (liabilities * 100) / equity
  }

  let revenueGrowth = null
  let netIncomeGrowth = null

  if (prev) {
    const prevRevenue = Number(prev.revenue) || 0
    const prevNetIncome = Number(prev.netIncomeParent ?? prev.netIncomeTotal) || 0

    if (prevRevenue !== 0) {
      revenueGrowth = ((revenue - prevRevenue) * 100) / prevRevenue
    }
    if (prevNetIncome !== 0) {
      netIncomeGrowth = ((netIncome - prevNetIncome) * 100) / prevNetIncome
    }
  }

  return {
    roe,
    debtRatio,
    revenueGrowth,
    netIncomeGrowth,
  }
})

const valuation = computed(() => {
  const rows = valuationRows.value
  if (!rows.length) {
    return { per: null, pbr: null, perHint: '', pbrHint: '', basis: '' }
  }

  const pbrRow = pickHeadlineRow(rows)
  const maxYear = String(Math.max(...rows.map((r) => Number(r.bsnsYear))))
  const yearRows = rows.filter((r) => r.bsnsYear === maxYear)
  const { value: perNetIncome, note: perNetNote } = computePerDenominatorNetIncome(yearRows)

  const close = toNum(pbrRow?.latestClosePrice)
  const shares = toNum(pbrRow?.istcTotqy)
  const equity = toNum(pbrRow?.totalEquity) || 0

  const basis = pbrRow
    ? `PBR 자본: ${pbrRow.bsnsYear} 헤드라인 ${pbrRow.reprtCode}(${pbrRow.fsDiv}) · PER 순이익: ${maxYear}년 ${perNetNote}`
    : ''

  let per = null
  let pbr = null
  let perHint = ''
  let pbrHint = ''

  if (close == null || close <= 0) {
    perHint = '종가 없음 (일별 시세 수집 후 표시)'
    pbrHint = perHint
  } else if (shares == null || shares <= 0) {
    perHint = '발행주식수 없음 (DART 요약 저장 확인)'
    pbrHint = perHint
  } else if (!pbrRow) {
    perHint = '헤드라인 공시 없음'
    pbrHint = perHint
  } else {
    const cap = close * shares
    if (perNetIncome == null) {
      perHint = '순이익 산출 불가'
    } else if (perNetIncome === 0) {
      perHint = '순이익 0 — PER 산출 불가'
    } else {
      per = cap / perNetIncome
    }
    if (equity === 0) {
      pbrHint = '자본총계 0 — PBR 산출 불가'
    } else {
      pbr = cap / equity
    }
  }

  return { per, pbr, perHint, pbrHint, basis }
})

/** API 미수급 시 EPS (PER 분모 순이익 ÷ 헤드라인 발행주식수) */
const clientEps = computed(() => {
  const rows = valuationRows.value
  if (!rows.length) return null
  const years = rows.map((r) => Number(r.bsnsYear)).filter((y) => Number.isFinite(y))
  if (!years.length) return null
  const maxY = Math.max(...years)
  const yearRows = rows.filter((r) => Number(r.bsnsYear) === maxY)
  const { value: net } = computePerDenominatorNetIncome(yearRows)
  const h = pickHeadlineRow(rows)
  const sh = toNum(h?.istcTotqy)
  if (net == null || sh == null || sh <= 0) return null
  return net / sh
})

const clientEpsYoy = computed(() => {
  const cur = clientEps.value
  const h = headlineRow.value
  if (cur == null || !h) return null
  const py = Number(h.bsnsYear) - 1
  if (!Number.isFinite(py)) return null
  const rows = valuationRows.value.filter((r) => Number(r.bsnsYear) === py)
  const { value: prevDen } = computePerDenominatorNetIncome(rows)
  const ph = pickHeadlineRow(rows)
  const ps = toNum(ph?.istcTotqy)
  if (prevDen == null || ps == null || ps <= 0) return null
  const prevEps = prevDen / ps
  if (Math.abs(prevEps) < 1e-9) return null
  return ((cur - prevEps) / Math.abs(prevEps)) * 100
})

const operatingMargin = computed(() => {
  const h = headlineRow.value
  if (!h) return null
  const rev = Number(h.revenue) || 0
  const op = Number(h.operatingIncome) || 0
  if (rev === 0) return null
  return (op * 100) / rev
})

const operatingMarginYoyPp = computed(() => {
  const h = headlineRow.value
  const p = priorYearSameReprRow.value
  const om = operatingMargin.value
  if (!h || !p || om == null) return null
  const prevRev = Number(p.revenue) || 0
  if (prevRev === 0) return null
  const prevOp = Number(p.operatingIncome) || 0
  const prevOm = (prevOp * 100) / prevRev
  return om - prevOm
})

const priorYearRoePercent = computed(() => {
  const p = priorYearSameReprRow.value
  if (!p) return null
  const equity = Number(p.totalEquity) || 0
  const netIncome = Number(p.netIncomeParent ?? p.netIncomeTotal) || 0
  if (equity === 0) return null
  return (netIncome * 100) / equity
})

const roeYoyChangePercent = computed(() => {
  const cur = latestIndicators.value.roe
  const prev = priorYearRoePercent.value
  if (cur == null || prev == null || Math.abs(prev) < 1e-9) return null
  return ((cur - prev) / Math.abs(prev)) * 100
})

const lastTwoTradingCloses = computed(() => {
  const s = dailyCloseSeries.value
  if (s.length < 2) return null
  const prev = s[s.length - 2].close
  const cur = s[s.length - 1].close
  if (prev == null || cur == null || !Number.isFinite(prev) || !Number.isFinite(cur)) return null
  return { prev, cur }
})

const priceDodPercent = computed(() => {
  const t = lastTwoTradingCloses.value
  if (!t || t.prev === 0) return null
  return ((t.cur - t.prev) / t.prev) * 100
})

/** 종가만 전일 대비 변할 때 PER·PBR 변화율 (순이익·자본은 헤드라인 공시 고정) */
const perPbrDodPercent = computed(() => {
  const t = lastTwoTradingCloses.value
  if (!t || t.prev <= 0) return { per: null, pbr: null }
  const rows = valuationRows.value
  const pbrRow = pickHeadlineRow(rows)
  const shares = toNum(pbrRow?.istcTotqy)
  const equity = toNum(pbrRow?.totalEquity) || 0
  if (!rows.length || shares == null || shares <= 0 || equity === 0) {
    return { per: null, pbr: null }
  }
  const years = rows.map((r) => Number(r.bsnsYear)).filter((y) => Number.isFinite(y))
  if (!years.length) return { per: null, pbr: null }
  const maxYear = String(Math.max(...years))
  const yearRows = rows.filter((r) => r.bsnsYear === maxYear)
  const { value: perNetIncome } = computePerDenominatorNetIncome(yearRows)
  if (perNetIncome == null || perNetIncome === 0) return { per: null, pbr: null }
  const capPrev = t.prev * shares
  const capCur = t.cur * shares
  const perPrev = capPrev / perNetIncome
  const perCur = capCur / perNetIncome
  const pbrPrev = capPrev / equity
  const pbrCur = capCur / equity
  if (!Number.isFinite(perPrev) || Math.abs(perPrev) < 1e-9) return { per: null, pbr: null }
  if (!Number.isFinite(pbrPrev) || Math.abs(pbrPrev) < 1e-9) return { per: null, pbr: null }
  return {
    per: ((perCur - perPrev) / Math.abs(perPrev)) * 100,
    pbr: ((pbrCur - pbrPrev) / Math.abs(pbrPrev)) * 100,
  }
})

/** 차트용 PBR = 최신 종가 시총 ÷ 해당 시점 자본 (동일 종가 가정) */
const chartCapWon = computed(() => {
  const h = headlineRow.value
  const c = toNum(h?.latestClosePrice)
  const s = toNum(h?.istcTotqy)
  if (c == null || s == null || c <= 0 || s <= 0) return null
  return c * s
})

const financialChartSeries = computed(() => {
  const cap = chartCapWon.value

  const mapRow = (r, label) => {
    const revenue = toNum(r.revenue)
    const operatingIncome = toNum(r.operatingIncome)
    const netIncome = toNum(r.netIncomeParent ?? r.netIncomeTotal)
    const eq = toNum(r.totalEquity) || 0
    let roe = null
    let pbr = null
    if (eq !== 0) {
      if (netIncome != null) roe = (netIncome * 100) / eq
      if (cap != null && cap > 0) pbr = cap / eq
    }
    return { label, revenue, operatingIncome, netIncome, roe, pbr }
  }

  if (tableViewMode.value === 'annual') {
    const rows = [...annualReportOnlyRows.value].sort(
      (a, b) => Number(a.bsnsYear) - Number(b.bsnsYear)
    )
    return rows.map((r) => mapRow(r, `${String(r.bsnsYear).slice(-2)}년`))
  }

  const source = tableSourceRows.value
  const yearsAsc = [...quarterYearsDesc.value].sort((a, b) => Number(a) - Number(b))
  const flat = []
  for (const y of yearsAsc) {
    const yRows = source.filter((r) => r.bsnsYear === y)
    for (const row of buildQuarterRowsForYear(yRows, y)) {
      flat.push(row)
    }
  }
  return flat.map((r) => mapRow(r, `${String(r.bsnsYear).slice(-2)}년 ${r.periodLabel}`))
})

async function loadDailyCloses() {
  dailyCloseSeries.value = []
  const list = details.value
  if (!Array.isArray(list) || !list.length) return
  const sc = list[0]?.stockCode
  if (!sc) return
  try {
    const res = await axios.get('/api/stock/daily/detail', { params: { stockCode: sc } })
    const rows = res.data?.rows ?? []
    const map = new Map()
    for (const row of rows) {
      const d = row.tradeDate
      if (!d) continue
      if (!map.has(d)) map.set(d, { tradeDate: d, close: null })
      const cur = map.get(d)
      if (cur.close == null && row.closePrice != null) {
        const n = Number(row.closePrice)
        if (Number.isFinite(n)) cur.close = n
      }
    }
    dailyCloseSeries.value = [...map.values()]
      .filter((x) => x.close != null)
      .sort((a, b) => String(a.tradeDate).localeCompare(String(b.tradeDate)))
  } catch {
    dailyCloseSeries.value = []
  }
}

/** 대시보드 표시용 통합 KPI (백엔드 headline 우선) */
const dashKpi = computed(() => {
  const dod = perPbrDodPercent.value
  const extras = {
    perDodPercent: dod.per,
    pbrDodPercent: dod.pbr,
    roeYoyPercent: roeYoyChangePercent.value,
    priceDodPercent: priceDodPercent.value,
  }
  const api = headlineKpi.value
  if (api?.headlineBsnsYear) {
    return {
      epsWon: api.epsWon,
      epsYoyPercent: api.epsYoyPercent,
      per: api.per,
      pbr: api.pbr,
      roePercent: api.roePercent,
      debtRatioPercent: api.debtRatioPercent,
      revenueGrowthPercent: api.revenueGrowthPercent,
      netIncomeGrowthPercent: api.netIncomeGrowthPercent,
      operatingMarginPercent: api.operatingMarginPercent,
      operatingMarginYoyPp: api.operatingMarginYoyPp,
      marketCapWon: api.marketCapWon,
      latestClosePriceWon: api.latestClosePriceWon,
      perHint: api.perHint,
      pbrHint: api.pbrHint,
      ...extras,
    }
  }
  const v = valuation.value
  const li = latestIndicators.value
  return {
    epsWon: clientEps.value,
    epsYoyPercent: clientEpsYoy.value,
    per: v.per,
    pbr: v.pbr,
    roePercent: li.roe,
    debtRatioPercent: li.debtRatio,
    revenueGrowthPercent: li.revenueGrowth,
    netIncomeGrowthPercent: li.netIncomeGrowth,
    operatingMarginPercent: operatingMargin.value,
    operatingMarginYoyPp: operatingMarginYoyPp.value,
    marketCapWon:
      toNum(headlineRow.value?.latestClosePrice) != null &&
      toNum(headlineRow.value?.istcTotqy) != null
        ? toNum(headlineRow.value.latestClosePrice) * toNum(headlineRow.value.istcTotqy)
        : null,
    latestClosePriceWon: toNum(headlineRow.value?.latestClosePrice),
    perHint: v.perHint,
    pbrHint: v.pbrHint,
    ...extras,
  }
})

const formatWonPrice = (v) => {
  if (v == null || v <= 0) return '—'
  return `₩${Number(v).toLocaleString('ko-KR')}`
}

const formatMarketCap = (v) => {
  if (v == null || v <= 0) return '—'
  const w = Number(v)
  if (w >= 1e12) {
    const jo = w / 1e12
    const s = jo >= 10 ? jo.toFixed(1) : jo.toFixed(2)
    return `₩${parseFloat(s).toLocaleString('ko-KR')}조`
  }
  if (w >= 1e8) return `₩${Math.round(w / 1e8).toLocaleString('ko-KR')}억`
  return `₩${w.toLocaleString('ko-KR')}`
}

const formatEps = (v) => {
  if (v == null || !Number.isFinite(Number(v))) return '—'
  return `${Math.round(Number(v)).toLocaleString('ko-KR')}원`
}

const formatDeltaPercent = (v) => {
  if (v == null || Number.isNaN(Number(v))) return ''
  const sign = Number(v) >= 0 ? '▲' : '▼'
  return `${sign} ${Math.abs(Number(v)).toFixed(1)}%`
}

const formatDeltaPp = (v) => {
  if (v == null || Number.isNaN(Number(v))) return ''
  const sign = Number(v) >= 0 ? '▲' : '▼'
  return `${sign} ${Math.abs(Number(v)).toFixed(1)}%p`
}

const deltaClass = (v) => {
  if (v == null || Number.isNaN(Number(v))) return 'delta--muted'
  return Number(v) >= 0 ? 'delta--up' : 'delta--down'
}

/** 종가 등락: 상승 빨강 · 하락 파랑 (국내 흔한 표기) */
const priceDeltaClass = (v) => {
  if (v == null || Number.isNaN(Number(v))) return 'delta--muted'
  return Number(v) >= 0 ? 'delta-price--up' : 'delta-price--down'
}

const formatMultiple = (value) => {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return null
  const n = Number(value)
  if (!Number.isFinite(n)) return null
  return n.toFixed(2)
}

const formatPercent = (value) => {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '-'
  return `${Number(value).toFixed(1)}%`
}

const isNegativeNumber = (v) =>
  v !== null && v !== undefined && Number.isFinite(Number(v)) && Number(v) < 0

const fetchDetail = async () => {
  try {
    error.value = ''
    headlineKpi.value = null
    const res = await axios.get('/api/dart/detail', {
      params: { corpCode: corpCode.value }
    })
    const body = res.data
    if (Array.isArray(body)) {
      details.value = body
    } else {
      details.value = body?.rows ?? []
      headlineKpi.value = body?.headline ?? null
    }
    await loadDailyCloses()
  } catch (err) {
    error.value = err.message || '조회 실패'
    details.value = []
    headlineKpi.value = null
    dailyCloseSeries.value = []
  }
}

watch(corpCode, fetchDetail, { immediate: true })
</script>

<template>
  <div class="dart-page dart-page--dark">
    <div class="dart-page__inner">
      <button type="button" class="btn-back" @click="back">
        ← 뒤로가기
      </button>

      <header class="card card--header card--glass">
        <div class="header-main">
          <div class="header-title-stack">
            <h1 class="page-title">{{ stockName || '기업 상세' }}</h1>
            <p v-if="headerStockCode" class="header-market-line">
              <template v-if="headerMarketLabel">{{ headerMarketLabel }} </template>
              <span class="header-market-line__code">{{ headerStockCode }}</span>
            </p>
          </div>
        </div>
        <div class="header-aside">
          <div v-if="!error && details.length" class="header-price-block">
            <p class="header-price">
              {{ formatWonPrice(dashKpi.latestClosePriceWon) }}
              <span
                v-if="dashKpi.priceDodPercent != null && !Number.isNaN(dashKpi.priceDodPercent)"
                class="header-price__delta"
                :class="priceDeltaClass(dashKpi.priceDodPercent)"
              >
                {{ formatDeltaPercent(dashKpi.priceDodPercent) }}
              </span>
            </p>
            <p class="header-mcap">
              시가총액 <span class="header-mcap__val">{{ formatMarketCap(dashKpi.marketCapWon) }}</span>
            </p>
          </div>
          <div v-if="!error && details.length" class="header-tools">
            <div class="pill-toggle" role="group" aria-label="표 보기 모드">
              <button
                type="button"
                class="pill-toggle__btn"
                :class="{ 'pill-toggle__btn--active': tableViewMode === 'quarterly' }"
                @click="tableViewMode = 'quarterly'"
              >
                분기
              </button>
              <button
                type="button"
                class="pill-toggle__btn"
                :class="{ 'pill-toggle__btn--active': tableViewMode === 'annual' }"
                @click="tableViewMode = 'annual'"
              >
                연간
              </button>
            </div>
          </div>
        </div>
      </header>

      <div v-if="error" class="card card--alert" role="alert">
        <p class="card--alert__text">{{ error }}</p>
      </div>

      <section
        v-if="headlineRow && details.length && !error"
        class="card card--indicators"
      >
        <div class="section-head">
          <h2 class="section-title">핵심 지표</h2>
        </div>

        <div class="kpi-grid">
          <div class="kpi-card">
            <span class="kpi-card__label">EPS</span>
            <span class="kpi-card__value">{{ formatEps(dashKpi.epsWon) }}</span>
            <span
              v-if="dashKpi.epsYoyPercent != null && !Number.isNaN(dashKpi.epsYoyPercent)"
              class="kpi-card__delta"
              :class="deltaClass(dashKpi.epsYoyPercent)"
            >
              {{ formatDeltaPercent(dashKpi.epsYoyPercent) }} <span class="kpi-card__deltalabel">전년比</span>
            </span>
            <span v-else class="kpi-card__hint">순이익(PER분모) ÷ 발행주식총수</span>
          </div>
          <div class="kpi-card">
            <span class="kpi-card__label">PER</span>
            <template v-if="formatMultiple(dashKpi.per) != null">
              <span class="kpi-card__value">{{ formatMultiple(dashKpi.per) }}배</span>
              <span
                v-if="dashKpi.perDodPercent != null && !Number.isNaN(dashKpi.perDodPercent)"
                class="kpi-card__delta"
                :class="deltaClass(dashKpi.perDodPercent)"
              >
                {{ formatDeltaPercent(dashKpi.perDodPercent) }}
                <span class="kpi-card__deltalabel">전일比</span>
              </span>
              <span class="kpi-card__hint">시총 ÷ 순이익</span>
            </template>
            <template v-else>
              <span class="kpi-card__value kpi-card__value--muted">—</span>
              <span class="kpi-card__hint">{{ dashKpi.perHint || '산출 불가' }}</span>
            </template>
          </div>
          <div class="kpi-card">
            <span class="kpi-card__label">PBR</span>
            <template v-if="formatMultiple(dashKpi.pbr) != null">
              <span class="kpi-card__value">{{ formatMultiple(dashKpi.pbr) }}배</span>
              <span
                v-if="dashKpi.pbrDodPercent != null && !Number.isNaN(dashKpi.pbrDodPercent)"
                class="kpi-card__delta"
                :class="deltaClass(dashKpi.pbrDodPercent)"
              >
                {{ formatDeltaPercent(dashKpi.pbrDodPercent) }}
                <span class="kpi-card__deltalabel">전일比</span>
              </span>
              <span class="kpi-card__hint">시총 ÷ 자본총계</span>
            </template>
            <template v-else>
              <span class="kpi-card__value kpi-card__value--muted">—</span>
              <span class="kpi-card__hint">{{ dashKpi.pbrHint || '산출 불가' }}</span>
            </template>
          </div>
          <div class="kpi-card">
            <span class="kpi-card__label">ROE</span>
            <span
              class="kpi-card__value"
              :class="{ 'kpi-card__value--neg': isNegativeNumber(dashKpi.roePercent) }"
            >
              {{ formatPercent(dashKpi.roePercent) }}
            </span>
            <span
              v-if="dashKpi.roeYoyPercent != null && !Number.isNaN(dashKpi.roeYoyPercent)"
              class="kpi-card__delta"
              :class="deltaClass(dashKpi.roeYoyPercent)"
            >
              {{ formatDeltaPercent(dashKpi.roeYoyPercent) }}
              <span class="kpi-card__deltalabel">전년比</span>
            </span>
            <span class="kpi-card__hint">당기순이익 ÷ 자본 · 공시는 일별 변동 없음</span>
          </div>
          <div class="kpi-card">
            <span class="kpi-card__label">부채비율</span>
            <span class="kpi-card__value">{{ formatPercent(dashKpi.debtRatioPercent) }}</span>
            <span class="kpi-card__hint">부채 ÷ 자본</span>
          </div>
          <div class="kpi-card">
            <span class="kpi-card__label">매출 성장률</span>
            <span
              class="kpi-card__value"
              :class="{ 'kpi-card__value--neg': isNegativeNumber(dashKpi.revenueGrowthPercent) }"
            >
              {{ formatPercent(dashKpi.revenueGrowthPercent) }}
            </span>
            <span class="kpi-card__hint">전년 동일 공시</span>
          </div>
          <div class="kpi-card">
            <span class="kpi-card__label">순이익 성장률</span>
            <span
              class="kpi-card__value"
              :class="{ 'kpi-card__value--neg': isNegativeNumber(dashKpi.netIncomeGrowthPercent) }"
            >
              {{ formatPercent(dashKpi.netIncomeGrowthPercent) }}
            </span>
            <span class="kpi-card__hint">전년 동일 공시</span>
          </div>
          <div class="kpi-card">
            <span class="kpi-card__label">영업이익률</span>
            <span
              class="kpi-card__value"
              :class="{ 'kpi-card__value--neg': isNegativeNumber(dashKpi.operatingMarginPercent) }"
            >
              {{ formatPercent(dashKpi.operatingMarginPercent) }}
            </span>
            <span
              v-if="dashKpi.operatingMarginYoyPp != null && !Number.isNaN(dashKpi.operatingMarginYoyPp)"
              class="kpi-card__delta"
              :class="deltaClass(dashKpi.operatingMarginYoyPp)"
            >
              {{ formatDeltaPp(dashKpi.operatingMarginYoyPp) }} <span class="kpi-card__deltalabel">전년比</span>
            </span>
            <span v-else class="kpi-card__hint">영업이익 ÷ 매출</span>
          </div>
        </div>
      </section>

      <DartDetailCharts
        v-if="!error && details.length"
        :view-mode="tableViewMode"
        :series="financialChartSeries"
      />

      <section v-if="!error" class="card card--table card--glass">
        <div class="table-card-head">
          <h2 class="section-title section-title--sm">요약 재무정보</h2>
          <span class="table-card-head__unit">(단위 : 억원)</span>
        </div>
        <div class="table-scroll">
          <table class="fin-table">
            <thead>
              <tr>
                <th class="fin-table__th fin-table__th--text fin-table__period">기간</th>
                <th class="fin-table__th fin-table__th--num fin-table__num-tight-left">매출액</th>
                <th class="fin-table__th fin-table__th--num">영업이익</th>
                <th class="fin-table__th fin-table__th--num">당기순이익</th>
                <th class="fin-table__th fin-table__th--num">자산 총계</th>
                <th class="fin-table__th fin-table__th--num">부채 총계</th>
                <th class="fin-table__th fin-table__th--num">자본 총계</th>
              </tr>
            </thead>
            <tbody>
              <template v-if="tableViewMode === 'annual'">
                <tr
                  v-for="(row, idx) in tableDisplayRows"
                  :key="row._key"
                  :title="row.titleHint"
                  class="fin-table__tr"
                  :class="{ 'fin-table__tr--latest': idx === 0 }"
                >
                  <td class="fin-table__td fin-table__td--text fin-table__period">
                    {{ formatTablePeriod(row) }}
                  </td>
                  <td class="fin-table__td fin-table__td--num fin-table__num-tight-left">
                    <span :class="{ 'fin-table__neg': eokDisplay(row.revenue).negative }">
                      {{ eokDisplay(row.revenue).text }}
                    </span>
                  </td>
                  <td class="fin-table__td fin-table__td--num">
                    <span :class="{ 'fin-table__neg': eokDisplay(row.operatingIncome).negative }">
                      {{ eokDisplay(row.operatingIncome).text }}
                    </span>
                  </td>
                  <td class="fin-table__td fin-table__td--num">
                    <span :class="{ 'fin-table__neg': eokDisplay(row.netIncomeTotal).negative }">
                      {{ eokDisplay(row.netIncomeTotal).text }}
                    </span>
                  </td>
                  <td class="fin-table__td fin-table__td--num">
                    <span :class="{ 'fin-table__neg': eokDisplay(row.totalAssets).negative }">
                      {{ eokDisplay(row.totalAssets).text }}
                    </span>
                  </td>
                  <td class="fin-table__td fin-table__td--num">
                    <span :class="{ 'fin-table__neg': eokDisplay(row.totalLiabilities).negative }">
                      {{ eokDisplay(row.totalLiabilities).text }}
                    </span>
                  </td>
                  <td class="fin-table__td fin-table__td--num">
                    <span :class="{ 'fin-table__neg': eokDisplay(row.totalEquity).negative }">
                      {{ eokDisplay(row.totalEquity).text }}
                    </span>
                  </td>
                </tr>
              </template>
              <template v-else>
                <template v-for="(block, bi) in quarterBlocksVisible" :key="block.year">
                  <tr class="fin-table__year-band">
                    <td colspan="7">{{ block.year }}년</td>
                  </tr>
                  <tr
                    v-for="row in block.rows"
                    :key="row._key"
                    :title="row.titleHint"
                    class="fin-table__tr"
                    :class="{ 'fin-table__tr--latest': bi === 0 }"
                  >
                    <td class="fin-table__td fin-table__td--text fin-table__period">
                      {{ formatTablePeriod(row) }}
                    </td>
                    <td class="fin-table__td fin-table__td--num fin-table__num-tight-left">
                      <span :class="{ 'fin-table__neg': eokDisplay(row.revenue).negative }">
                        {{ eokDisplay(row.revenue).text }}
                      </span>
                    </td>
                    <td class="fin-table__td fin-table__td--num">
                      <span :class="{ 'fin-table__neg': eokDisplay(row.operatingIncome).negative }">
                        {{ eokDisplay(row.operatingIncome).text }}
                      </span>
                    </td>
                    <td class="fin-table__td fin-table__td--num">
                      <span :class="{ 'fin-table__neg': eokDisplay(row.netIncomeTotal).negative }">
                        {{ eokDisplay(row.netIncomeTotal).text }}
                      </span>
                    </td>
                    <td class="fin-table__td fin-table__td--num">
                      <span :class="{ 'fin-table__neg': eokDisplay(row.totalAssets).negative }">
                        {{ eokDisplay(row.totalAssets).text }}
                      </span>
                    </td>
                    <td class="fin-table__td fin-table__td--num">
                      <span :class="{ 'fin-table__neg': eokDisplay(row.totalLiabilities).negative }">
                        {{ eokDisplay(row.totalLiabilities).text }}
                      </span>
                    </td>
                    <td class="fin-table__td fin-table__td--num">
                      <span :class="{ 'fin-table__neg': eokDisplay(row.totalEquity).negative }">
                        {{ eokDisplay(row.totalEquity).text }}
                      </span>
                    </td>
                  </tr>
                </template>
              </template>
              <tr v-if="details.length === 0">
                <td colspan="7" class="fin-table__td fin-table__td--empty">데이터가 없습니다.</td>
              </tr>
              <tr v-else-if="tableViewMode === 'annual' && tableDisplayRows.length === 0">
                <td colspan="7" class="fin-table__td fin-table__td--empty">
                  사업보고(11011) 데이터가 없습니다.
                </td>
              </tr>
              <tr v-else-if="tableViewMode === 'quarterly' && quarterTableFlatRowCount === 0">
                <td colspan="7" class="fin-table__td fin-table__td--empty">
                  해당 연도에 분기·연간 공시(11013·11012·11014·11011) 행이 없습니다.
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <div
        v-if="!error && details.length && tableViewMode === 'quarterly' && canLoadMoreQuarterYears"
        class="load-more-wrap"
      >
        <button type="button" class="btn-load-more" @click="quarterVisibleYearCount++">
          더보기 (이전 연도)
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.dart-page--dark {
  min-height: 100vh;
  width: 100%;
  text-align: left;
  background: linear-gradient(165deg, #0f172a 0%, #1e293b 45%, #0f172a 100%);
  color: #e2e8f0;
}

.dart-page__inner {
  width: 100%;
  max-width: none;
  margin-left: auto;
  margin-right: auto;
  padding: 1.5rem clamp(1rem, 3vw, 2.5rem) 2.5rem;
  box-sizing: border-box;
}

.card {
  background: rgba(30, 41, 59, 0.85);
  border: 1px solid rgba(148, 163, 184, 0.2);
  border-radius: 0.75rem;
  box-shadow: 0 4px 24px rgba(0, 0, 0, 0.25);
}

.card--glass {
  backdrop-filter: blur(8px);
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
  color: #94a3b8;
}

.header-market-line__code {
  margin-left: 0.4rem;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 0.875rem;
  color: #cbd5e1;
  font-weight: 600;
}

.header-main .page-title {
  text-align: left;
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
  gap: 0.5rem;
  margin: 0;
  font-size: 1.75rem;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: #f8fafc;
}

.header-price__delta {
  font-size: 0.95rem;
  font-weight: 600;
}

.header-mcap {
  margin: 0.35rem 0 0;
  font-size: 0.8125rem;
  color: #94a3b8;
}

.header-mcap__val {
  color: #cbd5e1;
  font-weight: 600;
}

.page-title {
  margin: 0;
  font-size: 1.75rem;
  font-weight: 700;
  letter-spacing: -0.02em;
  line-height: 1.15;
  color: #f8fafc;
}

@media (min-width: 640px) {
  .page-title {
    font-size: 2rem;
  }
}

.header-tools {
  display: flex;
  flex-direction: column;
  gap: 0.45rem;
  width: 100%;
}

@media (min-width: 900px) {
  .header-tools {
    align-items: flex-end;
    width: auto;
  }
}

.pill-toggle {
  display: inline-flex;
  padding: 0.2rem;
  background: rgba(15, 23, 42, 0.6);
  border-radius: 9999px;
  border: 1px solid rgba(148, 163, 184, 0.25);
}

.pill-toggle__btn {
  padding: 0.45rem 1.1rem;
  font-size: 0.8125rem;
  font-weight: 600;
  color: #94a3b8;
  background: transparent;
  border: none;
  border-radius: 9999px;
  cursor: pointer;
  transition: background 0.15s ease, color 0.15s ease;
}

.pill-toggle__btn:hover {
  color: #e2e8f0;
}

.pill-toggle__btn--active {
  background: #38bdf8;
  color: #0f172a;
  box-shadow: 0 2px 8px rgba(56, 189, 248, 0.35);
}

.card--alert {
  margin-bottom: 1rem;
  padding: 1rem 1.25rem;
  border-color: rgba(248, 113, 113, 0.4);
  background: rgba(127, 29, 29, 0.35);
}

.card--alert__text {
  margin: 0;
  font-size: 0.875rem;
  color: #fecaca;
}

.btn-back {
  display: inline-flex;
  align-items: center;
  margin-bottom: 1rem;
  padding: 0.5rem 0.9rem;
  font-size: 0.8125rem;
  font-weight: 600;
  color: #cbd5e1;
  background: rgba(30, 41, 59, 0.6);
  border: 1px solid rgba(148, 163, 184, 0.25);
  border-radius: 0.5rem;
  cursor: pointer;
  transition: background 0.15s ease, border-color 0.15s ease, color 0.15s ease;
}

.btn-back:hover {
  background: rgba(51, 65, 85, 0.8);
  border-color: rgba(148, 163, 184, 0.45);
  color: #f8fafc;
}

.card--indicators {
  padding: 1.25rem 1.5rem 1.5rem;
  margin-bottom: 1.25rem;
}

.section-head {
  margin-bottom: 1rem;
}

.section-title {
  margin: 0 0 0.5rem;
  font-size: 1.125rem;
  font-weight: 700;
  color: #f8fafc;
}

.section-title--sm {
  font-size: 1rem;
}

.kpi-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.75rem;
}

@media (min-width: 900px) {
  .kpi-grid {
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 1rem;
  }
}

.kpi-card {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
  padding: 1rem 1.1rem;
  background: rgba(15, 23, 42, 0.55);
  border: 1px solid rgba(148, 163, 184, 0.15);
  border-radius: 0.75rem;
  transition: transform 0.2s ease, box-shadow 0.2s ease, border-color 0.2s ease;
}

.kpi-card:hover {
  transform: translateY(-3px);
  box-shadow: 0 12px 28px rgba(0, 0, 0, 0.35);
  border-color: rgba(56, 189, 248, 0.25);
}

.kpi-card__label {
  font-size: 0.625rem;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: #64748b;
}

.kpi-card__value {
  font-size: 1.25rem;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: #f8fafc;
  line-height: 1.2;
}

.kpi-card__value--muted {
  font-size: 1.05rem;
  font-weight: 600;
  color: #64748b;
}

.kpi-card__value--neg {
  color: #f87171;
}

.kpi-card__delta {
  font-size: 0.75rem;
  font-weight: 600;
}

.kpi-card__deltalabel {
  font-weight: 500;
  color: #64748b;
  margin-left: 0.15rem;
}

.delta--up {
  color: #4ade80;
}

.delta--down {
  color: #f87171;
}

.delta--muted {
  color: #64748b;
}

.delta-price--up {
  color: #f87171;
}

.delta-price--down {
  color: #60a5fa;
}

.kpi-card__hint {
  font-size: 0.625rem;
  line-height: 1.35;
  color: #64748b;
}

.card--table {
  padding: 0;
  overflow: hidden;
  margin-bottom: 1rem;
}

.table-card-head {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 0.5rem 1rem;
  padding: 1rem 1.25rem;
  border-bottom: 1px solid rgba(148, 163, 184, 0.15);
  background: rgba(15, 23, 42, 0.4);
}

.table-card-head .section-title {
  margin: 0;
}

.table-card-head__unit {
  font-size: 0.8125rem;
  font-weight: 600;
  color: #94a3b8;
}

.table-scroll {
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
}

.fin-table {
  width: 100%;
  min-width: 100%;
  border-collapse: collapse;
  font-size: 0.8125rem;
}

.fin-table__th {
  padding: 0.7rem 0.85rem;
  font-weight: 600;
  white-space: nowrap;
  background: #0f172a;
  color: #e2e8f0;
  border-bottom: 1px solid rgba(56, 189, 248, 0.15);
}

.fin-table__th--text {
  text-align: left;
}

.fin-table__period {
  width: 1%;
  white-space: nowrap;
  padding-right: 0.35rem;
}

.fin-table__num-tight-left {
  padding-left: 0.35rem;
}

.fin-table__th--num {
  text-align: right;
  font-variant-numeric: tabular-nums;
}

.fin-table__tr {
  transition: background 0.15s ease;
  background: rgba(30, 41, 59, 0.35);
}

.fin-table__tr:hover {
  background: rgba(51, 65, 85, 0.55);
}

.fin-table__tr--latest {
  background: rgba(56, 189, 248, 0.08);
}

.fin-table__tr--latest:hover {
  background: rgba(56, 189, 248, 0.14);
}

.fin-table__year-band td {
  padding: 0.55rem 0.85rem;
  font-weight: 700;
  font-size: 0.75rem;
  text-align: left;
  color: #cbd5e1;
  background: rgba(15, 23, 42, 0.9);
  border-bottom: 1px solid rgba(148, 163, 184, 0.2);
}

.fin-table__td {
  padding: 0.7rem 0.85rem;
  border-bottom: 1px solid rgba(148, 163, 184, 0.1);
  vertical-align: middle;
}

.fin-table__td--text {
  text-align: left;
  color: #cbd5e1;
  font-weight: 500;
}

.fin-table__td--num {
  text-align: right;
  font-variant-numeric: tabular-nums;
  color: #f1f5f9;
  font-weight: 500;
}

.fin-table__td--empty {
  text-align: center;
  color: #64748b;
  padding: 1.5rem 1rem;
}

.fin-table__neg {
  color: #f87171;
  font-weight: 600;
}

.load-more-wrap {
  text-align: center;
  margin-bottom: 1.5rem;
}

.btn-load-more {
  min-width: 12rem;
  padding: 0.55rem 1.25rem;
  font-size: 0.8125rem;
  font-weight: 600;
  color: #e2e8f0;
  background: rgba(30, 41, 59, 0.8);
  border: 1px solid rgba(148, 163, 184, 0.25);
  border-radius: 9999px;
  cursor: pointer;
  transition: background 0.15s ease, border-color 0.15s ease, transform 0.15s ease;
}

.btn-load-more:hover {
  background: rgba(51, 65, 85, 0.95);
  border-color: rgba(56, 189, 248, 0.35);
  transform: translateY(-1px);
}
</style>

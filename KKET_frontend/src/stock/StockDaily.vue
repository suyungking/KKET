<script setup>
import axios from 'axios'
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import SearchSuggest from '../common/SearchSuggest.vue'
import Sparkline from '../common/Sparkline.vue'
import {
  formatCap,
  formatChange,
  formatWon,
  signClass,
} from '../common/marketFormat.js'

const firstQueryString = (v) => {
  if (v == null) return ''
  const s = Array.isArray(v) ? v[0] : v
  return String(s ?? '').trim()
}

/** 순위 버튼에서 고른 정렬. 비어 있으면 시가총액 큰 순 */
const listSort = ref('')
const SUPPLY_SORTS = ['foreignAmt', 'pensionAmt']

const buildStockListQuery = ({ page = 1, search = '' }) => {
  const q = {}
  if (listSort.value) q.sort = listSort.value
  if (page > 1) q.page = String(page)
  const sv = String(search ?? '').trim()
  if (sv) q.searchValue = sv
  return q
}

const route = useRoute()
const router = useRouter()
const loading = ref(false)
const error = ref('')
const stocks = ref([])
/** 페이지당 건수 (UI 비노출, 고정) */
const PAGE_SIZE = 10
const searchValue = ref('')
const pages = ref({
  pageNo: 1,
  totalPage: 1,
  totalCount: 0,
  startPage: 1,
  endPage: 1,
  prev: false,
  next: false
})

const parseStockListQuery = (raw) => {
  const page = Math.max(1, parseInt(firstQueryString(raw.page), 10) || 1)
  searchValue.value = firstQueryString(raw.searchValue)
  const sort = firstQueryString(raw.sort)
  listSort.value = SUPPLY_SORTS.includes(sort) ? sort : ''
  return page
}

/** 늦게 도착한 이전 응답이 최신 결과를 덮지 않도록 */
let requestSeq = 0

const fetchStocks = async (page = 1) => {
  const seq = ++requestSeq
  loading.value = true
  error.value = ''

  try {
    const { data } = await axios.get('/api/dart/market-list', {
      params: {
        type: 'supply',
        page,
        size: PAGE_SIZE,
        searchValue: searchValue.value,
        sort: listSort.value
      }
    })
    if (seq !== requestSeq) return
    stocks.value = data.list || []
    pages.value = {
      pageNo: data.pageNo,
      totalPage: data.totalPage,
      totalCount: data.totalCount,
      startPage: data.startPage,
      endPage: data.endPage,
      prev: data.prev,
      next: data.next
    }
  } catch (err) {
    if (seq !== requestSeq) return
    error.value = err.message || '일별 수급 목록 조회 실패'
    stocks.value = []
  } finally {
    if (seq === requestSeq) loading.value = false
  }
}

const suggest = ref(null)

const onSearchEnter = () => {
  if (!suggest.value?.tookEnter()) doSearch()
}

const doSearch = () => {
  suggest.value?.close()
  router.replace({
    path: '/stock',
    query: buildStockListQuery({
      page: 1,
      search: searchValue.value
    })
  })
}

const PRESETS = [
  { key: '', label: '시가총액 순' },
  { key: 'foreignAmt', label: '외국인 순매수 상위' },
  { key: 'pensionAmt', label: '연기금 순매수 상위' }
]
const COLUMNS = [
  { key: 'close', label: '종가' },
  { key: 'changeRate', label: '등락' },
  { key: 'marketCap', label: '시가총액' },
  { key: 'foreignAmt', label: '외국인(5일)' },
  { key: 'pensionAmt', label: '연기금(5일)' }
]

const applySort = (key) => {
  listSort.value = key
  router.replace({
    path: '/stock',
    query: buildStockListQuery({ page: 1, search: searchValue.value })
  })
}

/** 지금 정렬에 쓰인 열 */
const sortedColumn = computed(() => listSort.value || 'marketCap')

const baseDate = computed(() => stocks.value[0]?.baseDate ?? '')

const formatAmount = (v) => {
  if (v == null) return '—'
  const eok = v / 1e8
  const abs = Math.abs(eok)
  const sign = v > 0 ? '+' : v < 0 ? '-' : ''
  if (abs >= 10000) return `${sign}${(abs / 10000).toFixed(2)}조`
  return `${sign}${abs.toLocaleString('ko-KR', { maximumFractionDigits: abs < 10 ? 1 : 0 })}억`
}

const movePage = (page) => {
  const tp = pages.value.totalPage || 1
  if (page < 1 || page > tp) return
  router.replace({
    path: '/stock',
    query: buildStockListQuery({
      page,
      search: searchValue.value
    })
  })
}

const moveDetail = (item) => {
  if (!item?.stockCode) return

  router.push({
    name: 'dailyDetail',
    params: { stockCode: item.stockCode },
    query: item.stockName ? { stockName: item.stockName } : {}
  })
}

const pageRange = computed(() => {
  const range = []
  for (let i = pages.value.startPage; i <= pages.value.endPage; i += 1) {
    range.push(i)
  }
  return range
})

const paddedStockCode = (code) => {
  if (code == null) return ''
  const t = String(code).trim()
  if (/^\d+$/.test(t) && t.length > 0 && t.length < 6) return t.padStart(6, '0')
  return t
}

watch(
  () => ({ name: route.name, query: route.query }),
  ({ name, query }) => {
    if (name !== 'stockDaily') return
    const page = parseStockListQuery(query)
    fetchStocks(page)
  },
  { immediate: true, deep: true }
)
</script>

<template>
  <section class="sd-page">
    <div class="sd-inner">
      <header class="sd-hero">
        <h1 class="sd-title">일별 수급 종목</h1>
        <p class="sd-sub">
          종목을 선택하면 기간별 수급 지표를 조회할 수 있습니다.
        </p>

        <div class="sd-search-shell" role="search">
          <span class="sd-search-icon" aria-hidden="true">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
              <path
                d="M10.5 18a7.5 7.5 0 1 1 0-15 7.5 7.5 0 0 1 0 15Z"
                stroke="currentColor"
                stroke-width="2"
                stroke-linecap="round"
              />
              <path d="M16.5 16.5 21 21" stroke="currentColor" stroke-width="2" stroke-linecap="round" />
            </svg>
          </span>
          <input
            v-model="searchValue"
            type="search"
            class="sd-search-input"
            placeholder="종목명 또는 코드를 입력해 보세요"
            aria-label="종목 검색"
            autocomplete="off"
            @input="suggest.onInput($event.target.value)"
            @keydown="suggest.onKeydown($event)"
            @keyup.enter="onSearchEnter"
            @blur="suggest.close()"
          />
          <button type="button" class="sd-search-btn" @click="doSearch">검색</button>
          <SearchSuggest ref="suggest" url="/api/stock/daily/stocks" @pick="moveDetail" />
        </div>
      </header>

      <div class="sd-presets" role="group" aria-label="순위 보기">
        <button
          v-for="p in PRESETS"
          :key="p.key"
          type="button"
          class="sd-preset"
          :class="{ 'sd-preset--on': listSort === p.key }"
          :aria-pressed="listSort === p.key"
          @click="applySort(p.key)"
        >
          {{ p.label }}
        </button>
      </div>

      <div class="sd-table-card">
        <div v-if="pages.totalCount > 0" class="sd-table-toolbar">
          <span class="sd-basis">
            기준일 {{ baseDate || '—' }} · 순매수 금액은 추정치
          </span>
          <span class="sd-stat">
            총 <strong>{{ pages.totalCount.toLocaleString('ko-KR') }}</strong>건
            <span class="sd-stat__sep">·</span>
            {{ pages.pageNo }} / {{ pages.totalPage || 1 }} 페이지
          </span>
        </div>

        <p v-if="error" class="sd-error">{{ error }}</p>

        <div v-if="!error" class="sd-table-wrap" :class="{ 'sd-table-wrap--loading': loading && stocks.length > 0 }">
          <table class="sd-table">
            <thead>
              <tr>
                <th class="sd-th sd-th--name">종목</th>
                <th
                  v-for="c in COLUMNS"
                  :key="c.key"
                  class="sd-th sd-th--value"
                  :class="{ 'sd-th--sorted': sortedColumn === c.key }"
                >
                  {{ c.label }}
                </th>
                <th class="sd-th sd-th--value">주가 20일</th>
              </tr>
            </thead>
            <tbody>
              <tr v-if="loading && stocks.length === 0">
                <td :colspan="COLUMNS.length + 2" class="sd-td sd-td--info">데이터를 불러오는 중입니다.</td>
              </tr>
              <tr v-for="item in stocks" :key="item.stockCode" class="sd-tr">
                <td class="sd-td sd-td--name">
                  <button type="button" class="sd-name-link" @click="moveDetail(item)">
                    {{ item.stockName }}
                  </button>
                  <small class="sd-sub-info">{{ paddedStockCode(item.stockCode) }}</small>
                </td>
                <td class="sd-td sd-td--value">{{ formatWon(item.close) }}</td>
                <td class="sd-td sd-td--value">
                  <span :class="signClass(item.changeRate)">{{ formatChange(item.changeRate) }}</span>
                </td>
                <td class="sd-td sd-td--value">{{ formatCap(item.marketCap) }}</td>
                <td class="sd-td sd-td--value">
                  <span :class="signClass(item.foreignAmt)">{{ formatAmount(item.foreignAmt) }}</span>
                </td>
                <td class="sd-td sd-td--value">
                  <span :class="signClass(item.pensionAmt)">{{ formatAmount(item.pensionAmt) }}</span>
                </td>
                <td class="sd-td sd-td--value"><Sparkline :values="item.spark" /></td>
              </tr>
              <tr v-if="stocks.length === 0 && !loading">
                <td :colspan="COLUMNS.length + 2" class="sd-td sd-td--empty">조회 가능한 종목이 없습니다.</td>
              </tr>
            </tbody>
          </table>
        </div>

        <nav v-if="!error && pages.totalPage > 0" class="sd-pagination" aria-label="페이지 이동">
          <button
            type="button"
            class="sd-page-btn"
            :disabled="!pages.prev"
            @click="movePage(pages.startPage - 1)"
          >
            이전
          </button>
          <button
            v-for="n in pageRange"
            :key="n"
            type="button"
            class="sd-page-btn"
            :class="{ 'sd-page-btn--active': pages.pageNo === n }"
            @click="movePage(n)"
          >
            {{ n }}
          </button>
          <button
            type="button"
            class="sd-page-btn"
            :disabled="!pages.next"
            @click="movePage(pages.endPage + 1)"
          >
            다음
          </button>
        </nav>
      </div>
    </div>
  </section>
</template>

<style scoped>
.sd-page {
  min-height: 100vh;
  background: #121214;
  color: #f4f4f5;
  padding: clamp(1.5rem, 4vw, 2.75rem) clamp(1rem, 3vw, 1.5rem) 3rem;
  box-sizing: border-box;
}

.sd-inner {
  max-width: 1080px;
  margin: 0 auto;
}

.sd-hero {
  text-align: center;
  margin-bottom: clamp(1.75rem, 4vw, 2.5rem);
}

.sd-hero-top {
  text-align: left;
  margin-bottom: 0.85rem;
}



.sd-title {
  margin: 0 0 0.5rem;
  font-size: clamp(1.65rem, 4vw, 2.125rem);
  font-weight: 800;
  letter-spacing: -0.03em;
  color: #f4f4f5;
}

.sd-sub {
  margin: 0 0 1.75rem;
  font-size: 0.9375rem;
  line-height: 1.55;
  color: #9a9aa3;
  max-width: 28rem;
  margin-left: auto;
  margin-right: auto;
}

.sd-search-shell {
  position: relative;
  display: flex;
  align-items: stretch;
  max-width: 36rem;
  margin: 0 auto;
  background: #1b1b1f;
  border-radius: 9999px;
  box-shadow: 0 4px 24px rgba(15, 23, 42, 0.06);
  border: 1px solid rgba(148, 163, 184, 0.25);
  padding: 0.2rem 0.25rem 0.2rem 1rem;
  gap: 0.35rem;
}

.sd-search-icon {
  display: flex;
  align-items: center;
  color: #7c7c86;
  flex-shrink: 0;
}

.sd-search-input {
  flex: 1;
  min-width: 0;
  border: none;
  outline: none;
  font-size: 0.9375rem;
  color: #f4f4f5;
  background: transparent;
  padding: 0.65rem 0.25rem;
}

.sd-search-input::placeholder {
  color: #7c7c86;
}

.sd-search-btn {
  flex-shrink: 0;
  padding: 0.65rem 1.35rem;
  font-size: 0.9375rem;
  font-weight: 700;
  color: #fff;
  background: #2563eb;
  border: none;
  border-radius: 9999px;
  cursor: pointer;
  transition: background 0.15s ease, transform 0.1s ease;
}

.sd-search-btn:hover {
  background: #1d4ed8;
}

.sd-search-btn:active {
  transform: scale(0.98);
}

.sd-table-card {
  background: #1b1b1f;
  border-radius: 1rem;
  border: 1px solid rgba(148, 163, 184, 0.2);
  box-shadow: 0 8px 32px rgba(15, 23, 42, 0.06);
  overflow: hidden;
}

.sd-table-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: 0.75rem 1rem;
  padding: 0.85rem 1.25rem;
  background: #232328;
  border-bottom: 1px solid #2e2e34;
}

.sd-stat {
  font-size: 0.8125rem;
  color: #9a9aa3;
}

.sd-stat strong {
  color: #f4f4f5;
  font-weight: 700;
}

.sd-stat__sep {
  margin: 0 0.35rem;
  color: #52525b;
}

.sd-error {
  margin: 1rem 1.25rem;
  padding: 0.75rem 1rem;
  border-radius: 0.5rem;
  background: #3a1d20;
  color: #f87171;
  font-size: 0.875rem;
}

.sd-table-wrap {
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
}

.sd-table-wrap--loading {
  opacity: 0.72;
  transition: opacity 0.15s ease;
}

.sd-table {
  width: 100%;
  min-width: 560px;
  border-collapse: collapse;
  font-size: 0.875rem;
}

.sd-th {
  padding: 0.85rem 1rem;
  text-align: center;
  font-weight: 700;
  font-size: 0.8125rem;
  letter-spacing: 0.02em;
  color: #fff;
  background: #26262c;
  border-bottom: 2px solid #2e2e34;
  white-space: nowrap;
}

.sd-th--num {
  width: 4.5rem;
}

.sd-th--name {
  min-width: 12rem;
}

.sd-td {
  padding: 0.85rem 1rem;
  text-align: center;
  border-bottom: 1px solid #2e2e34;
  vertical-align: middle;
  color: #d4d4d8;
}

.sd-tr:nth-child(even) .sd-td {
  background: #232328;
}

.sd-tr:hover .sd-td {
  background: #2a2a30;
}

.sd-td--num {
  font-variant-numeric: tabular-nums;
  color: #9a9aa3;
  font-weight: 500;
}

.sd-td--name {
  text-align: center;
}

.sd-td--info,
.sd-td--empty {
  padding: 2rem 1rem !important;
  color: #9a9aa3;
}

.sd-badge {
  display: inline-block;
  padding: 0.25rem 0.6rem;
  font-size: 0.75rem;
  font-weight: 600;
  border-radius: 0.375rem;
  line-height: 1.3;
}

.sd-badge--code {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  background: #2a2a30;
  color: #d4d4d8;
  border: 1px solid #2e2e34;
}

.sd-badge--market {
  background: #25254a;
  color: #a5b4fc;
  border: 1px solid #3a3a70;
}

.sd-name-link {
  border: none;
  padding: 0;
  margin: 0 auto;
  background: none;
  font: inherit;
  font-weight: 600;
  color: #60a5fa;
  cursor: pointer;
  text-align: center;
  display: inline-block;
  max-width: 100%;
}

.sd-name-link:hover {
  text-decoration: underline;
  color: #93c5fd;
}

.sd-pagination {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: 0.4rem;
  padding: 1.15rem 1rem 1.35rem;
  border-top: 1px solid #2e2e34;
  background: #232328;
}

.sd-page-btn {
  min-width: 2.5rem;
  padding: 0.45rem 0.65rem;
  font-size: 0.8125rem;
  font-weight: 600;
  /* 전역 button 스타일 등에 묻히지 않도록 명시 */
  color: #f4f4f5;
  background: #1b1b1f;
  border: 1px solid #3f3f46;
  border-radius: 0.4rem;
  cursor: pointer;
  appearance: none;
  -webkit-appearance: none;
  transition:
    background 0.12s ease,
    border-color 0.12s ease,
    color 0.12s ease;
}

.sd-page-btn:hover:not(:disabled):not(.sd-page-btn--active) {
  border-color: #63636b;
  background: #232328;
  color: #f4f4f5;
}

.sd-page-btn:focus-visible:not(.sd-page-btn--active) {
  outline: 2px solid #2563eb;
  outline-offset: 2px;
  color: #f4f4f5;
}

.sd-page-btn:disabled {
  color: #7c7c86;
  background: #2a2a30;
  border-color: #2e2e34;
  cursor: not-allowed;
  opacity: 1;
}

.sd-page-btn--active {
  background: #2563eb;
  border-color: #2563eb;
  color: #fff;
}

.sd-page-btn--active:hover:not(:disabled) {
  background: #1d4ed8;
  border-color: #1d4ed8;
  color: #fff;
}

.sd-page-btn--active:focus-visible {
  outline: 2px solid #1e40af;
  outline-offset: 2px;
  color: #fff;
}

.sd-presets {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin-bottom: 0.85rem;
}

.sd-preset {
  padding: 0.45rem 0.95rem;
  border: 1px solid #3f3f46;
  border-radius: 9999px;
  background: #1b1b1f;
  font-size: 0.8125rem;
  color: #d4d4d8;
  cursor: pointer;
}

.sd-preset:hover {
  border-color: #71717a;
}

.sd-preset--on,
.sd-preset--on:hover {
  border-color: #f4f4f5;
  background: #f4f4f5;
  color: #18181b;
  font-weight: 700;
}

.sd-th--value,
.sd-td--value {
  text-align: right;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}

.sd-td--name,
.sd-th--name {
  text-align: left;
  padding-left: 1.5rem;
}

.sd-td--name .sd-name-link {
  font-weight: 700;
}

.sd-sub-info {
  display: block;
  margin-top: 0.15rem;
  font-size: 0.75rem;
  color: #9a9aa3;
}

.sd-up {
  color: #f87171;
}

.sd-down {
  color: #60a5fa;
}

.sd-basis {
  font-size: 0.75rem;
  color: #9a9aa3;
}

.sd-th.sd-th--value {
  color: #9a9aa3;
}

.sd-th.sd-th--sorted {
  color: #fff;
  font-weight: 700;
}
</style>

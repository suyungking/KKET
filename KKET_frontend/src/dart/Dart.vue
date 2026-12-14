<script setup>
import axios from 'axios'
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import DartCondition from './DartCondition.vue'
import SearchSuggest from '../common/SearchSuggest.vue'
import {
  formatCap,
  formatChange,
  formatWon,
  signClass,
} from '../common/marketFormat.js'
import {
  MAX_COMPARE,
  clearCompare,
  compareList,
  isCompared,
  removeCompare,
  toggleCompare,
} from '../compare/compareStore.js'

/** 목록 API 쿼리와 동일한 조건 키 — URL에 붙여 상세→목록 복귀 시 상태 유지 */
const CONDITION_PARAM_KEYS = [
  'perMin',
  'perMax',
  'pbrMin',
  'pbrMax',
  'roeMin',
  'roeMax',
  'debtRatioMin',
  'debtRatioMax',
  'revenueGrowthMin',
  'revenueGrowthMax',
  'netIncomeGrowthMin',
  'netIncomeGrowthMax',
  'supplyInvestors',
  'supplyDays',
  'supplyAmountMin',
  'supplyStreakMin',
  'supplySort'
]
const SUPPLY_INVESTOR_KEYS = ['foreign', 'pension', 'person']
/** 숫자가 아닌 조건 값 */
const TEXT_PARAM_KEYS = ['supplyInvestors', 'supplySort']

const firstQueryString = (v) => {
  if (v == null) return ''
  const s = Array.isArray(v) ? v[0] : v
  return String(s ?? '').trim()
}

const buildListQuery = ({ page = 1, search = '', condition = null }) => {
  const q = {}
  if (page > 1) q.page = String(page)
  const sv = String(search ?? '').trim()
  if (sv) q.searchValue = sv
  if (condition && typeof condition === 'object') {
    CONDITION_PARAM_KEYS.forEach((k) => {
      const val = condition[k]
      if (val != null && val !== '') q[k] = String(val)
    })
  }
  return q
}

const loading = ref(false)
const error = ref('')
const companies = ref([])
const route = useRoute()
const router = useRouter()
const showConditionModal = ref(false)
const appliedCondition = ref(null)
const pages = ref({
  pageNo: 1,
  totalPage: 1,
  totalCount: 0,
  startPage: 1,
  endPage: 1,
  prev: false,
  next: false
})
const PAGE_SIZE = 10
const searchValue = ref('')

const parseListQuery = (raw) => {
  const page = Math.max(1, parseInt(firstQueryString(raw.page), 10) || 1)
  searchValue.value = firstQueryString(raw.searchValue)
  const cond = {}
  CONDITION_PARAM_KEYS.forEach((k) => {
    const s = firstQueryString(raw[k])
    if (s === '') return
    if (TEXT_PARAM_KEYS.includes(k)) {
      cond[k] = s
      return
    }
    const n = Number(s)
    if (!Number.isNaN(n)) cond[k] = n
  })
  // 지원하지 않는 투자자(예전 주소의 기관 등)는 제외
  if (cond.supplyInvestors) {
    const known = cond.supplyInvestors.split(',').filter((k) => SUPPLY_INVESTOR_KEYS.includes(k))
    if (known.length) cond.supplyInvestors = known.join(',')
    else delete cond.supplyInvestors
  }
  appliedCondition.value = Object.keys(cond).length ? cond : null
  return page
}

const hasCondition = computed(() => {
  const c = appliedCondition.value
  return c != null && typeof c === 'object' && Object.keys(c).length > 0
})

const buildCompaniesParams = (page = 1) => {
  const params = new URLSearchParams()
  params.set('page', String(page))
  params.set('size', String(PAGE_SIZE))
  if (searchValue.value) params.set('searchValue', searchValue.value)
  const cond = appliedCondition.value
  if (cond && typeof cond === 'object') {
    Object.entries(cond).forEach(([key, value]) => {
      if (value != null && value !== '') params.set(key, String(value))
    })
  }
  return params.toString()
}

/** 늦게 도착한 이전 응답이 최신 결과를 덮지 않도록 */
let requestSeq = 0

const fetchCompanies = async (page = 1) => {
  const seq = ++requestSeq
  loading.value = true
  error.value = ''
  try {
    const query = buildCompaniesParams(page)
    const res = appliedCondition.value
      ? await axios.get(`/api/dart/companies?${query}`)
      : await axios.get('/api/dart/market-list', {
          params: {
            type: 'fin',
            page,
            size: PAGE_SIZE,
            searchValue: searchValue.value,
          },
        })
    if (seq !== requestSeq) return
    companies.value = res.data.list || []
    pages.value = {
      pageNo: res.data.pageNo,
      totalPage: res.data.totalPage,
      totalCount: res.data.totalCount,
      startPage: res.data.startPage,
      endPage: res.data.endPage,
      prev: res.data.prev,
      next: res.data.next
    }
  } catch (err) {
    if (seq !== requestSeq) return
    error.value = err.message || '조회 실패'
    companies.value = []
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
    path: '/dart',
    query: buildListQuery({
      page: 1,
      search: searchValue.value,
      condition: appliedCondition.value
    })
  })
}

const movePage = (page) => {
  const tp = pages.value.totalPage || 1
  if (page < 1 || page > tp) return
  router.replace({
    path: '/dart',
    query: buildListQuery({
      page,
      search: searchValue.value,
      condition: appliedCondition.value
    })
  })
}

const moveDetail = (item) => {
  if (!item?.corpCode) return

  router.push({
    path: `/dart/${item.corpCode}`,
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

const formatMarketBadge = (m) => {
  if (m == null || String(m).trim() === '') return '—'
  const u = String(m).trim().toUpperCase()
  if (u === 'KOSPI') return '코스피'
  if (u === 'KOSDAQ') return '코스닥'
  if (u === 'KONEX') return '코넥스'
  return String(m).trim()
}

const paddedStockCode = (code) => {
  if (code == null) return ''
  const t = String(code).trim()
  if (/^\d+$/.test(t) && t.length > 0 && t.length < 6) return t.padStart(6, '0')
  return t
}

const SUPPLY_COLUMNS = [
  { key: 'foreign', label: '외국인', sortable: true },
  { key: 'pension', label: '연기금', sortable: true },
  { key: 'person', label: '개인' }
]

const selectedInvestors = computed(() =>
  String(appliedCondition.value?.supplyInvestors ?? '').split(',').filter(Boolean)
)

/** 외국인·연기금은 항상, 개인은 조건으로 골랐을 때만 */
const supplyColumns = computed(() =>
  SUPPLY_COLUMNS.filter((c) => c.sortable || selectedInvestors.value.includes(c.key))
)

const columnCount = computed(() => (hasCondition.value ? 5 + supplyColumns.value.length : 8))

const supplyBaseDate = computed(() => companies.value[0]?.supplyBaseDate ?? '')

const toggleSort = (key) => {
  const next = { ...appliedCondition.value }
  if (next.supplySort === key) delete next.supplySort
  else next.supplySort = key
  router.replace({
    path: '/dart',
    query: buildListQuery({ page: 1, search: searchValue.value, condition: next })
  })
}

const formatRatio = (v, digits = 2) => (v == null ? '—' : Number(v).toFixed(digits))

const formatAmount = (v) => {
  if (v == null) return '—'
  const eok = v / 1e8
  const abs = Math.abs(eok)
  const sign = v > 0 ? '+' : v < 0 ? '-' : ''
  if (abs >= 10000) return `${sign}${(abs / 10000).toFixed(2)}조`
  const digits = abs < 0.1 ? 2 : abs < 10 ? 1 : 0
  return `${sign}${abs.toLocaleString('ko-KR', { maximumFractionDigits: digits })}억`
}

const amountClass = (v) => (v > 0 ? 'sd-up' : v < 0 ? 'sd-down' : '')

const LIST_COLUMNS = [
  { key: 'close', label: '종가' },
  { key: 'changeRate', label: '등락' },
  { key: 'marketCap', label: '시가총액' },
]
const RATIO_COLUMNS = [
  { key: 'per', label: 'PER' },
  { key: 'pbr', label: 'PBR' },
  { key: 'roe', label: 'ROE(%)' },
]

const listBaseDate = computed(() => companies.value[0]?.baseDate ?? '')

const openCondition = () => {
  showConditionModal.value = true
}

const onConditionApply = (cond) => {
  showConditionModal.value = false
  const hasKeys = cond && typeof cond === 'object' && Object.keys(cond).length > 0
  const sort = appliedCondition.value?.supplySort
  if (hasKeys && sort) cond.supplySort = sort
  router.replace({
    path: '/dart',
    query: buildListQuery({
      page: 1,
      search: searchValue.value,
      condition: hasKeys ? cond : null
    })
  })
}

const onConditionCancel = () => {
  showConditionModal.value = false
}

const clearCondition = () => {
  router.replace({
    path: '/dart',
    query: buildListQuery({
      page: 1,
      search: searchValue.value,
      condition: null
    })
  })
}

watch(
  () => ({ name: route.name, query: route.query }),
  ({ name, query }) => {
    if (name !== 'dart') return
    const page = parseListQuery(query)
    fetchCompanies(page)
  },
  { immediate: true, deep: true }
)
</script>

<template>
  <section class="sd-page">
    <div class="sd-inner">
      <header class="sd-hero">
        <h1 class="sd-title">DART 재무 종목</h1>
        <p class="sd-sub">
          재무 지표와 조건 스크리너를 활용해 원하는 종목을 찾아보세요.
        </p>

        <div class="sd-search-row">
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
            <SearchSuggest ref="suggest" url="/api/dart/companies" @pick="moveDetail" />
          </div>
          <div class="sd-hero-actions">
            <button type="button" class="sd-secondary-btn" @click="openCondition">조건</button>
            <button
              v-if="hasCondition"
              type="button"
              class="sd-secondary-btn sd-secondary-btn--danger"
              @click="clearCondition"
            >
              조건 해제
            </button>
          </div>
        </div>
      </header>

      <DartCondition
        :show="showConditionModal"
        :initial-condition="appliedCondition"
        @apply="onConditionApply"
        @cancel="onConditionCancel"
      />

      <div class="sd-table-card">
        <div v-if="pages.totalCount > 0 || hasCondition" class="sd-table-toolbar">
          <span v-if="hasCondition" class="sd-condition-chip">조건 스크리너 적용 중</span>
          <span v-if="hasCondition && supplyBaseDate" class="sd-basis">
            수급 기준일 {{ supplyBaseDate }} · 최근 {{ appliedCondition.supplyDays || 20 }}거래일 · 금액은 추정치
          </span>
          <span v-if="!hasCondition && listBaseDate" class="sd-basis">
            기준일 {{ listBaseDate }} · 시가총액 순
          </span>
          <span v-if="loading" class="sd-basis">조회 중… (최대 15초)</span>
          <span class="sd-toolbar-spacer" />
          <span v-if="pages.totalCount > 0" class="sd-stat">
            총 <strong>{{ pages.totalCount.toLocaleString('ko-KR') }}</strong>건
            <span class="sd-stat__sep">·</span>
            {{ pages.pageNo }} / {{ pages.totalPage || 1 }} 페이지
          </span>
        </div>

        <p v-if="error" class="sd-error">{{ error }}</p>

        <div v-if="!error" class="sd-table-wrap" :class="{ 'sd-table-wrap--loading': loading && companies.length > 0 }">
          <table class="sd-table sd-table--screen">
            <thead>
              <tr>
                <th class="sd-th sd-th--check">비교</th>
                <th class="sd-th sd-th--name">종목</th>
                <template v-if="!hasCondition">
                  <th
                    v-for="c in [...LIST_COLUMNS, ...RATIO_COLUMNS]"
                    :key="c.key"
                    class="sd-th sd-th--value"
                  >
                    {{ c.label }}
                  </th>
                </template>
                <template v-if="hasCondition">
                  <th class="sd-th sd-th--value">PER</th>
                  <th class="sd-th sd-th--value">PBR</th>
                  <th class="sd-th sd-th--value">ROE(%)</th>
                  <th
                    v-for="(c, i) in supplyColumns"
                    :key="c.key"
                    class="sd-th sd-th--value"
                    :class="{ 'sd-col--split': i === 0 }"
                  >
                    <button
                      v-if="c.sortable"
                      type="button"
                      class="sd-sort"
                      :class="{ 'sd-sort--on': appliedCondition.supplySort === c.key }"
                      :title="`${c.label} 순매수 큰 순으로 정렬`"
                      @click="toggleSort(c.key)"
                    >
                      {{ c.label }} 순매수 {{ appliedCondition.supplySort === c.key ? '▼' : '↕' }}
                    </button>
                    <template v-else>{{ c.label }} 순매수</template>
                  </th>
                </template>
              </tr>
            </thead>
            <tbody>
              <tr v-if="loading && companies.length === 0">
                <td :colspan="columnCount" class="sd-td sd-td--info">데이터를 불러오는 중입니다.</td>
              </tr>
              <tr
                v-for="(item, idx) in companies"
                :key="`${item.corpCode ?? ''}-${item.stockCode ?? ''}-${idx}`"
                class="sd-tr"
              >
                <td class="sd-td sd-td--check">
                  <input
                    type="checkbox"
                    :checked="isCompared(item.stockCode)"
                    :disabled="!isCompared(item.stockCode) && compareList.length >= MAX_COMPARE"
                    :aria-label="`${item.stockName} 비교에 담기`"
                    @change="toggleCompare(item)"
                  />
                </td>
                <td class="sd-td sd-td--name">
                  <button type="button" class="sd-name-link" @click="moveDetail(item)">
                    {{ item.stockName }}
                  </button>
                  <small class="sd-sub-info">
                    {{ paddedStockCode(item.stockCode) }}
                  </small>
                </td>
                <template v-if="!hasCondition">
                  <td class="sd-td sd-td--value">
                    <span :class="signClass(item.changeRate)">{{ formatWon(item.close) }}</span>
                  </td>
                  <td class="sd-td sd-td--value">
                    <span :class="signClass(item.changeRate)">{{ formatChange(item.changeRate) }}</span>
                  </td>
                  <td class="sd-td sd-td--value">{{ formatCap(item.marketCap) }}</td>
                  <td class="sd-td sd-td--value">{{ formatRatio(item.per) }}</td>
                  <td class="sd-td sd-td--value">{{ formatRatio(item.pbr) }}</td>
                  <td class="sd-td sd-td--value">{{ formatRatio(item.roe) }}</td>
                </template>
                <template v-if="hasCondition">
                  <td class="sd-td sd-td--value">{{ formatRatio(item.per) }}</td>
                  <td class="sd-td sd-td--value">{{ formatRatio(item.pbr) }}</td>
                  <td class="sd-td sd-td--value">{{ formatRatio(item.roe) }}</td>
                  <td
                    v-for="(c, i) in supplyColumns"
                    :key="c.key"
                    class="sd-td sd-td--value sd-td--amount"
                    :class="{ 'sd-col--split': i === 0 }"
                  >
                    <span :class="amountClass(item[`${c.key}Amt`])">{{ formatAmount(item[`${c.key}Amt`]) }}</span>
                    <small v-if="item[`${c.key}Streak`] >= 2" class="sd-streak">
                      {{ item[`${c.key}Streak`] }}일 연속
                    </small>
                  </td>
                </template>
              </tr>
              <tr v-if="companies.length === 0 && !loading">
                <td :colspan="columnCount" class="sd-td sd-td--empty">검색 결과가 없습니다.</td>
              </tr>
            </tbody>
          </table>
        </div>

        <div v-if="compareList.length" class="sd-compare-bar">
          <span class="sd-compare-bar__label">비교 {{ compareList.length }}/{{ MAX_COMPARE }}</span>
          <button
            v-for="s in compareList"
            :key="s.stockCode"
            type="button"
            class="sd-compare-chip"
            :aria-label="`${s.stockName} 빼기`"
            @click="removeCompare(s.stockCode)"
          >
            {{ s.stockName }} ×
          </button>
          <span class="sd-toolbar-spacer" />
          <button type="button" class="sd-compare-clear" @click="clearCompare">비우기</button>
          <button
            type="button"
            class="sd-compare-go"
            :disabled="compareList.length < 2"
            @click="router.push({ name: 'compare' })"
          >
            {{ compareList.length < 2 ? '2개 이상 고르세요' : '비교하기' }}
          </button>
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

.sd-search-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: 0.65rem 0.85rem;
  max-width: 52rem;
  margin: 0 auto;
}

.sd-search-shell {
  position: relative;
  display: flex;
  align-items: stretch;
  flex: 1 1 16rem;
  min-width: 0;
  max-width: 36rem;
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

.sd-hero-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: 0.5rem;
  flex-shrink: 0;
}

.sd-secondary-btn {
  padding: 0.5rem 1.15rem;
  font-size: 0.875rem;
  font-weight: 600;
  border-radius: 9999px;
  border: 1px solid #3f3f46;
  background: #1b1b1f;
  color: #d4d4d8;
  cursor: pointer;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
  transition: background 0.12s ease, border-color 0.12s ease;
}

.sd-secondary-btn:hover {
  background: #232328;
  border-color: #63636b;
}

.sd-secondary-btn--danger {
  background: #3a1d20;
  border-color: #6b2b31;
  color: #f87171;
}

.sd-secondary-btn--danger:hover {
  background: #4a2226;
}

.sd-th--check,
.sd-td--check {
  width: 3.5rem;
}

.sd-td--check input {
  width: 16px;
  height: 16px;
  accent-color: #2563eb;
  cursor: pointer;
}

.sd-compare-bar {
  position: sticky;
  bottom: 0;
  z-index: 10;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
  padding: 0.75rem 1.25rem;
  background: #232328;
  border-top: 1px solid #3f3f46;
}

.sd-compare-bar__label {
  font-size: 0.8125rem;
  font-weight: 700;
  color: #f4f4f5;
}

.sd-compare-chip,
.sd-compare-clear {
  padding: 0.3rem 0.65rem;
  border: 1px solid #3f3f46;
  border-radius: 9999px;
  background: #1b1b1f;
  font-size: 0.75rem;
  color: #d4d4d8;
  cursor: pointer;
}

.sd-compare-go {
  padding: 0.45rem 1rem;
  border: 0;
  border-radius: 8px;
  background: #2563eb;
  font-size: 0.8125rem;
  font-weight: 700;
  color: #fff;
  cursor: pointer;
}

.sd-compare-go:disabled {
  background: #34343b;
  color: #9a9aa3;
  cursor: default;
}

.sd-table-card {
  background: #1b1b1f;
  border-radius: 1rem;
  border: 1px solid rgba(148, 163, 184, 0.2);
  box-shadow: 0 8px 32px rgba(15, 23, 42, 0.06);
  overflow: clip;
}

.sd-table-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem 1rem;
  padding: 0.85rem 1.25rem;
  background: #232328;
  border-bottom: 1px solid #2e2e34;
}

.sd-toolbar-spacer {
  flex: 1;
  min-width: 0;
}

.sd-condition-chip {
  font-size: 0.75rem;
  font-weight: 600;
  color: #a5b4fc;
  background: #25254a;
  padding: 0.35rem 0.75rem;
  border-radius: 9999px;
  border: 1px solid #3a3a70;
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

.sd-th--value,
.sd-td--value {
  text-align: right;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}

/* 스크리너 결과: 숫자를 크게, 재무와 수급을 구분 */
.sd-table--screen .sd-th {
  font-size: 0.875rem;
}

.sd-table--screen .sd-td {
  font-size: 0.9375rem;
  color: #f4f4f5;
}

.sd-table--screen .sd-th--name,
.sd-table--screen .sd-td--name {
  text-align: left;
  padding-left: 1.5rem;
}

.sd-table--screen .sd-name-link {
  font-size: 0.9375rem;
  font-weight: 700;
}

.sd-table--screen .sd-td--amount {
  font-weight: 700;
}

.sd-col--split {
  border-left: 1px solid #3f3f46;
}

.sd-sub-info {
  display: block;
  margin-top: 0.15rem;
  font-size: 0.75rem;
  color: #9a9aa3;
}

.sd-sort {
  border: 0;
  background: none;
  padding: 0;
  font: inherit;
  color: inherit;
  cursor: pointer;
}

.sd-sort--on {
  color: #fff;
  font-weight: 700;
}

.sd-up {
  color: #f87171;
}

.sd-down {
  color: #60a5fa;
}

.sd-streak {
  display: block;
  margin-top: 0.15rem;
  font-size: 0.75rem;
  font-weight: 500;
  color: #facc15;
}

.sd-basis {
  font-size: 0.75rem;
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
  color: #f4f4f5;
  cursor: pointer;
  text-align: center;
  display: inline-block;
  max-width: 100%;
}

.sd-name-link:hover {
  text-decoration: underline;
  color: #fff;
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
</style>

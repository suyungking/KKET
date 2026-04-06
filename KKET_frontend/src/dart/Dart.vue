<script setup>
import axios from 'axios'
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import DartCondition from './DartCondition.vue'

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
  'netIncomeGrowthMax'
]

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
    const n = Number(s)
    if (!Number.isNaN(n)) cond[k] = n
  })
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

const fetchCompanies = async (page = 1) => {
  loading.value = true
  error.value = ''
  try {
    const query = buildCompaniesParams(page)
    const res = await axios.get(`/api/dart/companies?${query}`)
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
    error.value = err.message || '조회 실패'
    companies.value = []
  } finally {
    loading.value = false
  }
}

const doSearch = () => {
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

const openCondition = () => {
  showConditionModal.value = true
}

const onConditionApply = (cond) => {
  showConditionModal.value = false
  const hasKeys = cond && typeof cond === 'object' && Object.keys(cond).length > 0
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
        <div class="sd-hero-top">
          <button
            type="button"
            class="sd-back-home"
            aria-label="홈 대시보드로 이동"
            @click="router.push({ name: 'home' })"
          >
            ← 이전
          </button>
        </div>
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
              @keyup.enter="doSearch"
            />
            <button type="button" class="sd-search-btn" @click="doSearch">검색</button>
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
          <span v-else class="sd-toolbar-spacer" />
          <span v-if="pages.totalCount > 0" class="sd-stat">
            총 <strong>{{ pages.totalCount.toLocaleString('ko-KR') }}</strong>건
            <span class="sd-stat__sep">·</span>
            {{ pages.pageNo }} / {{ pages.totalPage || 1 }} 페이지
          </span>
        </div>

        <p v-if="error" class="sd-error">{{ error }}</p>

        <div v-if="!error" class="sd-table-wrap" :class="{ 'sd-table-wrap--loading': loading && companies.length > 0 }">
          <table class="sd-table">
            <thead>
              <tr>
                <th class="sd-th sd-th--num">번호</th>
                <th class="sd-th">종목코드</th>
                <th class="sd-th sd-th--name">종목명</th>
                <th class="sd-th">시장</th>
              </tr>
            </thead>
            <tbody>
              <tr v-if="loading && companies.length === 0">
                <td colspan="4" class="sd-td sd-td--info">데이터를 불러오는 중입니다.</td>
              </tr>
              <tr
                v-for="(item, idx) in companies"
                :key="`${item.corpCode ?? ''}-${item.stockCode ?? ''}-${idx}`"
                class="sd-tr"
              >
                <td class="sd-td sd-td--num">
                  {{ pages.totalCount - ((pages.pageNo - 1) * PAGE_SIZE + idx) }}
                </td>
                <td class="sd-td">
                  <span class="sd-badge sd-badge--code">{{ paddedStockCode(item.stockCode) }}</span>
                </td>
                <td class="sd-td sd-td--name">
                  <button type="button" class="sd-name-link" @click="moveDetail(item)">
                    {{ item.stockName }}
                  </button>
                </td>
                <td class="sd-td">
                  <span class="sd-badge sd-badge--market">{{ formatMarketBadge(item.market) }}</span>
                </td>
              </tr>
              <tr v-if="companies.length === 0 && !loading">
                <td colspan="4" class="sd-td sd-td--empty">검색 결과가 없습니다.</td>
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
  background: #f0f2f5;
  color: #1a1d24;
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

.sd-back-home {
  display: inline-flex;
  align-items: center;
  padding: 0.45rem 0.9rem;
  font-size: 0.8125rem;
  font-weight: 600;
  color: #374151;
  background: #fff;
  border: 1px solid #e5e7eb;
  border-radius: 0.5rem;
  cursor: pointer;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.05);
  transition:
    background 0.12s ease,
    border-color 0.12s ease,
    color 0.12s ease;
}

.sd-back-home:hover {
  background: #f9fafb;
  border-color: #d1d5db;
  color: #111827;
}

.sd-title {
  margin: 0 0 0.5rem;
  font-size: clamp(1.65rem, 4vw, 2.125rem);
  font-weight: 800;
  letter-spacing: -0.03em;
  color: #111827;
}

.sd-sub {
  margin: 0 0 1.75rem;
  font-size: 0.9375rem;
  line-height: 1.55;
  color: #6b7280;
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
  display: flex;
  align-items: stretch;
  flex: 1 1 16rem;
  min-width: 0;
  max-width: 36rem;
  background: #fff;
  border-radius: 9999px;
  box-shadow: 0 4px 24px rgba(15, 23, 42, 0.06);
  border: 1px solid rgba(148, 163, 184, 0.25);
  overflow: hidden;
  padding: 0.2rem 0.25rem 0.2rem 1rem;
  gap: 0.35rem;
}

.sd-search-icon {
  display: flex;
  align-items: center;
  color: #9ca3af;
  flex-shrink: 0;
}

.sd-search-input {
  flex: 1;
  min-width: 0;
  border: none;
  outline: none;
  font-size: 0.9375rem;
  color: #111827;
  background: transparent;
  padding: 0.65rem 0.25rem;
}

.sd-search-input::placeholder {
  color: #9ca3af;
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
  border: 1px solid #d1d5db;
  background: #fff;
  color: #374151;
  cursor: pointer;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
  transition: background 0.12s ease, border-color 0.12s ease;
}

.sd-secondary-btn:hover {
  background: #f9fafb;
  border-color: #9ca3af;
}

.sd-secondary-btn--danger {
  background: #fef2f2;
  border-color: #fecaca;
  color: #b91c1c;
}

.sd-secondary-btn--danger:hover {
  background: #fee2e2;
}

.sd-table-card {
  background: #fff;
  border-radius: 1rem;
  border: 1px solid rgba(148, 163, 184, 0.2);
  box-shadow: 0 8px 32px rgba(15, 23, 42, 0.06);
  overflow: hidden;
}

.sd-table-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem 1rem;
  padding: 0.85rem 1.25rem;
  background: #fafbfc;
  border-bottom: 1px solid #e5e7eb;
}

.sd-toolbar-spacer {
  flex: 1;
  min-width: 0;
}

.sd-condition-chip {
  font-size: 0.75rem;
  font-weight: 600;
  color: #4338ca;
  background: #eef2ff;
  padding: 0.35rem 0.75rem;
  border-radius: 9999px;
  border: 1px solid #c7d2fe;
}

.sd-stat {
  font-size: 0.8125rem;
  color: #6b7280;
}

.sd-stat strong {
  color: #111827;
  font-weight: 700;
}

.sd-stat__sep {
  margin: 0 0.35rem;
  color: #d1d5db;
}

.sd-error {
  margin: 1rem 1.25rem;
  padding: 0.75rem 1rem;
  border-radius: 0.5rem;
  background: #fef2f2;
  color: #b91c1c;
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
  background: #2c3e50;
  border-bottom: 2px solid #243342;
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
  border-bottom: 1px solid #e5e7eb;
  vertical-align: middle;
  color: #374151;
}

.sd-tr:nth-child(even) .sd-td {
  background: #f9fafb;
}

.sd-tr:hover .sd-td {
  background: #f3f4f6;
}

.sd-td--num {
  font-variant-numeric: tabular-nums;
  color: #6b7280;
  font-weight: 500;
}

.sd-td--name {
  text-align: center;
}

.sd-td--info,
.sd-td--empty {
  padding: 2rem 1rem !important;
  color: #6b7280;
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
  background: #f3f4f6;
  color: #374151;
  border: 1px solid #e5e7eb;
}

.sd-badge--market {
  background: #eef2ff;
  color: #4338ca;
  border: 1px solid #c7d2fe;
}

.sd-name-link {
  border: none;
  padding: 0;
  margin: 0 auto;
  background: none;
  font: inherit;
  font-weight: 600;
  color: #2563eb;
  cursor: pointer;
  text-align: center;
  display: inline-block;
  max-width: 100%;
}

.sd-name-link:hover {
  text-decoration: underline;
  color: #1d4ed8;
}

.sd-pagination {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: 0.4rem;
  padding: 1.15rem 1rem 1.35rem;
  border-top: 1px solid #e5e7eb;
  background: #fafbfc;
}

.sd-page-btn {
  min-width: 2.5rem;
  padding: 0.45rem 0.65rem;
  font-size: 0.8125rem;
  font-weight: 600;
  color: #111827;
  background: #fff;
  border: 1px solid #d1d5db;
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
  border-color: #9ca3af;
  background: #f9fafb;
  color: #111827;
}

.sd-page-btn:focus-visible:not(.sd-page-btn--active) {
  outline: 2px solid #2563eb;
  outline-offset: 2px;
  color: #111827;
}

.sd-page-btn:disabled {
  color: #9ca3af;
  background: #f3f4f6;
  border-color: #e5e7eb;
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

<script setup>
import axios from 'axios'
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

const top5Loading = ref(false)
const top5Error = ref('')
const pensionTopDate = ref(null)
const pensionTopList = ref([])

const valueTopLoading = ref(false)
const valueTopError = ref('')
const valueTopList = ref([])
const valueTopDate = computed(() => valueTopList.value[0]?.tradeDate ?? '—')

const fetchValueTop = async () => {
  valueTopLoading.value = true
  valueTopError.value = ''
  try {
    const { data } = await axios.get('/api/stock/daily/trade-value-top', { params: { limit: 10 } })
    valueTopList.value = data || []
  } catch (e) {
    valueTopError.value = e.message || '거래대금 순위를 불러오지 못했습니다.'
    valueTopList.value = []
  } finally {
    valueTopLoading.value = false
  }
}

const formatNum = (v) => (v == null ? '—' : Number(v).toLocaleString('ko-KR'))

/** 원 → '4조 7,133억' / '859억' */
const formatMoney = (v) => {
  if (v == null) return '—'
  const eok = Math.round(Number(v) / 1e8)
  const jo = Math.floor(eok / 10000)
  return jo > 0 ? `${jo.toLocaleString('ko-KR')}조 ${(eok % 10000).toLocaleString('ko-KR')}억` : `${eok.toLocaleString('ko-KR')}억`
}

const signClass = (v) => (Number(v) > 0 ? 'home-up' : Number(v) < 0 ? 'home-down' : '')
const withSign = (v) => (v == null ? '—' : `${Number(v) > 0 ? '+' : ''}${Number(v).toLocaleString('ko-KR')}`)

const fetchPensionTop5 = async () => {
  top5Loading.value = true
  top5Error.value = ''
  try {
    const { data } = await axios.get('/api/stock/daily/pension-top-buys', { params: { limit: 5 } })
    pensionTopDate.value = data.tradeDate ?? null
    pensionTopList.value = data.list || []
  } catch (e) {
    top5Error.value = e.message || '연기금 순매수 순위를 불러오지 못했습니다.'
    pensionTopDate.value = null
    pensionTopList.value = []
  } finally {
    top5Loading.value = false
  }
}

const formatPensionDate = computed(() => {
  const d = pensionTopDate.value
  return d ? String(d) : '—'
})

const paddedStockCode = (code) => {
  if (code == null) return ''
  const t = String(code).trim()
  if (/^\d+$/.test(t) && t.length > 0 && t.length < 6) return t.padStart(6, '0')
  return t
}

const formatMarketBadge = (m) => {
  if (m == null || String(m).trim() === '') return '—'
  const u = String(m).trim().toUpperCase()
  if (u === 'KOSPI') return '코스피'
  if (u === 'KOSDAQ') return '코스닥'
  if (u === 'KONEX') return '코넥스'
  return String(m).trim()
}

onMounted(() => {
  fetchValueTop()
  fetchPensionTop5()
})

</script>

<template>
  <div class="home-page">
    <main class="home-content">
      <div class="home-content-inner">
        <section aria-labelledby="home-news-title">
          <article class="home-card">
            <div class="home-card__head">
              <h2 id="home-news-title" class="home-card__title">뉴스</h2>
            </div>
            <div class="home-news-empty">뉴스 연동 예정</div>
          </article>
        </section>

        <section aria-labelledby="home-value-title">
          <article class="home-card home-card--top5">
            <div class="home-card__head">
              <h2 id="home-value-title" class="home-card__title">거래대금 상위</h2>
              <p class="home-card__meta">기준일 {{ valueTopDate }} · 거래대금이 수집된 종목만 표시</p>
            </div>
            <p v-if="valueTopError" class="home-card__warn">{{ valueTopError }}</p>
            <p v-else-if="valueTopLoading" class="home-card__muted">불러오는 중…</p>
            <div v-else-if="!valueTopList.length" class="home-top5-empty">거래대금 데이터가 없습니다.</div>
            <div v-else class="home-table-scroll">
              <table class="home-top5-table">
                <thead>
                  <tr>
                    <th scope="col" class="home-top5-th home-top5-th--rank">순위</th>
                    <th scope="col" class="home-top5-th">종목명</th>
                    <th scope="col" class="home-top5-th home-top5-th--num">종가</th>
                    <th scope="col" class="home-top5-th home-top5-th--num">전일대비</th>
                    <th scope="col" class="home-top5-th home-top5-th--num">등락률</th>
                    <th scope="col" class="home-top5-th home-top5-th--num">거래량</th>
                    <th scope="col" class="home-top5-th home-top5-th--num">거래대금</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="(row, idx) in valueTopList" :key="row.stockCode">
                    <td class="home-top5-td home-top5-td--rank">{{ idx + 1 }}</td>
                    <td class="home-top5-td home-top5-td--name">
                      <RouterLink class="home-top5-link" :to="`/stock/${row.stockCode}`">{{ row.stockName }}</RouterLink>
                    </td>
                    <td class="home-top5-td home-top5-td--num" :class="signClass(row.priceChange)">{{ formatNum(row.closePrice) }}원</td>
                    <td class="home-top5-td home-top5-td--num" :class="signClass(row.priceChange)">{{ withSign(row.priceChange) }}</td>
                    <td class="home-top5-td home-top5-td--num" :class="signClass(row.changeRate)">{{ withSign(row.changeRate) }}%</td>
                    <td class="home-top5-td home-top5-td--num">{{ formatNum(row.volume) }}주</td>
                    <td class="home-top5-td home-top5-td--num">{{ formatMoney(row.tradeValue) }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </article>
        </section>

        <section class="home-top5-section" aria-labelledby="home-top5-title">
          <article class="home-card home-card--top5">
            <div class="home-card__head home-card__head--row">
              <div>
                <h2 id="home-top5-title" class="home-card__title">연기금 매수 종목 TOP 5</h2>
                <p class="home-card__meta">투자자 <strong>연기금등</strong> · 순매수 상위 · 기준일 {{ formatPensionDate }}</p>
              </div>
            </div>
            <p v-if="top5Error" class="home-card__warn">{{ top5Error }}</p>
            <p v-else-if="top5Loading" class="home-card__muted">불러오는 중…</p>
            <div v-else-if="!pensionTopList.length" class="home-top5-empty">해당 일자 연기금 순매수 데이터가 없습니다.</div>
            <table v-else class="home-top5-table">
              <thead>
                <tr>
                  <th scope="col" class="home-top5-th home-top5-th--rank">순위</th>
                  <th scope="col" class="home-top5-th">종목코드</th>
                  <th scope="col" class="home-top5-th">종목명</th>
                  <th scope="col" class="home-top5-th">시장</th>
                  <th scope="col" class="home-top5-th home-top5-th--num">순매수량</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(row, idx) in pensionTopList" :key="row.stockCode">
                  <td class="home-top5-td home-top5-td--rank">{{ idx + 1 }}</td>
                  <td class="home-top5-td">
                    <span class="home-top5-code">{{ paddedStockCode(row.stockCode) }}</span>
                  </td>
                  <td class="home-top5-td home-top5-td--name">
                    <RouterLink
                      class="home-top5-link"
                      :to="{ path: `/stock/${String(row.stockCode).trim()}`, query: row.stockName ? { stockName: row.stockName } : {} }"
                    >
                      {{ row.stockName }}
                    </RouterLink>
                  </td>
                  <td class="home-top5-td">
                    <span class="home-top5-market">{{ formatMarketBadge(row.market) }}</span>
                  </td>
                  <td class="home-top5-td home-top5-td--num">{{ Number(row.netBuyQty || 0).toLocaleString('ko-KR') }}</td>
                </tr>
              </tbody>
            </table>
          </article>
        </section>
      </div>
    </main>
  </div>
</template>

<style scoped>
.home-page {
  min-height: 100vh;
  min-height: 100dvh;
  background: #121214;
  color: #f4f4f5;
}

.home-content {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  justify-content: center;
  padding: 1.5rem 1.5rem 2rem;
  box-sizing: border-box;
}

.home-content-inner {
  width: 100%;
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.home-news-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 96px;
  font-size: 0.8125rem;
  color: #7c7c86;
}

.home-table-scroll {
  overflow-x: auto;
}

.home-table-scroll td {
  white-space: nowrap;
}

.home-top5-td.home-up {
  color: #f87171;
}

.home-top5-td.home-down {
  color: #60a5fa;
}

.home-card {
  background: #1b1b1f;
  border-radius: 12px;
  border: 1px solid #2e2e34;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06);
  padding: 1.25rem 1.35rem;
}

.home-card__head {
  margin-bottom: 1rem;
}

.home-card__title {
  margin: 0 0 0.35rem;
  font-size: 1rem;
  font-weight: 700;
  color: #f4f4f5;
}

.home-card__sub {
  margin: 0;
  font-size: 0.75rem;
  line-height: 1.45;
  color: #9a9aa3;
}

.home-card__sub--muted {
  font-size: 0.6875rem;
  color: #7c7c86;
}

.home-card__meta {
  margin: 0;
  font-size: 0.6875rem;
  color: #7c7c86;
}

.home-card__muted {
  margin: 0;
  font-size: 0.8125rem;
  color: #7c7c86;
}

.home-card__warn {
  margin: 0 0 0.5rem;
  font-size: 0.8125rem;
  color: #fbbf24;
}

.home-card__head--row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 1rem;
}

.home-card--top5 {
  padding-bottom: 1rem;
}

.home-top5-empty {
  padding: 1.5rem 0;
  text-align: center;
  font-size: 0.8125rem;
  color: #7c7c86;
}

.home-top5-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.8125rem;
}

.home-top5-th {
  text-align: left;
  padding: 0.5rem 0.65rem;
  font-weight: 700;
  color: #b4b4bc;
  border-bottom: 1px solid #2e2e34;
  background: #232328;
}

.home-top5-th--rank {
  width: 3rem;
  text-align: center;
}

.home-top5-th--num {
  text-align: right;
}

.home-top5-td {
  padding: 0.6rem 0.65rem;
  border-bottom: 1px solid #27272c;
  color: #d4d4d8;
  vertical-align: middle;
}

.home-top5-td--rank {
  text-align: center;
  font-weight: 700;
  color: #9a9aa3;
}

.home-top5-td--name {
  font-weight: 600;
}

.home-top5-td--num {
  text-align: right;
  font-variant-numeric: tabular-nums;
  font-weight: 600;
  color: #f4f4f5;
}

.home-top5-code {
  display: inline-block;
  padding: 0.15rem 0.45rem;
  border-radius: 6px;
  background: #2a2a30;
  font-family: ui-monospace, monospace;
  font-size: 0.75rem;
  color: #b4b4bc;
}

.home-top5-market {
  display: inline-block;
  padding: 0.15rem 0.45rem;
  border-radius: 6px;
  background: #25254a;
  font-size: 0.75rem;
  color: #a5b4fc;
}

.home-top5-link {
  color: #f4f4f5;
  text-decoration: none;
}

.home-top5-link:hover {
  text-decoration: underline;
}

</style>

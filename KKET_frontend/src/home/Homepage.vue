<script setup>
import axios from 'axios'
import { Chart, registerables } from 'chart.js'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import { RouterLink } from 'vue-router'

Chart.register(...registerables)

const flowLoading = ref(false)
const flowError = ref('')
const tradeDate = ref(null)
const flowRows = ref([])

const INSTITUTIONAL_TYPES = new Set([
  '기관계',
  '금융투자',
  '투신',
  '보험',
  '은행',
  '기타금융',
  '연기금등',
  '사모펀드',
  '기타법인',
])

const bucketInvestor = (type) => {
  const t = String(type ?? '').trim()
  if (t === '외국인') return '외국인'
  if (t === '개인') return '개인'
  if (t === '기관계' || INSTITUTIONAL_TYPES.has(t)) return '기관계'
  return '기타'
}

const mergedFlow = computed(() => {
  const buy = { 외국인: 0, 개인: 0, 기관계: 0, 기타: 0 }
  const sell = { 외국인: 0, 개인: 0, 기관계: 0, 기타: 0 }
  for (const row of flowRows.value || []) {
    const b = bucketInvestor(row.investorType)
    buy[b] += Number(row.buyQty) || 0
    sell[b] += Number(row.sellQty) || 0
  }
  return { buy, sell }
})

const buyTotalQty = computed(() =>
  Object.values(mergedFlow.value.buy).reduce((a, b) => a + b, 0)
)
const sellTotalQty = computed(() =>
  Object.values(mergedFlow.value.sell).reduce((a, b) => a + b, 0)
)

const donutLabels = ['외국인', '기관계', '개인', '기타']
const donutColors = ['#3b82f6', '#8b5cf6', '#10b981', '#94a3b8']

const formatTradeDate = computed(() => {
  const d = tradeDate.value
  if (!d) return '—'
  return String(d)
})

const lineCanvas = ref(null)
const buyCanvas = ref(null)
const sellCanvas = ref(null)
const lineChart = shallowRef(null)
const buyChart = shallowRef(null)
const sellChart = shallowRef(null)

const buildLineChart = () => {
  if (!lineCanvas.value) return
  lineChart.value?.destroy()
  const months = ['1월', '2월', '3월', '4월', '5월', '6월', '7월', '8월', '9월', '10월', '11월', '12월']
  const base = 38_000
  const data = months.map((_, i) => base + Math.sin(i / 2) * 800 + i * 120 + (i % 3) * 200)
  lineChart.value = new Chart(lineCanvas.value, {
    type: 'line',
    data: {
      labels: months,
      datasets: [
        {
          label: 'KODEX 200 (예시)',
          data,
          borderColor: '#2563eb',
          backgroundColor: 'rgba(37, 99, 235, 0.12)',
          fill: true,
          tension: 0.35,
          pointRadius: 0,
          pointHoverRadius: 4,
          borderWidth: 2,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: { mode: 'index', intersect: false },
      },
      scales: {
        x: { grid: { display: false }, ticks: { font: { size: 10 } } },
        y: {
          ticks: { font: { size: 10 } },
          grid: { color: 'rgba(148, 163, 184, 0.2)' },
        },
      },
    },
  })
}

const makeCenterPlugin = (pluginId, title, total) => ({
  id: pluginId,
  beforeDraw: (chart) => {
    if (total <= 0) return
    const { ctx, chartArea } = chart
    const x = (chartArea.left + chartArea.right) / 2
    const y = (chartArea.top + chartArea.bottom) / 2
    ctx.save()
    ctx.font = '600 12px system-ui, sans-serif'
    ctx.fillStyle = '#0f172a'
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    ctx.fillText(title, x, y - 8)
    ctx.font = '11px system-ui, sans-serif'
    ctx.fillStyle = '#64748b'
    ctx.fillText(total.toLocaleString('ko-KR'), x, y + 8)
    ctx.restore()
  },
})

const buildDonut = (canvasEl, chartRef, values, centerTitle, pluginId) => {
  if (!canvasEl) return
  chartRef.value?.destroy()
  const data = donutLabels.map((k) => values[k] || 0)
  const total = data.reduce((a, b) => a + b, 0)
  if (total <= 0) {
    chartRef.value = null
    return
  }
  chartRef.value = new Chart(canvasEl, {
    type: 'doughnut',
    data: {
      labels: donutLabels,
      datasets: [
        {
          data,
          backgroundColor: donutColors,
          borderWidth: 0,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: '62%',
      plugins: {
        legend: { position: 'bottom', labels: { boxWidth: 10, font: { size: 10 }, padding: 8 } },
        tooltip: {
          callbacks: {
            label: (ctx) => {
              const v = Number(ctx.raw) || 0
              const pct = total > 0 ? ((v / total) * 100).toFixed(1) : '0'
              return `${ctx.label}: ${v.toLocaleString('ko-KR')} (${pct}%)`
            },
          },
        },
      },
    },
    plugins: [makeCenterPlugin(pluginId, centerTitle, total)],
  })
}

const refreshDonuts = () => {
  const { buy, sell } = mergedFlow.value
  buildDonut(buyCanvas.value, buyChart, buy, '매수 합계', 'home-donut-buy')
  buildDonut(sellCanvas.value, sellChart, sell, '매도 합계', 'home-donut-sell')
}

const fetchMarketFlow = async () => {
  flowLoading.value = true
  flowError.value = ''
  try {
    const { data } = await axios.get('/api/stock/daily/market-flow')
    tradeDate.value = data.tradeDate ?? null
    flowRows.value = data.rows || []
  } catch (e) {
    flowError.value = e.message || '수급 집계를 불러오지 못했습니다.'
    tradeDate.value = null
    flowRows.value = []
  } finally {
    flowLoading.value = false
  }
}

onMounted(async () => {
  buildLineChart()
  await fetchMarketFlow()
  await nextTick()
  refreshDonuts()
})

watch(
  () => [buyTotalQty.value, sellTotalQty.value, flowRows.value.length],
  async () => {
    await nextTick()
    refreshDonuts()
  }
)

onBeforeUnmount(() => {
  lineChart.value?.destroy()
  buyChart.value?.destroy()
  sellChart.value?.destroy()
})
</script>

<template>
  <div class="home-shell">
    <aside class="home-sidebar" aria-label="메뉴">
      <div class="home-sidebar__brand">kket</div>
      <nav class="home-sidebar__nav">
        <RouterLink class="home-nav-link" to="/dart">재무</RouterLink>
        <RouterLink class="home-nav-link" to="/stock">수급 현황</RouterLink>
      </nav>
    </aside>

    <div class="home-main">
      <main class="home-content">
        <section class="home-row home-row--charts">
          <article class="home-card home-card--chart-wide">
            <div class="home-card__head">
              <h2 class="home-card__title">지수 추이</h2>
              <p class="home-card__sub home-card__sub--muted">KODEX 200 스타일 예시 · 코스피 지수는 추후 연동</p>
            </div>
            <div class="home-chart-wrap home-chart-wrap--line">
              <canvas ref="lineCanvas" />
            </div>
          </article>

          <div class="home-donut-stack">
            <article class="home-card home-card--donut">
              <div class="home-card__head home-card__head--compact">
                <h2 class="home-card__title">당일 매수 비중</h2>
                <p class="home-card__meta">기준일 {{ formatTradeDate }}</p>
              </div>
              <p v-if="flowError" class="home-card__warn">{{ flowError }}</p>
              <p v-else-if="flowLoading" class="home-card__muted">불러오는 중…</p>
              <div v-else-if="buyTotalQty === 0" class="home-chart-empty">해당 일자 매수 집계 데이터가 없습니다.</div>
              <div v-else class="home-chart-wrap home-chart-wrap--donut">
                <canvas ref="buyCanvas" />
              </div>
            </article>

            <article class="home-card home-card--donut">
              <div class="home-card__head home-card__head--compact">
                <h2 class="home-card__title">당일 매도 비중</h2>
                <p class="home-card__meta">전 종목 순매수 양·음 절대합 기준</p>
              </div>
              <p v-if="flowError" class="home-card__warn">{{ flowError }}</p>
              <p v-else-if="flowLoading" class="home-card__muted">불러오는 중…</p>
              <div v-else-if="sellTotalQty === 0" class="home-chart-empty">해당 일자 매도 집계 데이터가 없습니다.</div>
              <div v-else class="home-chart-wrap home-chart-wrap--donut">
                <canvas ref="sellCanvas" />
              </div>
            </article>
          </div>
        </section>
      </main>
    </div>
  </div>
</template>

<style scoped>
.home-shell {
  min-height: 100vh;
  min-height: 100dvh;
  display: flex;
  align-items: stretch;
  background: #f1f5f9;
  color: #0f172a;
  font-family:
    system-ui,
    -apple-system,
    'Segoe UI',
    Roboto,
    'Noto Sans KR',
    sans-serif;
}

.home-sidebar {
  width: 220px;
  flex-shrink: 0;
  background: #fff;
  border-right: 1px solid #e2e8f0;
  padding: 1.25rem 0;
  display: flex;
  flex-direction: column;
  gap: 1.5rem;
}

.home-sidebar__brand {
  padding: 0 1.25rem;
  font-size: 1.125rem;
  font-weight: 800;
  letter-spacing: 0.06em;
  color: #1e293b;
}

.home-sidebar__nav {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 0 0.75rem;
}

.home-nav-link {
  display: block;
  padding: 0.65rem 0.85rem;
  border-radius: 8px;
  font-size: 0.9375rem;
  font-weight: 600;
  color: #475569;
  text-decoration: none;
  transition:
    background 0.12s ease,
    color 0.12s ease;
}

.home-nav-link:hover {
  background: #f1f5f9;
  color: #0f172a;
}

.home-nav-link.router-link-active {
  background: #eff6ff;
  color: #1d4ed8;
}

.home-main {
  flex: 1;
  min-width: 0;
  min-height: 0;
  display: flex;
  flex-direction: column;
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

.home-row--charts {
  display: grid;
  grid-template-columns: 1fr;
  gap: 1.25rem;
}

@media (min-width: 1100px) {
  .home-row--charts {
    grid-template-columns: minmax(0, 1.35fr) minmax(280px, 0.65fr);
    align-items: stretch;
  }
}

.home-card {
  background: #fff;
  border-radius: 12px;
  border: 1px solid #e2e8f0;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06);
  padding: 1.25rem 1.35rem;
}

.home-card--chart-wide {
  min-height: 360px;
  display: flex;
  flex-direction: column;
}

.home-donut-stack {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.home-card--donut {
  flex: 1;
  min-height: 280px;
  display: flex;
  flex-direction: column;
}

.home-card__head {
  margin-bottom: 1rem;
}

.home-card__head--compact {
  margin-bottom: 0.65rem;
}

.home-card__title {
  margin: 0 0 0.35rem;
  font-size: 1rem;
  font-weight: 700;
  color: #0f172a;
}

.home-card__sub {
  margin: 0;
  font-size: 0.75rem;
  line-height: 1.45;
  color: #64748b;
}

.home-card__sub--muted {
  font-size: 0.6875rem;
  color: #94a3b8;
}

.home-card__meta {
  margin: 0;
  font-size: 0.6875rem;
  color: #94a3b8;
}

.home-card__muted {
  margin: 0;
  font-size: 0.8125rem;
  color: #94a3b8;
}

.home-card__warn {
  margin: 0 0 0.5rem;
  font-size: 0.8125rem;
  color: #b45309;
}

.home-chart-wrap {
  position: relative;
  flex: 1;
  min-height: 0;
}

.home-chart-wrap--line {
  min-height: 260px;
}

.home-chart-wrap--donut {
  min-height: 220px;
}

.home-chart-empty {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 0.8125rem;
  color: #94a3b8;
  min-height: 180px;
}

@media (max-width: 768px) {
  .home-shell {
    flex-direction: column;
    min-height: 100vh;
    min-height: 100dvh;
  }

  .home-main {
    flex: 1;
    min-height: 0;
  }

  .home-sidebar {
    width: 100%;
    flex-direction: row;
    align-items: center;
    flex-wrap: wrap;
    padding: 0.75rem 1rem;
    gap: 0.75rem;
  }

  .home-sidebar__nav {
    flex-direction: row;
    flex-wrap: wrap;
    padding: 0;
  }
}
</style>

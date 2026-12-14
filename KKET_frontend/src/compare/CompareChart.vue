<script setup>
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  CategoryScale,
  Chart,
  Legend,
  LinearScale,
  LineController,
  LineElement,
  PointElement,
  Tooltip,
} from 'chart.js'

Chart.register(CategoryScale, LinearScale, LineController, LineElement, PointElement, Tooltip, Legend)

const props = defineProps({
  /** 거래일 오름차순 */
  dates: { type: Array, default: () => [] },
  /** [{ name, color, values: (number|null)[] }] — 시작일 = 100 */
  series: { type: Array, default: () => [] },
})

const canvas = ref(null)
let chart = null

/** 선 끝에 종목명을 붙여 색만으로 구분하지 않게 함 */
const endLabels = {
  id: 'endLabels',
  afterDatasetsDraw(ch) {
    const ends = ch.data.datasets
      .map((set, i) => {
        const points = ch.getDatasetMeta(i).data
        for (let j = set.data.length - 1; j >= 0; j -= 1) {
          if (set.data[j] != null) return { name: set.label, color: set.borderColor, y: points[j].y }
        }
        return null
      })
      .filter(Boolean)
      .sort((a, b) => a.y - b.y)

    const { ctx, chartArea } = ch
    ctx.save()
    ctx.font = '600 11px system-ui, sans-serif'
    ctx.textBaseline = 'middle'
    let prevY = -Infinity
    for (const end of ends) {
      const y = Math.max(end.y, prevY + 14) // 이름끼리 겹치지 않게
      prevY = y
      ctx.fillStyle = end.color
      ctx.fillRect(chartArea.right + 8, y - 4, 8, 8)
      ctx.fillStyle = '#e4e4e7'
      ctx.fillText(end.name, chartArea.right + 20, y)
    }
    ctx.restore()
  },
}

const draw = () => {
  chart?.destroy()
  chart = null
  if (!canvas.value || !props.dates.length) return
  chart = new Chart(canvas.value, {
    type: 'line',
    data: {
      labels: props.dates,
      datasets: props.series.map((s) => ({
        label: s.name,
        data: s.values,
        borderColor: s.color,
        backgroundColor: s.color,
        borderWidth: 2,
        pointRadius: 0,
        pointHoverRadius: 4,
        spanGaps: true,
      })),
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: false,
      interaction: { mode: 'index', intersect: false },
      layout: { padding: { right: 110 } },
      plugins: {
        legend: { labels: { color: '#d4d4d8', boxWidth: 10, boxHeight: 10 } },
        tooltip: {
          itemSort: (a, b) => b.parsed.y - a.parsed.y,
          callbacks: {
            label: (c) => {
              const diff = c.parsed.y - 100
              return ` ${c.dataset.label}  ${c.parsed.y.toFixed(1)} (${diff > 0 ? '+' : ''}${diff.toFixed(1)}%)`
            },
          },
        },
      },
      scales: {
        x: { grid: { display: false }, ticks: { color: '#9a9aa3', maxTicksLimit: 8, maxRotation: 0 } },
        y: {
          grid: { color: (c) => (c.tick.value === 100 ? '#71717a' : '#2a2a30') },
          ticks: { color: '#9a9aa3' },
        },
      },
    },
    plugins: [endLabels],
  })
}

watch(() => [props.dates, props.series], () => nextTick(draw))
onMounted(draw)
onBeforeUnmount(() => chart?.destroy())
</script>

<template>
  <div class="compare-chart">
    <canvas ref="canvas" role="img" aria-label="종목별 주가 흐름 비교 (시작일 100)" />
  </div>
</template>

<style scoped>
.compare-chart {
  position: relative;
  height: 340px;
}
</style>

import { ref, watch } from 'vue'

/** 비교에 담은 종목. 새로고침해도 유지되도록 이 탭의 저장소에 보관 */
export const MAX_COMPARE = 5
/** 종목을 따라다니는 색 (어두운 배경에서 색각 검증을 통과한 순서) */
export const COMPARE_COLORS = ['#3987e5', '#d95926', '#199e70', '#9085e9', '#d55181']

const KEY = 'kket.compare'

const load = () => {
  try {
    const saved = JSON.parse(sessionStorage.getItem(KEY))
    return Array.isArray(saved) ? saved.filter((s) => s?.stockCode && s?.corpCode).slice(0, MAX_COMPARE) : []
  } catch {
    return []
  }
}

export const compareList = ref(load())

watch(
  compareList,
  (list) => {
    try {
      sessionStorage.setItem(KEY, JSON.stringify(list))
    } catch {
      /* 저장이 안 돼도 화면에서는 동작 */
    }
  },
  { deep: true }
)

export const isCompared = (stockCode) => compareList.value.some((s) => s.stockCode === stockCode)

export const removeCompare = (stockCode) => {
  compareList.value = compareList.value.filter((s) => s.stockCode !== stockCode)
}

export const toggleCompare = (stock) => {
  if (isCompared(stock.stockCode)) return removeCompare(stock.stockCode)
  if (compareList.value.length >= MAX_COMPARE) return
  // 다른 종목을 빼도 남은 종목의 색은 바뀌지 않음
  const color = COMPARE_COLORS.find((c) => !compareList.value.some((s) => s.color === c))
  compareList.value = [
    ...compareList.value,
    { stockCode: stock.stockCode, stockName: stock.stockName, corpCode: stock.corpCode, color },
  ]
}

export const clearCompare = () => {
  compareList.value = []
}

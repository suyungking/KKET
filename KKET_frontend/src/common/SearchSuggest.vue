<script setup>
import axios from 'axios'
import { nextTick, ref, watch } from 'vue'

/** 검색창 아래 자동완성 목록. 부모는 입력·키·포커스 이벤트를 넘겨 줌 */
const props = defineProps({
  /** 목록 API (searchValue, size 를 받고 list 를 돌려주는 주소) */
  url: { type: String, required: true },
})
const emit = defineEmits(['pick'])

const MAX_SHOWN = 30
const items = ref([])
const open = ref(false)
const active = ref(-1)
const listEl = ref(null)

// 방향키로 고를 때 선택 항목이 보이도록 스크롤
watch(active, () => nextTick(() => listEl.value?.querySelector('.suggest__item--active')?.scrollIntoView({ block: 'nearest' })))
let seq = 0
let enterTaken = false

const close = () => {
  seq += 1 // 늦게 도착한 응답이 목록을 다시 열지 않도록
  open.value = false
  active.value = -1
}

/** 입력창의 실제 값을 받음 (한글 조합 중에는 v-model 이 갱신되지 않음) */
const onInput = async (value) => {
  const q = String(value ?? '').trim()
  const mine = ++seq
  active.value = -1
  if (!q) {
    open.value = false
    return
  }
  try {
    const res = await axios.get(props.url, { params: { searchValue: q, size: 50 } })
    if (mine !== seq) return
    const lower = q.toLowerCase()
    // 이름이 검색어로 시작하는 종목을 먼저, 그다음 짧은 이름 순
    const rank = (s) => (s.stockName?.toLowerCase().startsWith(lower) ? 0 : 1)
    items.value = [...(res.data.list ?? [])]
      .sort((a, b) => rank(a) - rank(b) || a.stockName.length - b.stockName.length)
      .slice(0, MAX_SHOWN)
    open.value = items.value.length > 0
  } catch {
    if (mine === seq) open.value = false
  }
}

const pick = (item) => {
  close()
  emit('pick', item)
}

const onKeydown = (e) => {
  if (e.key === 'Enter') enterTaken = false
  if (!open.value || e.isComposing) return
  const n = items.value.length
  if (e.key === 'ArrowDown') {
    e.preventDefault()
    active.value = (active.value + 1) % n
  } else if (e.key === 'ArrowUp') {
    e.preventDefault()
    active.value = (active.value <= 0 ? n : active.value) - 1
  } else if (e.key === 'Escape') {
    close()
  } else if (e.key === 'Enter' && active.value >= 0) {
    enterTaken = true
    pick(items.value[active.value])
  }
}

/** 방금 Enter 가 목록 선택에 쓰였는지 (그렇다면 부모는 검색하지 않음) */
const tookEnter = () => enterTaken

defineExpose({ onInput, onKeydown, tookEnter, close })
</script>

<template>
  <ul v-if="open" ref="listEl" class="suggest" role="listbox">
    <li v-for="(item, i) in items" :key="item.stockCode" role="option" :aria-selected="active === i">
      <button
        type="button"
        class="suggest__item"
        :class="{ 'suggest__item--active': active === i }"
        @mousedown.prevent
        @mouseenter="active = i"
        @click="pick(item)"
      >
        <span>{{ item.stockName }}</span>
        <small>{{ item.stockCode }}</small>
      </button>
    </li>
  </ul>
</template>

<style scoped>
.suggest {
  position: absolute;
  top: calc(100% + 6px);
  left: 0;
  right: 0;
  z-index: 30;
  max-height: 320px;
  overflow-y: auto;
  margin: 0;
  padding: 0.35rem;
  list-style: none;
  background: #232328;
  border: 1px solid #3f3f46;
  border-radius: 0.9rem;
  box-shadow: 0 16px 40px rgba(0, 0, 0, 0.55);
  text-align: left;
}

.suggest__item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
  padding: 0.55rem 0.85rem;
  border: 0;
  border-radius: 0.6rem;
  background: none;
  font-size: 0.875rem;
  color: #f4f4f5;
  cursor: pointer;
}

.suggest__item--active {
  background: #2f2f36;
}

.suggest__item small {
  font-size: 0.75rem;
  color: #8b8b95;
}
</style>

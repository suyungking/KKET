<script setup>
import { RouterLink, RouterView, useRoute } from 'vue-router'

const MENU = [
  { to: '/', label: '홈' },
  { to: '/dart', label: '재무' },
  { to: '/stock', label: '수급' },
  { to: '/compare', label: '비교' },
]

const route = useRoute()

/** 상세 화면(/stock/005930 등)에서도 속한 메뉴를 표시 */
const isHere = (to) => (to === '/' ? route.path === '/' : route.path === to || route.path.startsWith(`${to}/`))
</script>

<template>
  <div class="app-layout">
    <header class="app-header">
      <RouterLink to="/" class="app-header__brand">kket</RouterLink>
      <nav class="app-header__nav" aria-label="메인 메뉴">
        <RouterLink
          v-for="m in MENU"
          :key="m.to"
          class="app-nav-link"
          :class="{ 'app-nav-link--active': isHere(m.to) }"
          :aria-current="isHere(m.to) ? 'page' : undefined"
          :to="m.to"
        >
          {{ m.label }}
        </RouterLink>
      </nav>
    </header>
    <div class="app-main">
      <RouterView />
    </div>
    <footer class="app-footer">
      <p class="app-footer__line">데이터: 금융감독원 DART · 한국투자증권 · 연합뉴스</p>
      <p class="app-footer__line">투자 참고용이며, 매수·매도를 권유하지 않습니다.</p>
      <p class="app-footer__copy">© 2026 KKET</p>
    </footer>
  </div>
</template>

<style scoped>
.app-layout {
  min-height: 100vh;
  min-height: 100dvh;
  background: #121214;
  font-family:
    system-ui,
    -apple-system,
    'Segoe UI',
    Roboto,
    'Noto Sans KR',
    sans-serif;
}

.app-header {
  position: sticky;
  top: 0;
  z-index: 200;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 2rem;
  min-height: 56px;
  padding: 0 1.5rem;
  background: #17171a;
  border-bottom: 1px solid #2e2e34;
}

.app-header__brand {
  font-size: 1.125rem;
  font-weight: 800;
  letter-spacing: 0.06em;
  color: #facc15;
}

.app-header__brand:hover {
  color: #fde047;
}

.app-header__nav {
  display: flex;
  align-self: stretch;
  gap: 1.5rem;
}

.app-nav-link {
  position: relative;
  display: flex;
  align-items: center;
  font-size: 0.9375rem;
  font-weight: 600;
  color: #9a9aa3;
}

.app-nav-link:hover,
.app-nav-link--active {
  color: #f4f4f5;
}

/* 지금 머무는 메뉴: 머리줄 아래에 붙는 흰 밑줄 */
.app-nav-link--active::after {
  content: '';
  position: absolute;
  right: 0;
  bottom: -1px;
  left: 0;
  height: 2px;
  border-radius: 2px 2px 0 0;
  background: #f4f4f5;
}

.app-main {
  min-width: 0;
}

.app-footer {
  padding: 2rem 1.5rem 2.25rem;
  text-align: center;
  background: #17171a;
  border-top: 1px solid #2e2e34;
}

.app-footer__line {
  margin: 0;
  font-size: 0.75rem;
  line-height: 1.7;
  color: #8b8b94;
}

.app-footer__copy {
  margin: 0.75rem 0 0;
  font-size: 0.6875rem;
  color: #6b6b74;
}
</style>

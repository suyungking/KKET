<script setup>
import { RouterLink, RouterView } from 'vue-router'
</script>

<template>
  <div class="app-layout">
    <header class="app-header">
      <RouterLink to="/" class="app-header__brand">kket</RouterLink>
      <nav class="app-header__nav" aria-label="메인 메뉴">
        <RouterLink class="app-nav-link" to="/" exact-active-class="app-nav-link--active">홈</RouterLink>
        <RouterLink class="app-nav-link" to="/dart" active-class="app-nav-link--active">재무</RouterLink>
        <RouterLink class="app-nav-link" to="/stock" active-class="app-nav-link--active">수급 현황</RouterLink>
        <RouterLink class="app-nav-link" to="/compare" active-class="app-nav-link--active">비교</RouterLink>
      </nav>
    </header>
    <div class="app-main">
      <RouterView />
    </div>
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
  gap: 1.5rem;
}

.app-nav-link {
  font-size: 0.9375rem;
  font-weight: 600;
  color: #9a9aa3;
}

.app-nav-link:hover,
.app-nav-link--active {
  color: #f4f4f5;
}

.app-main {
  min-width: 0;
}
</style>

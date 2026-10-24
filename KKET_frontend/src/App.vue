<script setup>
import { RouterLink, RouterView } from 'vue-router'
</script>

<template>
  <div class="app-layout">
    <aside class="app-sidebar" aria-label="메인 메뉴">
      <RouterLink to="/" class="app-sidebar__brand" end>kket</RouterLink>
      <nav class="app-sidebar__nav">
        <RouterLink class="app-nav-link" to="/dart">재무</RouterLink>
        <RouterLink class="app-nav-link" to="/stock">수급 현황</RouterLink>
      </nav>
    </aside>
    <div class="app-main">
      <RouterView />
    </div>
  </div>
</template>

<style scoped>
.app-layout {
  min-height: 100vh;
  min-height: 100dvh;
  font-family:
    system-ui,
    -apple-system,
    'Segoe UI',
    Roboto,
    'Noto Sans KR',
    sans-serif;
}

.app-sidebar {
  position: fixed;
  left: 0;
  top: 0;
  z-index: 200;
  width: 220px;
  height: 100vh;
  height: 100dvh;
  box-sizing: border-box;
  background: #fff;
  border-right: 1px solid #e2e8f0;
  padding: 1.25rem 0;
  display: flex;
  flex-direction: column;
  gap: 1.5rem;
  overflow-y: auto;
}

.app-sidebar__brand {
  display: block;
  padding: 0 1.25rem;
  font-size: 1.125rem;
  font-weight: 800;
  letter-spacing: 0.06em;
  color: #1e293b;
  text-decoration: none;
}

.app-sidebar__brand:hover {
  color: #0f172a;
}

.app-sidebar__nav {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 0 0.75rem;
}

.app-nav-link {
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

.app-nav-link:hover {
  background: #f1f5f9;
  color: #0f172a;
}

.app-nav-link.router-link-active {
  background: #eff6ff;
  color: #1d4ed8;
}

.app-main {
  margin-left: 220px;
  min-width: 0;
  min-height: 100vh;
  min-height: 100dvh;
}

@media (max-width: 768px) {
  .app-layout {
    display: block;
  }

  .app-sidebar {
    position: sticky;
    top: 0;
    z-index: 200;
    width: 100%;
    height: auto;
    flex-direction: row;
    align-items: center;
    flex-wrap: wrap;
    padding: 0.75rem 1rem;
    gap: 0.75rem;
    border-right: none;
    border-bottom: 1px solid #e2e8f0;
  }

  .app-sidebar__brand {
    padding: 0 0.5rem 0 0;
  }

  .app-sidebar__nav {
    flex-direction: row;
    flex-wrap: wrap;
    padding: 0;
    gap: 4px;
  }

  .app-main {
    margin-left: 0;
  }
}
</style>

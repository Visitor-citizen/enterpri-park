<script setup>
import { computed, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { BookOpen, Menu, LogOut } from '@lucide/vue';
import { actor, homeFor, navFor, portalLinks } from './router';
import { post, roleNames } from './tools';
import { DEMO } from './demo/config.js';
import './theme.css';
const route = useRoute(),
  router = useRouter(),
  open = ref(false),
  error = ref('');
const secured = computed(() => route.meta.roles && actor.value);
router.afterEach(() => {
  open.value = false;
  error.value = '';
});
router.onError((e) => {
  error.value = e.message;
});
async function logout() {
  try {
    await post('/auth/logout');
    actor.value = null;
    await router.push('/portal');
  } catch (e) {
    error.value = e.message;
  }
}
</script>
<template>
  <div v-if="DEMO" class="demo-banner">
    GitHub Pages 静态演示 · 只读样例数据 · 写操作与注册已禁用
  </div>
  <header class="top">
    <div class="topinner">
      <RouterLink to="/portal" class="brand">
        <span class="mark"><BookOpen :size="21" /></span>
        校企服务平台
      </RouterLink>
      <nav class="pubnav" v-if="!secured">
        <RouterLink v-for="[label, path] in portalLinks" :to="path" :key="path">{{ label }}</RouterLink>
      </nav>
      <div class="accountnav">
        <template v-if="actor">
          <RouterLink :to="homeFor(actor)">{{ actor.name }} · {{ roleNames[actor.role] }}</RouterLink>
          <button class="iconbutton" @click="logout" title="退出登录">
            <LogOut :size="17" />
          </button>
        </template>
        <RouterLink v-else class="btn" to="/login">登录工作台</RouterLink>
        <button class="menu iconbutton" @click="open = !open" aria-label="展开导航"><Menu /></button>
      </div>
    </div>
    <nav v-if="open && !secured" class="mobilenav">
      <RouterLink v-for="[label, path] in portalLinks" :key="path" :to="path">{{ label }}</RouterLink>
    </nav>
  </header>
  <p role="alert" v-if="error" class="error">{{ error }}</p>
  <div v-if="secured" class="workgrid">
    <aside :class="{ opened: open }">
      <div class="sidehead">{{ roleNames[actor.role] }}工作区</div>
      <RouterLink v-for="[path, label] in navFor(actor.role)" :to="'/' + path" :key="path">
        {{ label }}
      </RouterLink>
    </aside>
    <main class="workmain">
      <header class="pagehead">
        <small>校企服务平台 / {{ roleNames[actor.role] }}</small>
        <h1>{{ route.meta.title }}</h1>
      </header>
      <RouterView :key="route.fullPath" />
    </main>
  </div>
  <RouterView v-else :key="route.fullPath" />
</template>

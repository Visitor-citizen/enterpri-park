<script setup>
import { ref, reactive } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { actor, homeFor } from './router';
import { api } from './api';
import { post, usePage } from './tools';
import { DEMO, demoAccounts } from './demo/config.js';
import Status from './Status.vue';
const route = useRoute(),
  router = useRouter(),
  register = route.path === '/register',
  mode = ref('password');
const f = reactive({
    username: '',
    password: '',
    name: '',
    role: 'user',
    phone: '',
    email: '',
    organization: '',
    code: '',
  }),
  options = ref({});
const { busy, error, notice, run } = usePage(async () => {
  options.value = await api('/auth/options');
});
async function submit() {
  await run(
    async () => {
      if (register)
        await post('/auth/register', {
          username: f.username,
          name: f.name,
          password: f.password,
          role: f.role,
          profile: { phone: f.phone, email: f.email, organization: f.organization },
        });
      else if (mode.value === 'code') await post('/auth/code/login', { phone: f.phone, code: f.code });
      else await post('/auth/login', { username: f.username, password: f.password });
      actor.value = await api('/auth/me');
      const next = String(route.query.next || '');
      await router.push(next.startsWith('/') && !next.startsWith('//') ? next : homeFor(actor.value));
    },
    '',
    false,
  );
}
function code() {
  run(
    async () => {
      const res = await post('/auth/code/request', { phone: f.phone });
      if (res.demoCode) f.code = res.demoCode;
    },
    '验证码已请求',
    false,
  );
}
function demoLogin(account) {
  f.username = account.username;
  f.password = 'demo';
  submit();
}
</script>
<template>
  <main class="authcard">
    <small>校企服务平台</small>
    <h1>{{ register ? '注册工作台账号' : '登录校企工作台' }}</h1>
    <Status :busy="busy" :error="error" :notice="notice" />
    <div v-if="DEMO && !register" class="pane">
      <p class="muted">
        在线演示账号（任意密码可登录；数据为只读快照，写操作不会保存）
      </p>
      <div class="actions">
        <button
          v-for="account in demoAccounts"
          :key="account.username"
          type="button"
          class="secondary"
          :disabled="busy"
          @click="demoLogin(account)"
        >
          {{ account.label }} · {{ account.username }}
        </button>
      </div>
    </div>
    <div v-if="options.code && !register" class="actions">
      <button class="secondary" @click="mode = 'password'">密码登录</button>
      <button class="secondary" @click="mode = 'code'">验证码登录</button>
    </div>
    <form class="grid gap-3" @submit.prevent="submit">
      <label v-if="register" class="field">
        业务角色
        <select v-model="f.role">
          <option value="user">申报用户</option>
          <option value="consultant">咨询师</option>
        </select>
      </label>
      <template v-if="register || mode === 'password'">
        <label class="field">
          账号
          <input required autocomplete="username" v-model.trim="f.username" />
        </label>
        <label class="field">
          密码
          <input
            required
            type="password"
            :minlength="register ? 8 : 1"
            :autocomplete="register ? 'new-password' : 'current-password'"
            v-model="f.password"
          />
        </label>
      </template>
      <label v-if="register || mode === 'code'" class="field">
        手机号码
        <input v-model="f.phone" required pattern="1[0-9]{10}" type="tel" />
      </label>
      <template v-if="mode === 'code'">
        <label class="field">
          短信验证码
          <input v-model="f.code" required maxlength="6" />
        </label>
        <button class="secondary" @click="code" type="button" :disabled="busy">获取验证码</button>
      </template>
      <template v-if="register">
        <label class="field">
          姓名
          <input required v-model.trim="f.name" />
        </label>
        <label class="field">
          单位
          <input required v-model.trim="f.organization" />
        </label>
        <label class="field">
          邮箱
          <input required type="email" v-model.trim="f.email" />
        </label>
      </template>
      <button :disabled="busy">{{ register ? '注册并进入工作台' : '登录' }}</button>
    </form>
    <p class="muted">
      <RouterLink :to="register ? '/login' : '/register'">
        {{ register ? '已有账号，去登录' : '注册新账号' }}
      </RouterLink>
      <a v-if="options.oauth" href="/api/auth/oauth">· Kimi 登录</a>
    </p>
  </main>
</template>

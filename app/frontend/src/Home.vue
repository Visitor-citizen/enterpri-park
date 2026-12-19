<script setup>
import { computed, ref } from 'vue';
import { useRoute } from 'vue-router';
import { actor } from './router';
import { api } from './api';
import { post, usePage } from './tools';
import Status from './Status.vue';
const notices = useRoute().path.endsWith('notifications'),
  user = actor.value?.role === 'user';
const inbox = ref({ tasks: [], notices: [] }),
  recs = ref([]),
  orders = ref([]),
  projects = ref([]);
const load = async () => {
  inbox.value = await api('/inbox');
  if (!notices) {
    if (user)
      [recs.value, projects.value] = await Promise.all([
        api('/projects?recommended=true'),
        api('/projects'),
      ]);
    else orders.value = await api('/consultations');
  }
};
const { busy, error, notice, run } = usePage(load);
const metrics = computed(() =>
  user
    ? [
        ['待办', inbox.value.tasks.filter((x) => x.status === 'pending').length],
        ['匹配项目', recs.value.length],
        ['准备中', projects.value.filter((x) => x.plan.planned && x.plan.status === '准备中').length],
        ['已提交', projects.value.filter((x) => x.plan.status === '已提交').length],
      ]
    : [
        ['可承接', orders.value.filter((x) => x.status === '待接单').length],
        ['服务中', orders.value.filter((x) => x.status === '进行中').length],
        ['待验收', orders.value.filter((x) => x.status === '待验收').length],
        [
          '已验收酬金（元）',
          orders.value.filter((x) => x.status === '已完成').reduce((s, x) => s + x.budget, 0),
        ],
      ],
);
</script>
<template>
  <Status :busy="busy" :error="error" :notice="notice" />
  <template v-if="!notices">
    <div class="stats">
      <div class="stat" v-for="[k, v] in metrics" :key="k">
        <small>{{ k }}</small>
        <strong>{{ v }}</strong>
      </div>
    </div>
    <div class="pane">
      <h2>我的待办</h2>
      <div v-for="t in inbox.tasks.filter((t) => t.status === 'pending')" :key="t.id" class="item line">
        <div>
          <span class="chip">{{ t.priority }}</span>
          <RouterLink :to="t.link">{{ t.title }}</RouterLink>
        </div>
        <button class="secondary" @click="run(() => post('/inbox/tasks/' + t.id), '已完成')">
          完成
        </button>
      </div>
      <p class="muted" v-if="!inbox.tasks.some((t) => t.status === 'pending')">目前没有待办事项。</p>
    </div>
    <div v-if="user" class="pane">
      <div class="line">
        <h2>推荐项目</h2>
        <RouterLink to="/user/recommendations">全部推荐</RouterLink>
      </div>
      <div v-for="p in recs.slice(0, 3)" class="item" :key="p.id">
        <span class="chip green">{{ p.score }} 分</span>
        <RouterLink :to="'/user/assist/' + p.id">{{ p.title }}</RouterLink>
      </div>
    </div>
    <div v-else class="pane">
      <div class="line">
        <h2>服务订单</h2>
        <RouterLink to="/consultant/console">项目承接台</RouterLink>
      </div>
      <div
        class="item"
        v-for="o in orders.filter((o) => o.consultantId === actor.id).slice(0, 5)"
        :key="o.id"
      >
        <span class="chip">{{ o.status }}</span>
        <RouterLink :to="'/consultant/workspace/' + o.id">{{ o.title }}</RouterLink>
      </div>
    </div>
  </template>
  <div class="pane">
    <div class="line">
      <h2>消息通知</h2>
      <button
        class="secondary"
        v-if="inbox.notices.some((x) => !x.isRead)"
        @click="run(() => post('/inbox/notices/0'), '已全部标记')"
      >
        全部已读
      </button>
    </div>
    <div v-for="n in inbox.notices.slice(0, notices ? undefined : 5)" :key="n.id" class="item">
      <div class="line">
        <h3>{{ n.title }}</h3>
        <small>{{ n.isRead ? '已读' : '未读' }}</small>
      </div>
      <p>{{ n.content }}</p>
      <div class="actions">
        <RouterLink v-if="n.link" :to="n.link">查看详情</RouterLink>
        <button
          class="secondary"
          v-if="!n.isRead"
          @click="run(() => post('/inbox/notices/' + n.id), '已读')"
        >
          标记已读
        </button>
      </div>
    </div>
    <p v-if="!inbox.notices.length" class="muted">暂无通知。</p>
  </div>
</template>

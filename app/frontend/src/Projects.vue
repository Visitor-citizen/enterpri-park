<script setup>
import { ref, computed } from 'vue';
import { useRoute } from 'vue-router';
import { api } from './api';
import { post, usePage } from './tools';
import Status from './Status.vue';
const rec = useRoute().path.includes('recommendations');
const list = ref([]),
  q = ref(''),
  type = ref(''),
  industry = ref(''),
  scope = ref(''),
  ignored = ref(false);
const load = async () => {
  list.value = await api('/projects?recommended=' + rec + '&ignored=' + ignored.value);
};
const { busy, error, notice, run } = usePage(load);
const shown = computed(() =>
  list.value.filter(
    (p) =>
      (p.title + p.code + p.agency).toLowerCase().includes(q.value.toLowerCase()) &&
      (!type.value || p.type === type.value) &&
      (!industry.value || p.industry === industry.value) &&
      (!scope.value || p.plan[scope.value]),
  ),
);
function act(p, action) {
  run(() => post('/projects/' + p.id + '/' + action), '已保存');
}
</script>
<template>
  <Status :busy="busy" :error="error" :notice="notice" />
  <div class="filters">
    <input v-model.trim="q" placeholder="搜索项目名、编码或发布单位" aria-label="搜索项目" />
    <select v-model="type" aria-label="项目类型">
      <option value="">全部类型</option>
      <option v-for="v in new Set(list.map((p) => p.type))" :key="v">{{ v }}</option>
    </select>
    <select v-model="industry" aria-label="行业">
      <option value="">全部行业</option>
      <option v-for="v in new Set(list.map((p) => p.industry))" :key="v">{{ v }}</option>
    </select>
    <select v-model="scope" aria-label="收藏和计划">
      <option value="">全部项目</option>
      <option value="collected">已收藏</option>
      <option value="planned">已加入计划</option>
    </select>
    <label v-if="rec">
      <input type="checkbox" v-model="ignored" @change="run(load, '', false)" />
      显示已忽略
    </label>
  </div>
  <div class="cards">
    <article v-for="p in shown" :key="p.id" class="card">
      <div class="line">
        <span class="chip">{{ p.type }}</span>
        <small>{{ p.code }}</small>
      </div>
      <h3>{{ p.title }}</h3>
      <p class="muted">{{ p.agency }} · {{ p.industry }} · {{ p.budget }}</p>
      <p>{{ p.summary }}</p>
      <small>截止 {{ p.deadline.slice(0, 10) }} · {{ p.businessStatus }}</small>
      <p v-if="rec" class="chip green">{{ p.score }} 分 · {{ p.reasons.join(' / ') }}</p>
      <details>
        <summary>申报条件与来源</summary>
        <p>{{ p.requirements }}</p>
        <p>{{ p.qualifications }}</p>
        <a :href="p.source" target="_blank" rel="noopener noreferrer">查看项目来源 ↗</a>
      </details>
      <div class="actions mt-4">
        <button
          class="secondary"
          @click="act(p, p.plan.collected ? 'uncollect' : 'collect')"
          :disabled="busy"
        >
          {{ p.plan.collected ? '取消收藏' : '收藏' }}
        </button>
        <button
          class="secondary"
          :disabled="busy || p.plan.planned || p.businessStatus === '已截止'"
          @click="act(p, 'plan')"
        >
          {{ p.plan.planned ? '已加入计划' : '加入计划' }}
        </button>
        <RouterLink class="btn" :to="'/user/assist/' + p.id">申报辅助</RouterLink>
      </div>
      <div v-if="rec" class="actions">
        <button class="secondary" @click="act(p, 'interested')">
          {{ p.plan.feedback === 'interested' ? '已感兴趣' : '感兴趣' }}
        </button>
        <button class="secondary" @click="act(p, p.plan.feedback === 'ignored' ? 'none' : 'ignored')">
          {{ p.plan.feedback === 'ignored' ? '恢复推荐' : '忽略' }}
        </button>
      </div>
    </article>
  </div>
  <p v-if="!busy && !shown.length" class="muted">
    当前筛选下没有项目。推荐结果还取决于画像授权和匹配阈值。
  </p>
</template>

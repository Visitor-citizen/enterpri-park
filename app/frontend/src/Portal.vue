<script setup>
import { ref, computed } from 'vue';
import { useRoute } from 'vue-router';
import { ArrowRight, Layers, Users, FileCheck, ListChecks } from '@lucide/vue';
import { api } from './api';
import Status from './Status.vue';
import { usePage } from './tools';
const route = useRoute(),
  page = computed(() => route.path.split('/').pop());
const data = ref({ projects: [], policies: [], online: 0 }),
  q = ref('');
const { busy, error } = usePage(async () => {
  data.value = await api('/portal');
});
const capabilities = [
  [Layers, '项目与政策检索', '查看来源、申报资格、预算和截止时间。'],
  [ListChecks, '画像推荐', '结合领域、成果、偏好和行为查看匹配理由。'],
  [FileCheck, '申报材料辅助', '整理成果证据，编辑、审查及导出申报材料。'],
  [Users, '咨询师协作', '发布需求、跟进材料、验收顾问交付物。'],
];
const steps = [
  ['发现项目', '浏览已上架项目，收藏或加入申报计划。'],
  ['准备材料', '填写个人画像、登记成果，并在申报辅助页建立草稿。'],
  ['协同审查', '由智能问答或经过认证的咨询师协助核对材料。'],
  ['导出和归档', '确认导出后线下报送，回到平台标记已提交。'],
];
</script>
<template>
  <section v-if="route.meta.notFound" class="public">
    <h1>页面不存在</h1>
    <RouterLink to="/portal">返回门户</RouterLink>
  </section>
  <template v-else>
    <section class="hero" v-if="page === 'portal'">
      <div class="public">
        <div>
          <h1>
            让每一次申报，
            <br />
            <em>都有据可依。</em>
          </h1>
          <p>聚合可申报项目，用专业画像匹配机会，与智能助手和咨询师共同完成材料准备。</p>
          <div class="actions">
            <RouterLink class="btn" to="/auth/role-redirect">
              开始申报辅助
              <ArrowRight :size="16" />
            </RouterLink>
            <RouterLink class="btn secondary" to="/portal/capabilities">了解平台能力</RouterLink>
          </div>
        </div>
        <div class="pane">
          <div class="line">
            <h2>项目动态</h2>
            <span class="chip">{{ data.projects.length }} 个上架项目</span>
          </div>
          <p class="muted" v-if="data.count !== undefined">
            {{ data.count }} 个可申报项目 · {{ data.online }} 位在线顾问 · {{ data.replies }} 次智能答复
            <span v-if="data.satisfaction !== null">· 已评价订单满意度 {{ data.satisfaction }}%</span>
          </p>
          <div class="item" v-for="p in data.projects.slice(0, 3)" :key="p.id">
            <small>{{ p.type }} · {{ p.agency }}</small>
            <h3>
              <RouterLink to="/user/projects">{{ p.title }}</RouterLink>
            </h3>
          </div>
        </div>
      </div>
    </section>
    <div class="public">
      <Status :busy="busy" :error="error" />
      <template v-if="['portal', 'capabilities'].includes(page)">
        <h2>平台能力</h2>
        <div class="cards">
          <div v-for="[icon, title, desc] in capabilities" class="card" :key="title">
            <component :is="icon" class="text-blue-700 mb-3" />
            <h3>{{ title }}</h3>
            <p>{{ desc }}</p>
          </div>
        </div>
      </template>
      <template v-if="page === 'process'">
        <h1>服务流程</h1>
        <div class="cards mt-6">
          <article class="card" v-for="([title, desc], i) in steps" :key="title">
            <small>第 {{ i + 1 }} 步</small>
            <h2>{{ title }}</h2>
            <p>{{ desc }}</p>
          </article>
        </div>
      </template>
      <template v-if="['portal', 'policies'].includes(page)">
        <div class="line">
          <h2>政策资讯</h2>
          <RouterLink v-if="page === 'portal'" to="/portal/policies">全部资讯 →</RouterLink>
          <input v-else v-model="q" aria-label="搜索政策" placeholder="搜索标题或分类" />
        </div>
        <div class="pane">
          <details
            v-for="p in data.policies
              .filter((x) => (x.title + x.category).includes(q))
              .slice(0, page === 'portal' ? 4 : undefined)"
            :key="p.id"
            class="item"
          >
            <summary>
              <span class="chip">{{ p.category }}</span>
              {{ p.title }}
            </summary>
            <p>{{ p.summary }}</p>
            <p class="copy">{{ p.content }}</p>
            <p v-if="p.aiInterpretation">政策解读 · {{ p.aiInterpretation }}</p>
          </details>
          <p v-if="!data.policies.length" class="muted">暂无已发布政策。</p>
        </div>
      </template>
      <template v-if="page === 'help'">
        <h1>帮助中心</h1>
        <div class="pane mt-6">
          <details v-for="[title, desc] in steps" :key="title" class="item">
            <summary>如何{{ title }}？</summary>
            <p>{{ desc }}</p>
          </details>
          <details class="item">
            <summary>咨询师如何接单？</summary>
            <p>注册咨询师账号并完善顾问资料，通过运营审核后，在项目承接台查找已演示支付的需求。</p>
          </details>
        </div>
      </template>
    </div>
  </template>
</template>

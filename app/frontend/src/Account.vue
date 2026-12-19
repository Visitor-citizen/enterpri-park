<script setup>
import { reactive, ref } from 'vue';
import { useRoute } from 'vue-router';
import { api } from './api';
import { actor } from './router';
import { post, usePage } from './tools';
import Fields from './Fields.vue';
import Status from './Status.vue';
const evidence = useRoute().path.endsWith('achievements'),
  consultant = actor.value?.role === 'consultant';
const profile = reactive({
  consultantAuthorized: true,
  recommendationAuthorized: true,
  online: true,
  price: 0,
  responseHours: 4,
  ...actor.value?.profile,
});
const personal = [
  ['title', '职务'],
  ['domains', '专业领域'],
  ['skills', '专业技能'],
  ['qualifications', '资质证书'],
  ['projectPreferences', '偏好项目类型'],
  ['bio', '团队与研究基础', 'text'],
  ['consultantAuthorized', '授权参与项目的咨询师查看画像', 'check'],
  ['recommendationAuthorized', '启用画像推荐', 'check'],
];
const expert = [
  ['headline', '服务定位'],
  ['specialties', '擅长领域'],
  ['servicePackage', '服务方案'],
  ['price', '参考报价（元）', 'number'],
  ['responseHours', '响应时间（小时）', 'number'],
  ['bankRealName', '收款人姓名'],
  ['bio', '个人简介', 'text'],
  ['online', '在线接单', 'check'],
];
const ef = [
  ['title', '成果名称', null, true],
  ['type', '成果类型', ['论文', '案例', '知识产权', '软著', '荣誉', '历史项目']],
  ['year', '年份', 'number', true],
  ['description', '成果说明', 'text', true],
];
const items = ref([]),
  form = reactive({ title: '', year: new Date().getFullYear(), description: '', type: '案例' });
const load = async () => {
  if (evidence) items.value = await api('/achievements');
};
const { busy, error, notice, run } = usePage(load);
function save() {
  run(async () => {
    actor.value.profile = await api('/profile', {
      method: 'PUT',
      body: Object.fromEntries((consultant ? expert : personal).map(([k]) => [k, profile[k]])),
    });
  }, '个人资料已保存');
}
function add() {
  run(async () => {
    await post('/achievements', form);
    form.title = '';
    form.description = '';
  }, '成果已登记');
}
</script>
<template>
  <Status :busy="busy" :error="error" :notice="notice" />
  <form v-if="!evidence" class="pane" @submit.prevent="save">
    <div class="line">
      <h2>{{ actor.name }}</h2>
      <span class="chip">
        {{
          consultant
            ? profile.verified
              ? '已认证'
              : '待认证'
            : '画像完整度 ' + (actor.profile.completeness || 0) + '%'
        }}
      </span>
    </div>
    <Fields :fields="consultant ? expert : personal" :model="profile" />
    <button :disabled="busy">保存资料</button>
  </form>
  <template v-else>
    <details class="pane">
      <summary>登记成果</summary>
      <form @submit.prevent="add">
        <Fields :fields="ef" :model="form" />
        <button :disabled="busy">保存成果</button>
      </form>
    </details>
    <div class="cards">
      <article v-for="a in items" class="card" :key="a.id">
        <span class="chip">{{ a.type }} · {{ a.year }}</span>
        <h3>{{ a.title }}</h3>
        <p>{{ a.description }}</p>
        <div class="actions">
          <button
            class="secondary"
            @click="run(() => post('/achievements/' + a.id + '/reference'), '已记录引用')"
          >
            引用（{{ a.referenceCount }}）
          </button>
          <button
            class="secondary"
            @click="run(() => post('/achievements/' + a.id + '/archive'), '已归档')"
          >
            归档
          </button>
        </div>
      </article>
    </div>
    <p v-if="!items.length && !busy">暂无已登记成果。</p>
  </template>
</template>

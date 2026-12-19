<script setup>
import { ref, reactive, computed } from 'vue';
import { useRoute } from 'vue-router';
import { actor } from './router';
import { api } from './api';
import { post, usePage } from './tools';
import Fields from './Fields.vue';
import Status from './Status.vue';
import Files from './Files.vue';
const route = useRoute(),
  id = Number(route.params.id || 0),
  user = actor.value.role === 'user',
  assist = route.path === '/consultant/assist';
const context = ref(null),
  orders = ref([]),
  projects = ref([]),
  experts = ref([]),
  filter = ref(''),
  progress = ref(0),
  note = ref(''),
  message = ref(''),
  rating = ref(5);
const form = reactive({
  projectId: 0,
  consultantId: null,
  title: '',
  description: '',
  budget: 1000,
  expectedAt: '',
});
const fields = [
  ['title', '需求标题', null, true],
  ['budget', '咨询预算（元）', 'number', true],
  ['expectedAt', '期望交付时间', 'datetime-local', true],
  ['description', '需求说明（至少 10 字）', 'text', true],
];
const load = async () => {
  if (id) {
    context.value = await api('/consultations/' + id);
    progress.value = context.value.order.progress;
    return;
  }
  orders.value = await api('/consultations');
  if (user) {
    [projects.value, experts.value] = await Promise.all([api('/projects'), api('/consultants')]);
    form.projectId ||= projects.value[0]?.id;
  }
};
const { busy, error, notice, run } = usePage(load);
const visible = computed(() =>
  orders.value.filter(
    (o) =>
      (!filter.value || o.status === filter.value) &&
      (!assist ||
        (o.consultantId === actor.value.id && ['进行中', '待验收', '已完成'].includes(o.status))),
  ),
);
function action(order, op, body = {}) {
  if (op === 'pay' && !confirm('确认记录演示支付？此操作仅更新订单状态。')) return;
  run(async () => {
    await post('/consultations/' + order.id + '/' + op, body);
    note.value = '';
    message.value = '';
  }, '操作已保存');
}
function create() {
  run(async () => {
    await post('/consultations', { ...form, expectedAt: new Date(form.expectedAt).toISOString() });
    form.title = '';
    form.description = '';
  }, '需求已发布，可在列表中确认演示支付');
}
</script>
<template>
  <Status :busy="busy" :error="error" :notice="notice" />
  <template v-if="!id">
    <template v-if="user">
      <details class="pane">
        <summary>查看咨询师与服务方案</summary>
        <div v-for="e in experts" class="item" :key="e.id">
          <h3>{{ e.name }} · {{ e.headline }}</h3>
          <p>{{ e.specialties }} · {{ e.servicePackage }}</p>
          <small>
            {{ e.price }} 元 · {{ e.responseHours }} 小时响应 · 评分 {{ (e.rating || 0) / 10 }}
          </small>
        </div>
      </details>
      <details class="pane">
        <summary>发布咨询需求</summary>
        <form @submit.prevent="create">
          <div class="fields">
            <label>
              关联项目
              <select v-model="form.projectId" required>
                <option v-for="p in projects" :value="p.id" :key="p.id">{{ p.title }}</option>
              </select>
            </label>
            <label>
              意向咨询师
              <select v-model="form.consultantId">
                <option :value="null">公开接单</option>
                <option v-for="e in experts" :value="e.id" :key="e.id">{{ e.name }}</option>
              </select>
            </label>
          </div>
          <Fields :fields="fields" :model="form" />
          <button :disabled="busy">发布需求</button>
        </form>
      </details>
    </template>
    <div class="filters">
      <select v-model="filter" aria-label="订单状态">
        <option value="">全部状态</option>
        <option v-for="v in ['待支付', '待接单', '进行中', '待验收', '已完成', '已取消']" :key="v">
          {{ v }}
        </option>
      </select>
    </div>
    <div class="cards">
      <div class="card" v-for="o in visible" :key="o.id">
        <div class="line">
          <span class="chip">{{ o.status }}</span>
          <small>{{ o.requirementNo }}</small>
        </div>
        <h3>{{ o.title }}</h3>
        <p>{{ o.description }}</p>
        <small>{{ o.projectTitle }} · {{ o.budget }} 元 · {{ o.progress }}%</small>
        <div class="actions mt-3">
          <template v-if="user && o.status === '待支付'">
            <button :disabled="busy" @click="action(o, 'pay')">演示支付</button>
            <button class="secondary" :disabled="busy" @click="action(o, 'cancel')">取消需求</button>
          </template>
          <button v-if="!user && o.status === '待接单'" :disabled="busy" @click="action(o, 'accept')">
            承接需求
          </button>
          <RouterLink
            v-if="user || o.consultantId === actor.id"
            class="btn secondary"
            :to="'/' + actor.role + '/workspace/' + o.id"
          >
            进入项目协作
          </RouterLink>
        </div>
      </div>
    </div>
    <p v-if="!visible.length && !busy">暂无符合条件的咨询需求。</p>
  </template>
  <template v-else-if="context">
    <div class="pane">
      <span class="chip">{{ context.order.status }}</span>
      <h2>{{ context.order.title }}</h2>
      <p>{{ context.order.description }}</p>
      <p class="muted">
        {{ context.project.title }} · {{ context.order.budget }} 元 · 进度 {{ context.order.progress }}%
      </p>
      <p v-if="context.order.deliverable">交付说明 · {{ context.order.deliverable }}</p>
      <p v-if="context.order.review">
        验收评价 · {{ context.order.rating }} 星 · {{ context.order.review }}
      </p>
      <details v-if="Object.keys(context.profile).length">
        <summary>申报人授权画像</summary>
        <p>{{ context.profile.title }} · {{ context.profile.domains }}</p>
        <p>{{ context.profile.skills }} · {{ context.profile.qualifications }}</p>
        <p>{{ context.profile.bio }}</p>
      </details>
      <div v-if="!user && context.order.status === '进行中'">
        <div class="actions">
          <label>
            进度
            <input v-model.number="progress" type="number" min="0" max="100" />
            %
          </label>
          <button @click="action(context.order, 'progress', { progress })" :disabled="busy">
            更新进度
          </button>
        </div>
        <textarea v-model="note" placeholder="交付说明，需先上传附件且进度达到 100%" />
        <button :disabled="busy" @click="action(context.order, 'deliver', { content: note })">
          提交交付
        </button>
      </div>
      <div v-if="user && context.order.status === '待验收'">
        <div class="actions">
          <label>
            交付评分
            <select v-model="rating">
              <option v-for="n in 5" :key="n" :value="n">{{ n }} 星</option>
            </select>
          </label>
        </div>
        <textarea v-model="note" placeholder="填写验收评价" />
        <button @click="action(context.order, 'complete', { rating, content: note })" :disabled="busy">
          验收并评价
        </button>
      </div>
    </div>
    <Files :items="context.files" :fields="{ consultationId: id }" :run="run" :busy="busy" />
    <div class="pane">
      <h2>协作记录</h2>
      <div class="item" v-for="m in context.messages" :key="m.id">
        <small>{{ m.senderName }} · {{ m.createdAt.slice(0, 16).replace('T', ' ') }} UTC</small>
        <p class="copy">{{ m.content }}</p>
      </div>
      <form @submit.prevent="action(context.order, 'message', { content: message })">
        <textarea v-model="message" required placeholder="材料批注或项目进展" />
        <button :disabled="busy">发送</button>
      </form>
    </div>
  </template>
</template>

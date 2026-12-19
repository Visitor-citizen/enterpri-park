<script setup>
import { ref, reactive, computed } from 'vue';
import { useRoute } from 'vue-router';
import { actor } from './router';
import { api } from './api';
import { post, roleNames, saveBlob, usePage } from './tools';
import Fields from './Fields.vue';
import Status from './Status.vue';
const key = useRoute().path.split('/').pop(),
  confKey = {
    'recommend-rules': 'recommendRules',
    'agent-config': 'agentConfig',
    system: 'systemConfig',
    monitor: 'monitorRules',
  }[key];
const isAccounts = ['users', 'consultants', 'admins'].includes(key),
  asAdmin = actor.value.role === 'admin';
const models = ref(null),
  health = ref(null);
const list = ref([]),
  dashboard = ref({}),
  report = ref({}),
  configText = ref(''),
  preview = ref([]),
  q = ref(''),
  selected = ref(0);
const account = reactive({ approved: true, role: 'auditor', status: 'active', note: '', password: '' });
const filter = ref(''),
  note = ref(''),
  chosenPolicy = ref(0),
  project = reactive({ type: '技术攻关' }),
  policy = reactive({ title: '', category: '申报通知', summary: '', content: '', aiInterpretation: '' });
const projectFields = [
  ['code', '项目编号', null, true],
  ['title', '项目名称', null, true],
  ['type', '项目类型', ['招投标', '技术攻关', '其他项目']],
  ['industry', '行业', null, true],
  ['budget', '预算', null, true],
  ['agency', '发布单位', null, true],
  ['deadline', '截止时间', 'datetime-local', true],
  ['source', '来源网址', 'url', true],
  ['summary', '项目简介', 'text', true],
  ['requirements', '材料要求', 'text', true],
  ['qualifications', '资格要求', 'text', true],
];
const policyFields = [
  ['title', '政策标题', null, true],
  ['category', '分类', ['申报通知', '法规解读', '政策资讯', '平台公告']],
  ['summary', '摘要', 'text', true],
  ['content', '正文', 'text', true],
  ['aiInterpretation', '人工审核后的政策解读', 'text'],
];
const load = async () => {
  if (key === 'dashboard') {
    dashboard.value = await api('/admin/dashboard');
    return;
  }
  if (isAccounts)
    list.value = (await api('/admin/accounts')).filter((u) =>
      key === 'users'
        ? u.role === 'user'
        : key === 'consultants'
          ? u.role === 'consultant'
          : ['admin', 'content', 'auditor'].includes(u.role),
    );
  if (['projects', 'policies', 'logs'].includes(key)) list.value = await api('/admin/' + key);
  if (confKey) configText.value = JSON.stringify(await api('/admin/configs/' + confKey), null, 2);
  if (key === 'agent-config') list.value = await api('/admin/knowledge');
  if (key === 'monitor') report.value = await api('/admin/monitor');
};
const { busy, error, notice, run } = usePage(load);
const shown = computed(() =>
  list.value.filter(
    (x) =>
      [x.title, x.name, x.code, x.action, x.resource, x.username, x.organization].some((v) =>
        String(v || '')
          .toLowerCase()
          .includes(q.value.toLowerCase()),
      ) &&
      (!filter.value || (x.manageStatus || x.status) === filter.value),
  ),
);
function chooseUser(u) {
  selected.value = u.id;
  Object.assign(account, {
    approved: u.verified,
    role: ['admin', 'auditor', 'content'].includes(u.role) ? u.role : 'auditor',
    status: u.status,
    note: '',
    password: '',
  });
}
function changeAccount(action) {
  run(async () => {
    await post('/admin/accounts/' + selected.value + '/' + action, account);
    account.password = '';
  }, '账号已更新');
}
function savePolicy() {
  run(async () => {
    const p = chosenPolicy.value;
    await api('/admin/policies' + (p ? '/' + p : ''), { method: p ? 'PUT' : 'POST', body: policy });
    clearPolicy();
  }, '政策已保存');
}
function clearPolicy() {
  chosenPolicy.value = 0;
  Object.assign(policy, {
    title: '',
    category: '申报通知',
    summary: '',
    content: '',
    aiInterpretation: '',
  });
}
function edit(p) {
  chosenPolicy.value = p.id;
  for (const [k] of policyFields) policy[k] = p[k];
  document.getElementById('policy-form').open = true;
  document.getElementById('policy-form').scrollIntoView({ behavior: 'smooth' });
}
function interpret(p) {
  run(
    async () => {
      const result = await post('/admin/policies/' + p.id + '/interpret');
      edit(p);
      policy.aiInterpretation = result.proposal;
    },
    '解读草稿已生成，核对后保存政策',
    false,
  );
}
function updateConfig() {
  run(
    () =>
      api('/admin/configs/' + confKey, { method: 'PUT', body: { value: JSON.parse(configText.value) } }),
    '配置已保存',
  );
}
function exportLogs() {
  if (confirm('确认导出含操作人和时间的日志？'))
    run(async () => {
      const result = await post('/admin/logs/export', { confirmed: true });
      saveBlob(JSON.stringify(result, null, 2), '审计日志.json', 'application/json');
    }, '日志已导出');
}
</script>
<template>
  <Status :busy="busy" :error="error" :notice="notice" />
  <template v-if="key === 'dashboard'">
    <div class="stats">
      <div v-for="(v, k) in dashboard.metrics" :key="k" class="stat">
        <small>{{ k }}</small>
        <strong>{{ v }}</strong>
      </div>
    </div>
    <div class="pane">
      <h2>待核验项目</h2>
      <div v-for="p in dashboard.pending" :key="p.id" class="item">{{ p.title }} · {{ p.agency }}</div>
      <RouterLink v-if="asAdmin" to="/admin/projects">进入项目数据</RouterLink>
    </div>
    <div class="cards">
      <div
        class="pane"
        v-for="[title, values] in [
          ['业务进度', dashboard.funnel],
          ['项目类型', dashboard.distribution],
        ]"
        :key="title"
      >
        <h2>{{ title }}</h2>
        <div class="item line" v-for="(v, k) in values" :key="k">
          {{ k }}
          <strong>{{ v }}</strong>
        </div>
      </div>
    </div>
    <div class="pane">
      <h2>待处理事项</h2>
      <p v-for="(r, i) in dashboard.reviews" :key="i">{{ roleNames[r.role] }}待认证 · {{ r.name }}</p>
      <p v-for="t in dashboard.knowledge" :key="t">知识待审核 · {{ t }}</p>
    </div>
    <div v-if="dashboard.trend?.length" class="pane">
      <h2>原始演示趋势</h2>
      <table class="w-full text-left">
        <thead>
          <tr>
            <th>日期</th>
            <th>用户</th>
            <th>项目</th>
            <th>咨询</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="day in dashboard.trend" :key="day.day">
            <td>{{ day.day }}</td>
            <td>{{ day.users }}</td>
            <td>{{ day.projects }}</td>
            <td>{{ day.consults }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="pane">
      <h2>最近操作</h2>
      <div v-for="l in dashboard.logs" :key="l.id" class="item">
        {{ l.actorName }} · {{ l.action }} · {{ l.resource }}
      </div>
    </div>
  </template>
  <div
    v-if="['policies', 'projects', 'logs', 'agent-config'].includes(key) || isAccounts"
    class="filters"
  >
    <input v-model.trim="q" placeholder="搜索记录" aria-label="搜索记录" />
    <select v-if="!['logs', 'agent-config'].includes(key)" v-model="filter" aria-label="状态">
      <option value="">全部状态</option>
      <option v-for="s in new Set(list.map((x) => x.manageStatus || x.status))" :key="s">{{ s }}</option>
    </select>
  </div>
  <template v-if="isAccounts">
    <div class="cards">
      <div class="card" v-for="u in shown" :key="u.id">
        <div class="line">
          <h3>{{ u.name }}</h3>
          <span class="chip">{{ u.status }}</span>
        </div>
        <p>{{ u.username }} · {{ roleNames[u.role] }} · {{ u.verified ? '已认证' : '未认证' }}</p>
        <p class="muted">{{ u.organization }} · {{ u.phone }} · {{ u.email }}</p>
        <button
          class="secondary"
          v-if="u.id !== actor.id && u.username !== 'admin'"
          @click="chooseUser(u)"
        >
          管理账号
        </button>
        <div v-if="selected === u.id" class="mt-3">
          <label class="field">
            审核说明
            <input v-model="account.note" />
          </label>
          <label>
            <input type="checkbox" v-model="account.approved" />
            认证通过
          </label>
          <button @click="changeAccount('verify')">保存认证</button>
          <div class="actions mt-3">
            <select v-model="account.status" aria-label="账号状态">
              <option v-for="s in ['active', 'disabled', 'pending', 'locked']" :key="s">
                {{ s }}
              </option>
            </select>
            <button @click="changeAccount('status')">更新状态</button>
          </div>
          <div class="actions">
            <select v-model="account.role" aria-label="后台角色">
              <option v-for="r in ['admin', 'auditor', 'content']" :value="r" :key="r">
                {{ roleNames[r] }}
              </option>
            </select>
            <button @click="changeAccount('role')">分配后台角色</button>
          </div>
          <label class="field">
            新密码
            <input type="password" autocomplete="new-password" v-model="account.password" />
          </label>
          <button
            class="secondary"
            :disabled="account.password.length < 8 || busy"
            @click="changeAccount('password')"
          >
            重置密码
          </button>
        </div>
      </div>
    </div>
  </template>
  <template v-if="key === 'projects'">
    <details class="pane">
      <summary>导入待核验项目</summary>
      <form
        @submit.prevent="
          run(
            () =>
              post('/admin/projects', {
                ...project,
                deadline: new Date(project.deadline).toISOString(),
              }),
            '已导入',
          )
        "
      >
        <Fields :fields="projectFields" :model="project" />
        <button :disabled="busy">保存项目</button>
      </form>
    </details>
    <div class="pane">
      <label class="field">
        本次核验说明
        <input v-model="note" placeholder="填写来源和字段核验结果" />
      </label>
    </div>
    <div class="cards">
      <article class="card" v-for="p in shown" :key="p.id">
        <span class="chip">{{ p.manageStatus }}</span>
        <h3>{{ p.title }}</h3>
        <p>{{ p.code }} · {{ p.agency }}</p>
        <p>{{ p.summary }}</p>
        <a :href="p.source" target="_blank" rel="noopener noreferrer">查看项目来源 ↗</a>
        <p class="muted">{{ p.reviewNote }}</p>
        <div class="actions">
          <template v-if="['待核验', '已下架'].includes(p.manageStatus)">
            <button @click="run(() => post('/admin/projects/' + p.id + '/publish', { note }), '已上架')">
              核验上架
            </button>
            <button
              class="secondary"
              @click="run(() => post('/admin/projects/' + p.id + '/reject', { note }), '已驳回')"
            >
              驳回
            </button>
          </template>
          <button
            v-if="p.manageStatus === '已上架'"
            class="secondary"
            @click="run(() => post('/admin/projects/' + p.id + '/unpublish', { note }), '已下架')"
          >
            下架
          </button>
          <button
            class="secondary"
            v-if="p.manageStatus !== '已归档'"
            @click="run(() => post('/admin/projects/' + p.id + '/archive', { note }), '已归档')"
          >
            归档
          </button>
        </div>
      </article>
    </div>
  </template>
  <template v-if="key === 'policies'">
    <details class="pane" id="policy-form">
      <summary>{{ chosenPolicy ? '编辑政策' : '新建政策' }}</summary>
      <form @submit.prevent="savePolicy">
        <Fields :fields="policyFields" :model="policy" />
        <div class="actions">
          <button :disabled="busy">保存政策</button>
          <button class="secondary" type="button" @click="clearPolicy">清空表单</button>
        </div>
      </form>
    </details>
    <div class="cards">
      <div class="card" v-for="p in shown" :key="p.id">
        <span class="chip">{{ p.category }} · {{ p.status }}</span>
        <h3>{{ p.title }}</h3>
        <p>{{ p.summary }}</p>
        <details>
          <summary>全文与解读</summary>
          <p class="copy">{{ p.content }}</p>
          <p>{{ p.aiInterpretation }}</p>
        </details>
        <div class="actions">
          <button class="secondary" @click="edit(p)">编辑</button>
          <button
            v-for="[action, label] in [
              ['publish', '发布'],
              ['unpublish', '下架'],
            ]"
            :key="action"
            class="secondary"
            :disabled="busy"
            @click="run(() => post('/admin/policies/' + p.id + '/' + action), '已更新')"
          >
            {{ label }}
          </button>
          <button class="secondary" :disabled="busy" @click="interpret(p)">草拟智能解读</button>
          <button
            class="danger"
            @click="run(() => post('/admin/policies/' + p.id + '/delete'), '已删除')"
          >
            删除
          </button>
        </div>
      </div>
    </div>
  </template>
  <div v-if="confKey" class="pane">
    <h2>{{ asAdmin ? '编辑配置' : '配置详情' }}</h2>
    <textarea rows="10" v-model="configText" :readonly="!asAdmin" aria-label="平台配置 JSON" />
    <div class="actions mt-2">
      <button v-if="asAdmin" @click="updateConfig" :disabled="busy">保存配置</button>
      <button
        class="secondary"
        v-if="key === 'recommend-rules'"
        @click="
          run(
            async () => {
              preview = await post('/admin/rules/preview', JSON.parse(configText));
            },
            '',
            false,
          )
        "
      >
        预览评分
      </button>
    </div>
    <p v-for="p in preview" :key="p.name">{{ p.name }} · {{ p.score }} 分</p>
  </div>
  <div v-if="key === 'agent-config' && asAdmin" class="pane">
    <div class="line">
      <h2>运行时模型</h2>
      <button
        class="secondary"
        :disabled="busy"
        @click="
          run(
            async () => {
              models = await api('/admin/models');
            },
            '',
            false,
          )
        "
      >
        读取模型清单
      </button>
    </div>
    <template v-if="models">
      <p>当前默认模型 · {{ models.default }}</p>
      <p v-for="m in models.models" :key="m.id">{{ m.name }} · {{ m.id }}</p>
    </template>
  </div>
  <div v-if="key === 'system'" class="pane">
    <div class="line">
      <h2>服务运行状态</h2>
      <button
        class="secondary"
        :disabled="busy"
        @click="
          run(
            async () => {
              health = await api('/admin/health');
            },
            '',
            false,
          )
        "
      >
        检查连接
      </button>
    </div>
    <p v-for="(v, k) in health" :key="k">{{ k }} · {{ v }}</p>
  </div>
  <div v-if="key === 'agent-config'" class="pane">
    <h2>知识库审核</h2>
    <div v-for="r in shown" class="item" :key="r.id">
      <small>{{ r.status }} · {{ r.source }}</small>
      <h3>{{ r.title }}</h3>
      <p>{{ r.content }}</p>
      <div v-if="r.status === '待审核'" class="actions">
        <button @click="run(() => post('/admin/knowledge/' + r.id + '/accept'), '已入库')">
          审核入库
        </button>
        <button
          class="secondary"
          @click="run(() => post('/admin/knowledge/' + r.id + '/reject'), '已驳回')"
        >
          驳回
        </button>
      </div>
    </div>
  </div>
  <div v-if="key === 'monitor'" class="pane">
    <div class="line">
      <h2>项目数据检查</h2>
      <button
        @click="
          run(
            async () => {
              report = await post('/admin/monitor');
            },
            '扫描完成',
            false,
          )
        "
      >
        执行扫描
      </button>
    </div>
    <p>扫描 {{ report.scanned || 0 }} 条项目，发现 {{ report.issues?.length || 0 }} 项待处理记录。</p>
    <div v-for="(i, n) in report.issues" :key="n" class="item">{{ i.title }} · {{ i.reason }}</div>
  </div>
  <div v-if="key === 'logs'" class="pane">
    <div class="line">
      <h2>审计记录</h2>
      <button v-if="actor.role !== 'content'" class="secondary" @click="exportLogs">导出日志</button>
    </div>
    <div v-for="l in shown" class="item" :key="l.id">
      <small>{{ l.createdAt.slice(0, 19).replace('T', ' ') }} UTC · {{ l.traceId }}</small>
      <h3>{{ l.actorName }} · {{ l.action }}</h3>
      <p>{{ l.resource }} · {{ l.source }}</p>
      <details v-if="l.beforeValue || l.afterValue">
        <summary>变更详情</summary>
        <pre class="copy">{{
          JSON.stringify({ before: l.beforeValue, after: l.afterValue }, null, 2)
        }}</pre>
      </details>
    </div>
  </div>
</template>

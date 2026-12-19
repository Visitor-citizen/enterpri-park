<script setup>
import { ref, reactive } from 'vue';
import { useRouter, useRoute } from 'vue-router';
import { actor } from './router';
import { api } from './api';
import { post, usePage } from './tools';
import Fields from './Fields.vue';
import Status from './Status.vue';
import Files from './Files.vue';
const route = useRoute(),
  router = useRouter(),
  agent = route.path.endsWith('agent'),
  base = agent ? '/agent' : '/chats';
const list = ref([]),
  messages = ref([]),
  id = ref(Number(route.query.id || 0)),
  members = ref([]),
  files = ref([]),
  text = ref(''),
  attach = ref([]),
  form = reactive({ title: '', mode: '快速', memberIds: [], announcement: '' });
const contribution = reactive({ title: '', content: '', source: '' });
const load = async () => {
  list.value = await api(base);
  if (!list.value.some((s) => s.id === id.value)) id.value = list.value[0]?.id || 0;
  messages.value = id.value ? await api(base + '/' + id.value) : [];
  if (!agent) members.value = await api('/members');
  else files.value = await api('/files');
};
const { busy, error, notice, run } = usePage(load);
function create() {
  run(async () => {
    const result = await post(
      base,
      agent
        ? { title: form.title, mode: form.mode }
        : { title: form.title, announcement: form.announcement, memberIds: form.memberIds },
    );
    id.value = result.id;
    form.title = '';
  }, '已创建');
}
function send() {
  run(async () => {
    await post(
      base + '/' + id.value + (agent ? '/ask' : ''),
      agent ? { content: text.value, fileIds: attach.value } : { content: text.value },
    );
    text.value = '';
    attach.value = [];
  }, '');
}
function handoff() {
  run(
    async () => {
      const c = await post('/agent/' + id.value + '/handoff');
      await router.push('/' + actor.value.role + '/chat?id=' + c.id);
    },
    '',
    false,
  );
}
</script>
<template>
  <Status :busy="busy" :error="error" :notice="notice" />
  <div class="pane">
    <details>
      <summary>{{ agent ? '新建问答会话' : '创建讨论群' }}</summary>
      <form @submit.prevent="create" class="grid gap-3">
        <label class="field">
          名称
          <input v-model="form.title" required minlength="2" />
        </label>
        <label v-if="agent" class="field">
          模式
          <select v-model="form.mode">
            <option v-for="x in ['快速', '咨询师', '实战']" :key="x">{{ x }}</option>
          </select>
        </label>
        <template v-else>
          <label class="field">
            群公告
            <input v-model="form.announcement" />
          </label>
          <div class="actions">
            <label v-for="u in members" :key="u.id">
              <input type="checkbox" :value="u.id" v-model="form.memberIds" />
              {{ u.name }}
            </label>
          </div>
        </template>
        <button :disabled="busy">创建</button>
      </form>
    </details>
  </div>
  <div v-if="list.length" class="pane">
    <div class="line">
      <select aria-label="选择会话" v-model="id" @change="run(load, '', false)">
        <option v-for="s in list" :value="s.id" :key="s.id">{{ s.title }}</option>
      </select>
      <button v-if="agent" class="secondary" @click="handoff" :disabled="busy">转人工咨询</button>
    </div>
    <p v-if="!agent && list.find((s) => s.id === id)?.announcement" class="muted">
      群公告 · {{ list.find((s) => s.id === id).announcement }}
    </p>
    <div class="item" v-for="m in messages" :key="m.id">
      <small>
        {{ m.senderName || (m.role === 'user' ? actor.name : '智能助手') }} ·
        {{ m.createdAt.slice(0, 16).replace('T', ' ') }} UTC
      </small>
      <p class="copy">{{ m.content }}</p>
      <template v-if="m.role === 'assistant'">
        <p class="muted" v-for="c in m.citations" :key="c.title">{{ c.source }} · {{ c.title }}</p>
        <div class="actions">
          <button
            class="secondary"
            v-for="[k, v] in [
              ['up', '有用'],
              ['down', '无用'],
              ['favorite', '收藏'],
            ]"
            :key="k"
            @click="run(() => post('/agent/' + id + '/feedback/' + m.id + '/' + k), '已记录反馈')"
          >
            {{ m.feedback === k ? '✓ ' : '' }}{{ v }}
          </button>
        </div>
      </template>
      <button
        v-if="!agent && m.senderId === actor.id && !m.recalled"
        class="secondary"
        @click="run(() => post('/chats/' + id + '/recall/' + m.id), '已撤回')"
      >
        撤回
      </button>
    </div>
    <form @submit.prevent="send" class="mt-3">
      <textarea
        rows="3"
        v-model="text"
        required
        :placeholder="agent ? '输入申报、材料或政策问题' : '输入聊天内容'"
      />
      <details v-if="agent && files.length">
        <summary>引用本人附件（最多 3 个）</summary>
        <label class="block" v-for="f in files" :key="f.id">
          <input
            v-model="attach"
            type="checkbox"
            :value="f.id"
            :disabled="attach.length >= 3 && !attach.includes(f.id)"
          />
          {{ f.name }}
        </label>
      </details>
      <button :disabled="busy">发送</button>
    </form>
  </div>
  <p v-else-if="!busy" class="muted">暂时没有会话，可以先创建一个。</p>
  <Files v-if="agent" :items="files" :fields="{}" :run="run" :busy="busy" />
  <details v-if="agent && actor.role === 'consultant'" class="pane">
    <summary>贡献知识条目</summary>
    <form @submit.prevent="run(() => post('/knowledge', contribution), '已提交审核')">
      <Fields
        :fields="[
          ['title', '知识标题', null, true],
          ['source', '依据来源', null, true],
          ['content', '知识内容', 'text', true],
        ]"
        :model="contribution"
      />
      <button :disabled="busy">提交审核</button>
    </form>
  </details>
</template>

<script setup>
import { ref } from 'vue';
import { useRoute } from 'vue-router';
import { api } from './api';
import { post, saveBlob, usePage } from './tools';
import Status from './Status.vue';
import Files from './Files.vue';
const id = Number(useRoute().params.projectId),
  data = ref(null),
  text = ref(''),
  prompt = ref('');
const load = async () => {
  data.value = await api('/assist/' + id);
  text.value = data.value.draft?.content || '';
};
const { busy, error, notice, run } = usePage(load);
function act(action) {
  if (action === 'export' && !window.confirm('导出包含本人附件、成果和身份水印，确认继续？')) return;
  if (action === 'submit' && !window.confirm('确认已线下提交？记录后文稿将锁定。')) return;
  run(async () => {
    const d = data.value.draft;
    if (action !== 'save' && text.value !== d.content) throw Error('请先保存当前编辑，再执行此操作');
    const result = await post('/drafts/' + d.id + '/' + action, {
      version: d.version,
      content: text.value,
      prompt: prompt.value,
      confirmed: action === 'export',
    });
    if (action === 'export')
      saveBlob(
        Uint8Array.from(atob(result.base64), (c) => c.charCodeAt(0)),
        result.name,
        'application/zip',
      );
  }, '操作已完成');
}
</script>
<template>
  <Status :busy="busy" :error="error" :notice="notice" />
  <template v-if="data">
    <div class="pane">
      <span class="chip">{{ data.project.code }}</span>
      <h2>{{ data.project.title }}</h2>
      <p>{{ data.project.requirements }}</p>
      <small>{{ data.project.qualifications }}</small>
    </div>
    <div v-if="!data.draft" class="pane">
      <button :disabled="busy" @click="run(() => post('/assist/' + id), '已创建文稿')">
        建立申报草稿
      </button>
    </div>
    <template v-else>
      <article class="pane">
        <div class="line">
          <h2>{{ data.draft.title }}</h2>
          <span class="chip">
            V{{ data.draft.version }} · {{ data.draft.locked ? '已锁定' : data.draft.reviewStatus }}
          </span>
        </div>
        <textarea rows="14" aria-label="申报文稿" v-model="text" :readonly="data.draft.locked" />
        <template v-if="!data.draft.locked">
          <input v-model="prompt" class="full mt-2" placeholder="生成或润色要求（选填）" />
          <div class="actions mt-3">
            <button :disabled="busy" @click="act('save')">保存文稿</button>
            <button
              class="secondary"
              v-for="[op, label] in [
                ['generate', '生成初稿'],
                ['review', '审查材料'],
                ['polish', '润色建议'],
                ['submit', '标记线下已提交'],
              ]"
              :disabled="busy"
              @click="act(op)"
              :key="op"
            >
              {{ label }}
            </button>
          </div>
        </template>
        <details v-if="data.draft.reviewReport">
          <summary>审查报告</summary>
          <p class="copy">{{ data.draft.reviewReport }}</p>
        </details>
        <details v-if="data.draft.polishedContent">
          <summary>润色建议</summary>
          <p class="copy">{{ data.draft.polishedContent }}</p>
          <button v-if="!data.draft.locked" class="secondary" @click="text = data.draft.polishedContent">
            采用建议并编辑
          </button>
        </details>
        <button class="secondary mt-3" :disabled="busy" @click="act('export')">导出材料包</button>
      </article>
      <div class="pane">
        <h2>成果证据</h2>
        <div v-for="a in data.evidence" :key="a.id" class="item line">
          <span>{{ a.title }}</span>
          <button
            v-if="!data.draft.locked"
            class="secondary"
            @click="text += '\n' + a.title + '：' + a.description"
          >
            插入正文
          </button>
        </div>
      </div>
    </template>
    <Files :items="data.files" :fields="{ projectId: id }" :run="run" :busy="busy" />
  </template>
</template>

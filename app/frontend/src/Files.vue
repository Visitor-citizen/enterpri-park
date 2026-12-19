<script setup>
import { actor } from './router';
import { api } from './api';
import { sendFile } from './tools';
const props = defineProps({ items: Array, fields: Object, run: Function, busy: Boolean });
function upload(ev) {
  const file = ev.target.files[0];
  if (file) props.run(() => sendFile(file, props.fields), '附件已上传');
  ev.target.value = '';
}
</script>
<template>
  <div class="pane">
    <h2>附件</h2>
    <input
      :disabled="busy"
      type="file"
      accept=".pdf,.doc,.docx,.jpg,.jpeg,.png"
      aria-label="上传附件"
      @change="upload"
    />
    <div v-for="f in items" :key="f.id" class="item line">
      <a :href="'/api/files/' + f.id">{{ f.name }} · {{ Math.ceil(f.size / 1024) }} KB</a>
      <button
        v-if="f.ownerId === actor.id"
        class="secondary"
        @click="run(() => api('/files/' + f.id, { method: 'DELETE' }), '已删除')"
      >
        删除
      </button>
    </div>
  </div>
</template>

<script setup>
defineProps({ busy: Boolean, error: String, notice: String });
</script>
<template>
  <p v-if="error" class="error" role="alert">{{ error }}</p>
  <p v-else-if="notice" class="success" role="status">{{ notice }}</p>
  <p v-else-if="busy" class="muted" role="status">正在处理…</p>
</template>

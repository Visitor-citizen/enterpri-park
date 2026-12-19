<script setup>
defineProps({ fields: Array, model: Object });
</script>
<template>
  <div class="fields">
    <label
      v-for="field in fields"
      :key="field[0]"
      :class="{ wide: field[2] === 'text', check: field[2] === 'check' }"
    >
      <span>{{ field[1] }}</span>
      <textarea
        v-if="field[2] === 'text'"
        v-model="model[field[0]]"
        rows="3"
        :required="field[3] === true"
      />
      <select v-else-if="Array.isArray(field[2])" v-model="model[field[0]]">
        <option v-for="x in field[2]" :value="x" :key="x">{{ x }}</option>
      </select>
      <input v-else-if="field[2] === 'check'" type="checkbox" v-model="model[field[0]]" />
      <input
        v-else-if="field[2] === 'number'"
        type="number"
        v-model.number="model[field[0]]"
        :required="field[3] === true"
      />
      <input v-else v-model="model[field[0]]" :type="field[2] || 'text'" :required="field[3] === true" />
    </label>
  </div>
</template>

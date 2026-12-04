<template>
  <van-field :model-value="modelValue" :type="visible ? 'text' : 'password'"
    autocapitalize="off" :spellcheck="false" @update:model-value="$emit('update:modelValue', $event)">
    <template #button>
      <button class="password-toggle" type="button" :aria-pressed="visible" @click="visible = !visible">
        {{ visible ? '隐藏' : '显示' }}
      </button>
    </template>
  </van-field>
</template>

<script setup>
import { ref } from 'vue';

defineProps({ modelValue: String });
defineEmits(['update:modelValue']);
const visible = ref(false);
</script>

<style scoped>
.password-toggle { min-height: 32px; margin: 0; padding: 0 8px; border: 0; color: #24553c; background: #edf4e9; border-radius: 6px; }
</style>

<template>
  <router-link class="club-back" to="/main/mine">‹ 我的</router-link>
  <h1>站内通知</h1>
  <p>{{ unread }} 条未读</p>
  <p v-if="error" class="club-error" role="alert">{{ error }}</p>
  <p v-if="!items.length && !error && !loading">暂无通知。</p>
  <article v-for="item in items" :key="item.id" class="club-panel">
    <p>{{ item.message }}</p>
    <p class="club-meta">{{ when(item.created_at.replace(' ', 'T') + 'Z') }}</p>
    <div class="club-actions">
      <button v-if="!item.read_at" class="club-cta" :disabled="loading" @click="read(item)">标为已读</button>
      <button v-if="item.action_id" class="club-cta" :disabled="loading" @click="open(item)">查看球局</button>
    </div>
  </article>
  <button v-if="items.length && more" class="club-cta" :disabled="loading" @click="load(true)">加载更早通知</button>
</template>

<script setup>
import { ref } from 'vue';
import { useRouter } from 'vue-router';
import { clubApi, when } from '@/clubApi';

const router = useRouter();
const emit = defineEmits(['notifications-changed']);
const items = ref([]);
const unread = ref(0);
const more = ref(false);
const error = ref('');
const loading = ref(false);

async function load(append = false) {
  loading.value = true;
  error.value = '';
  try {
    const data = await clubApi('/notifications', { query: { before: append ? items.value.at(-1)?.id : null } });
    unread.value = data.unread;
    items.value = append ? [...items.value, ...data.items] : data.items;
    more.value = data.items.length === 50;
  } catch (failure) {
    error.value = failure.message;
  } finally {
    loading.value = false;
  }
}

async function read(item) {
  if (item.read_at) return;
  loading.value = true;
  try {
    await clubApi('/notifications/' + item.id + '/read', { method: 'POST' });
    item.read_at = new Date().toISOString();
    unread.value--;
    emit('notifications-changed');
  } catch (failure) {
    error.value = failure.message;
    throw failure;
  } finally {
    loading.value = false;
  }
}
async function open(item) {
  try {
    await read(item);
  } catch {
    return;
  }
  await router.push('/main/events/' + item.action_id);
}

load();
</script>

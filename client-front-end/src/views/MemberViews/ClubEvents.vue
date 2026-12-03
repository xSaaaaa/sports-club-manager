<template>
  <section class="club-hero">
    <h1>球局</h1>
    <p>找一场合适的球局，和俱乐部球友上场。</p>
  </section>
  <form class="club-filters" @submit.prevent="load()">
    <label>日期<input v-model="filters.day" type="date"></label>
    <label>区域<input v-model.trim="filters.district" placeholder="全部区域" list="event-districts">
      <datalist id="event-districts"><option v-for="district in districts" :key="district" :value="district" /></datalist>
    </label>
    <label>球局类型<select v-model="filters.format"><option value="">全部类型</option>
      <option v-for="format in formats" :key="format">{{ format }}</option></select></label>
    <label>水平<select v-model="filters.level"><option value="">全部水平</option>
      <option v-for="level in levels" :key="level" :value="level">{{ level.toFixed(1) }}</option></select></label>
    <label>招募状态<select v-model="filters.status"><option value="open">招募中及可候补</option>
      <option value="closed">报名已关闭</option></select></label>
    <button class="club-cta" type="submit" :disabled="loading">筛选球局</button>
  </form>
  <p v-if="error" class="club-error" role="alert">{{ error }}</p>
  <p v-if="loading" role="status">正在查找球局…</p>
  <p v-else-if="!items.length && !error">没有符合条件的球局。</p>
  <ClubEventCard v-for="event in items" :key="event.id" :event="event" />
  <button v-if="more" class="club-cta" :disabled="loading" @click="load(true)">加载更多</button>
</template>

<script setup>
import { reactive, ref } from 'vue';
import ClubEventCard from '@/components/ClubEventCard.vue';
import { clubApi, districts, formats, levels } from '@/clubApi';

const filters = reactive({ day: '', district: '', format: '', level: '', status: 'open' });
const items = ref([]);
const loading = ref(false);
const error = ref('');
const more = ref(false);
let applied = {};
async function load(append = false) {
  loading.value = true;
  error.value = '';
  if (!append) applied = { ...filters };
  try {
    const data = await clubApi('/events', { query: { ...applied, offset: append ? items.value.length : 0 } });
    items.value = append ? [...items.value, ...data.items] : data.items;
    more.value = data.more;
  } catch (failure) {
    error.value = failure.message;
  } finally {
    loading.value = false;
  }
}
load();
</script>

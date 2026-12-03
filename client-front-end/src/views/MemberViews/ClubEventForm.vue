<template>
  <router-link v-if="editing" class="club-back" :to="'/main/events/' + route.params.id">‹ 返回球局</router-link>
  <h1>{{ editing ? '编辑球局' : '发起球局' }}</h1>
  <p v-if="locked" class="club-note">已有其他报名或候补，关键条件如需变更，请取消后重新发起。</p>
  <p v-if="error" class="club-error" role="alert">{{ error }}</p>
  <p v-if="loading" role="status">正在准备表单…</p>
  <form v-if="!loading && ready" class="club-panel club-fields" @submit.prevent="submit">
    <label class="club-wide">球局名称<input v-model.trim="form.title" maxlength="80" :disabled="locked" required></label>
    <label>球局类型<select v-model="form.format" :disabled="locked" required>
      <option v-for="format in formats" :key="format">{{ format }}</option>
    </select></label>
    <label>人数上限（含你）<input v-model.number="form.max_num" type="number" min="2" max="16" :disabled="locked" required></label>
    <label class="club-wide">场馆<select v-model="form.venue_id" :disabled="locked" required @change="loadVenue">
      <option :value="null">请选择场馆</option>
      <option v-for="venue in venues" :key="venue.id" :value="venue.id">{{ venue.name }}</option>
    </select></label>
    <label>场地类型<select v-model="form.court_type_id" :disabled="locked">
      <option :value="null">待定</option>
      <option v-for="court in courts" :key="court.id" :value="court.id">{{ court.name }}</option>
    </select></label>
    <label>场号（选填）<input v-model.trim="form.court_number" maxlength="40" :disabled="locked"></label>
    <label class="club-time-field">开始时间（北京时间）<input v-model="form.open_time" type="datetime-local" :min="editing ? undefined : minStart" :disabled="locked" required></label>
    <label class="club-time-field">结束时间（北京时间）<input v-model="form.close_time" type="datetime-local" :min="form.open_time" :disabled="locked" required></label>
    <label>最低水平<select v-model="form.level_min" :disabled="locked">
      <option :value="null">不限</option><option v-for="level in levels" :key="level" :value="level">{{ level.toFixed(1) }}</option>
    </select></label>
    <label>最高水平<select v-model="form.level_max" :disabled="locked">
      <option :value="null">不限</option><option v-for="level in levels" :key="level" :value="level">{{ level.toFixed(1) }}</option>
    </select></label>
    <label class="club-wide">场地预订状态<select v-model="form.booking_status">
      <option value="pending">待预订</option><option value="confirmed">已确认</option>
    </select></label>
    <label>预计最低费用（元/人）<input v-model="form.fee_min" type="number" min="0" max="10000" step="0.01"></label>
    <label>预计最高费用（元/人）<input v-model="form.fee_max" type="number" min="0" max="10000" step="0.01"></label>
    <label class="club-wide">费用备注<input v-model.trim="form.fee_note" maxlength="200"></label>
    <label class="club-wide">活动说明<textarea v-model.trim="form.description" maxlength="1000" /></label>
    <p class="club-wide club-meta">场地由球友自行预订，费用为线下 AA 参考。发布后你自动占一个名额。</p>
    <button class="club-wide club-cta primary" :disabled="busy">{{ editing ? '保存修改' : '发布球局' }}</button>
  </form>
</template>

<script setup>
import { reactive, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { clubApi, formats, levels, requestKey, shanghaiLocal } from '@/clubApi';

const route = useRoute();
const router = useRouter();
const editing = Boolean(route.params.id);
const minStart = shanghaiLocal(new Date(Date.now() + 31 * 60000));
const loading = ref(true);
const ready = ref(false);
const busy = ref(false);
const locked = ref(false);
const error = ref('');
const venues = ref([]);
const courts = ref([]);
const form = reactive({
  title: '', venue_id: null, court_type_id: null, court_number: '', format: '双打', max_num: 4,
  open_time: '', close_time: '', level_min: null, level_max: null,
  booking_status: 'pending', fee_min: '', fee_max: '', fee_note: '', description: '',
});
let version;
let signature;
let key;
let originalCourt;

async function loadVenue() {
  form.court_type_id = null;
  courts.value = venues.value.find(item => item.id === form.venue_id)?.courts || [];
}

async function load() {
  try {
    let offset = 0;
    while (true) {
      const data = await clubApi('/venues', { query: { offset } });
      venues.value.push(...data.items);
      if (!data.more) break;
      offset += data.items.length;
    }
    if (editing) {
      const event = await clubApi('/events/' + route.params.id);
      if (!event.owner || event.legacy || !['open', 'closed'].includes(event.status)) throw new Error('当前球局无法编辑。');
      for (const field of Object.keys(form)) form[field] = event[field];
      form.open_time = event.open_time.slice(0, 16);
      form.close_time = event.close_time.slice(0, 16);
      form.fee_min = event.fee_min === null ? '' : event.fee_min / 100;
      form.fee_max = event.fee_max === null ? '' : event.fee_max / 100;
      version = event.version;
      locked.value = event.has_other_participants;
      originalCourt = event.court_type_id;
      if (!venues.value.some(venue => venue.id === event.venue_id)) {
        venues.value.push({ id: event.venue_id, name: event.venue_name, courts: [] });
      }
      await loadVenue();
      if (originalCourt && !courts.value.some(court => court.id === originalCourt)) {
        courts.value = [...courts.value, { id: originalCourt, name: '原场地类型（已下架）' }];
      }
      form.court_type_id = originalCourt;
    } else if (venues.value.some(venue => venue.id === Number(route.query.venue))) {
      form.venue_id = Number(route.query.venue);
      await loadVenue();
    }
    if (!venues.value.length) error.value = '暂无上架场馆，请联系管理员。';
    ready.value = venues.value.length > 0;
  } catch (failure) {
    error.value = failure.message;
  } finally {
    loading.value = false;
  }
}

async function submit() {
  if (busy.value) return;
  busy.value = true;
  error.value = '';
  try {
    const toCents = value => value === '' ? null : Math.round(Number(value) * 100);
    const low = toCents(form.fee_min);
    const high = toCents(form.fee_max);
    const body = {
      ...form, open_time: form.open_time + ':00+08:00', close_time: form.close_time + ':00+08:00',
      fee_min: low ?? high, fee_max: high ?? low,
    };
    if (editing) body.version = version;
    const current = JSON.stringify(body);
    if (signature !== current) {
      signature = current;
      key = requestKey();
    }
    const result = await clubApi(editing ? '/events/' + route.params.id : '/events', {
      method: editing ? 'PUT' : 'POST', body, key,
    });
    await router.replace('/main/events/' + result.id);
  } catch (failure) {
    error.value = failure.message;
  } finally {
    busy.value = false;
  }
}

load();
</script>

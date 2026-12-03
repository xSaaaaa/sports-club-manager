<template>
  <div>
    <p v-if="error" class="ops-error" role="alert">{{ error }}</p>
    <p v-if="message" role="status">{{ message }}</p>
    <button :disabled="busy" @click="edit('venues')">新增场馆</button>

    <section v-if="kind" class="ops-panel">
      <form class="ops-form" @submit.prevent="save">
        <h2>{{ selectedId ? '编辑' : '新增' }}{{ labels[kind] }}</h2>
        <label v-for="field in fields[kind]" :key="field.name">
          <input v-if="field.type === 'checkbox'" type="checkbox" v-model="form[field.name]">
          {{ field.label }}
          <select v-if="field.options" v-model="form[field.name]" :required="field.required">
            <option v-for="option in field.options" :key="option[0]" :value="option[0]">{{ option[1] }}</option>
          </select>
          <input v-else-if="field.type !== 'checkbox'" v-model="form[field.name]" :type="field.type || 'text'"
            :required="field.required" :min="field.min" :max="field.max" :step="field.step" :placeholder="field.placeholder">
        </label>
        <div class="ops-row">
          <button type="button" @click="kind = ''">收起</button>
          <button :disabled="busy">保存{{ labels[kind] }}</button>
        </div>
      </form>
    </section>

    <p v-if="!venues.length && !busy">暂无场馆资料。</p>
    <article v-for="venue in venues" :key="venue.id" class="ops-panel">
      <h2>{{ venue.name }} <small>{{ venue.active ? '已上架' : '已下架' }} · {{ freshness[venue.freshness] }}</small></h2>
      <p>{{ venue.district }} · {{ venue.address }}</p>
      <div class="ops-row">
        <button @click="edit('venues', venue)">编辑场馆</button>
        <button @click="edit('courts', null, venue.id)">新增场地类型</button>
        <button @click="showHistory('venues', venue)">核实历史</button>
      </div>
      <details v-for="court in venue.courts" :key="court.id" class="ops-panel">
        <summary>{{ court.name }} · {{ court.indoor ? '室内' : '室外' }} · {{ court.surface }} · {{ court.court_count }} 片 · {{ court.active ? '已上架' : '已下架' }}</summary>
        <div class="ops-row">
          <button @click="edit('courts', court, venue.id)">编辑场地</button>
          <button @click="edit('prices', null, court.id)">新增价格时段</button>
        </div>
        <p v-if="!court.prices.length">暂无参考价格时段。</p>
        <ul class="ops-list">
          <li v-for="price in court.prices" :key="price.id">
            {{ price.holiday ? '节假日' : '非节假日' }} · 周{{ weekdays[price.weekday - 1] }} · {{ price.start_time }}–{{ price.end_time }}
            · ¥{{ price.amount / 100 }}/小时 · {{ freshness[price.freshness] }}{{ price.active ? '' : ' · 已下架' }}
            <button @click="edit('prices', price, court.id)">编辑价格</button>
            <button @click="showHistory('venue_prices', price)">价格历史</button>
          </li>
        </ul>
      </details>
    </article>

    <dialog ref="historyDialog">
      <h2>核实与变更历史</h2>
      <p v-if="!history.length">暂无变更。</p>
      <article v-for="row in history" :key="row.id" class="ops-panel">
        <p>{{ timestamp(row.created_at) }} · 操作者 {{ row.actor_id }}</p>
        <pre>{{ row.detail }}</pre>
      </article>
      <button @click="historyDialog.close()">关闭</button>
    </dialog>
  </div>
</template>

<script setup>
import { nextTick, reactive, ref } from 'vue';
import { clubApi } from '@/clubApi';

const venues = ref([]);
const form = reactive({});
const kind = ref('');
const selectedId = ref(null);
const parentId = ref(null);
const busy = ref(false);
const error = ref('');
const message = ref('');
const history = ref([]);
const historyDialog = ref(null);
const labels = { venues: '场馆', courts: '场地类型', prices: '价格规则' };
const freshness = { verified: '已核实', unverified: '待核实', stale: '核实已过期' };
const weekdays = ['一', '二', '三', '四', '五', '六', '日'];
const timestamp = utc => new Date(utc.replace(' ', 'T') + 'Z').toLocaleString('zh-CN', { timeZone: 'Asia/Shanghai' });
const active = { name: 'active', label: '上架', type: 'checkbox', initial: true };
const verification = [
  { name: 'verification', label: '核实状态', initial: 'unverified', options: [['unverified', '待核实'], ['verified', '已核实']] },
  { name: 'verified_on', label: '核实日期（北京时间）', type: 'date' },
  { name: 'source', label: '信息来源' },
];
const photo = { name: 'photo', label: '图片地址', placeholder: '站内路径或 HTTPS 地址' };
const fields = {
  venues: [
    { name: 'name', label: '场馆名称', required: true },
    { name: 'district', label: '行政区', required: true },
    { name: 'address', label: '详细地址', required: true },
    { name: 'latitude', label: '纬度（WGS84）', type: 'number', step: 'any', min: -90, max: 90 },
    { name: 'longitude', label: '经度（WGS84）', type: 'number', step: 'any', min: -180, max: 180 },
    { name: 'contact', label: '联系方式' }, { name: 'hours', label: '营业说明' }, { name: 'parking', label: '停车说明' },
    photo, active, ...verification,
  ],
  courts: [
    { name: 'name', label: '场地类型', required: true },
    { name: 'indoor', label: '室内场地', type: 'checkbox', initial: false },
    { name: 'surface', label: '地面类型', required: true },
    { name: 'court_count', label: '场地数量', type: 'number', min: 1, max: 300, required: true, initial: 1 },
    photo, active,
  ],
  prices: [
    { name: 'weekday', label: '适用星期', options: weekdays.map((label, index) => [index + 1, '周' + label]), initial: 1 },
    { name: 'start_time', label: '开始时刻', placeholder: '08:00', required: true },
    { name: 'end_time', label: '结束时刻', placeholder: '22:00，可填 24:00', required: true },
    { name: 'holiday', label: '仅用于节假日', type: 'checkbox', initial: false },
    { name: 'amount', label: '参考价（元/场/小时）', type: 'number', min: 0, max: 10000, step: '0.01', required: true },
    { name: 'lighting', label: '灯光费（元/小时）', type: 'number', min: 0, max: 10000, step: '0.01', initial: 0 },
    { name: 'conditions', label: '特殊条件' }, active, ...verification,
  ],
};

async function load() {
  venues.value = (await clubApi('/venues')).items;
}
async function edit(type, item = null, parent = null) {
  kind.value = type;
  selectedId.value = item?.id ?? null;
  parentId.value = parent;
  error.value = '';
  message.value = '';
  Object.keys(form).forEach(key => delete form[key]);
  for (const field of fields[type]) {
    const value = item?.[field.name] ?? field.initial ?? '';
    form[field.name] = field.type === 'checkbox' ? Boolean(value) :
      type === 'prices' && ['amount', 'lighting'].includes(field.name) && item ? value / 100 : value;
  }
  await nextTick();
  document.querySelector('.ops-form')?.scrollIntoView({ block: 'nearest' });
}
async function save() {
  busy.value = true;
  error.value = '';
  message.value = '';
  const data = { ...form };
  if (kind.value === 'venues') {
    for (const field of ['latitude', 'longitude']) data[field] = data[field] === '' ? null : Number(data[field]);
  } else if (kind.value === 'courts') {
    data.venue_id = parentId.value;
  } else {
    data.court_type_id = parentId.value;
    for (const field of ['amount', 'lighting']) data[field] = Math.round(Number(data[field]) * 100);
  }
  if ('verified_on' in data) data.verified_on ||= null;
  try {
    await clubApi('/' + kind.value + (selectedId.value ? '?item_id=' + selectedId.value : ''), { method: 'POST', body: data });
    message.value = labels[kind.value] + '已保存。';
    kind.value = '';
    await load();
  } catch (failure) {
    error.value = failure.message;
  } finally {
    busy.value = false;
  }
}
async function showHistory(table, item) {
  try {
    history.value = (await clubApi('/venues/history/' + table + '/' + item.id)).items;
    historyDialog.value.showModal();
  } catch (failure) {
    error.value = failure.message;
  }
}
load().catch(failure => { error.value = failure.message; });
</script>

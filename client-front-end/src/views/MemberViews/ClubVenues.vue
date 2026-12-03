<template>
  <p v-if="error" class="club-error" role="alert">{{ error }}</p>
  <p v-if="loading" role="status">正在加载场馆…</p>
  <template v-if="!id">
    <h1>场馆</h1>
    <p>参考价格以场馆实际报价为准。订场前请联系场馆。</p>
    <form class="club-filters" @submit.prevent="load()">
      <label>区域<input v-model.trim="filters.district" list="venue-districts" placeholder="全部区域"></label>
      <datalist id="venue-districts"><option v-for="district in districts" :key="district" :value="district" /></datalist>
      <label>室内外<select v-model="filters.indoor"><option value="">全部</option><option value="true">室内</option><option value="false">室外</option></select></label>
      <div v-show="showMore" id="venue-more-filters" class="club-wide club-fields">
        <label>地面类型<input v-model.trim="filters.surface" placeholder="全部地面"></label>
        <label>场地类型<input v-model.trim="filters.court_type" placeholder="全部场地"></label>
        <label>最低参考价（元/小时）<input v-model="filters.min_price" type="number" min="0" step="0.01"></label>
        <label>最高参考价（元/小时）<input v-model="filters.max_price" type="number" min="0" step="0.01"></label>
      </div>
      <button class="club-cta primary" :disabled="loading">筛选场馆</button>
      <button class="club-cta" type="button" aria-controls="venue-more-filters" :aria-expanded="showMore"
        @click="showMore = !showMore">{{ showMore ? '收起筛选' : '更多筛选' }}</button>
    </form>
    <button class="club-cta venue-map-toggle" type="button" @click="mapOpen = !mapOpen">{{ mapOpen ? '隐藏地图' : '场馆地图' }}</button>
    <section v-if="mapOpen" class="club-panel">
      <label v-if="withCoordinates.length" class="club-field">选择地图上的场馆
        <select v-model="mapId"><option v-for="item in withCoordinates" :key="item.id" :value="item.id">{{ item.name }}</option></select>
      </label>
      <iframe v-if="mapVenue" class="club-map" title="场馆位置地图（OpenStreetMap）" :src="mapUrl(mapVenue)" loading="lazy" referrerpolicy="no-referrer" />
      <p v-else>当前筛选结果暂无可显示的坐标。</p>
    </section>
    <p v-if="!items.length && !loading && !error">没有符合条件的场馆。</p>
    <router-link v-for="item in items" :key="item.id" class="club-card" :to="'/main/venues/' + item.id">
      <div class="club-card-top"><h2>{{ item.name }}</h2><span class="club-label">{{ freshness[item.freshness] }}</span></div>
      <p>{{ item.district }} · {{ item.address }}</p>
      <p class="club-meta">{{ item.price_low === null ? '暂无核实的常规参考价' : priceRange(item) }}</p>
    </router-link>
    <button v-if="more" class="club-cta" :disabled="loading" @click="load(true)">加载更多</button>
  </template>
  <template v-else-if="venue">
    <router-link class="club-back" to="/main/venues">‹ 场馆列表</router-link>
    <section class="club-panel">
      <img v-if="venue.photo" :src="venue.photo" class="club-photo" alt="" referrerpolicy="no-referrer">
      <h1>{{ venue.name }}</h1>
      <p>{{ venue.district }} · {{ venue.address }}</p>
      <p v-if="venue.hours">营业说明：{{ venue.hours }}</p>
      <p v-if="venue.parking">停车说明：{{ venue.parking }}</p>
      <p v-if="venue.contact">联系场馆：{{ venue.contact }}</p>
      <p class="club-meta">{{ freshness[venue.freshness] }}<span v-if="venue.verified_on"> · {{ venue.verified_on }}</span><span v-if="venue.source"> · {{ venue.source }}</span></p>
      <div class="club-actions">
        <router-link class="club-cta primary" :to="{ path: '/main/create', query: { venue: venue.id } }">在这发起球局</router-link>
        <a class="club-cta" :href="navigation(venue)" target="_blank" rel="noopener noreferrer">高德地图导航</a>
        <a v-if="phone" class="club-cta" :href="'tel:' + phone">拨打电话</a>
        <button v-if="venue.latitude !== null" class="club-cta" @click="mapOpen = !mapOpen">{{ mapOpen ? '隐藏地图' : '查看地图' }}</button>
      </div>
      <iframe v-if="mapOpen" class="club-map" title="场馆位置地图（OpenStreetMap）" :src="mapUrl(venue)" loading="lazy" referrerpolicy="no-referrer" />
    </section>
    <p class="club-note">参考价格以场馆实际报价为准。节假日未列明已核实的适用价格时，请向场馆核实。</p>
    <section v-for="court in venue.courts" :key="court.id" class="club-panel">
      <img v-if="court.photo" :src="court.photo" class="club-photo" alt="" referrerpolicy="no-referrer">
      <h2>{{ court.name }}</h2>
      <p>{{ court.indoor ? '室内' : '室外' }} · {{ court.surface }} · {{ court.court_count }} 片</p>
      <p v-if="!court.prices.length" class="club-meta">暂无参考价格。</p>
      <ul v-else class="club-list">
        <li v-for="price in court.prices" :key="price.id">
          <div class="club-card-top">
            <strong>{{ price.holiday ? '节假日' : '非节假日' }} · 周{{ weekdays[price.weekday - 1] }} {{ price.start_time }}–{{ price.end_time }}</strong>
            <span class="club-label">{{ freshness[price.freshness] }}</span>
          </div>
          <p v-if="price.amount !== null">¥{{ money(price.amount) }}/小时<span v-if="price.lighting"> · 灯光费 ¥{{ money(price.lighting) }}/小时</span></p>
          <p v-if="price.conditions">{{ price.conditions }}</p>
          <p class="club-meta">
            {{ [price.source, price.verified_on].filter(Boolean).join(' · ') }}
            <span v-if="price.freshness === 'stale'"> · 核实已过期，请联系场馆</span>
          </p>
        </li>
      </ul>
    </section>
  </template>
</template>

<script setup>
import { computed, reactive, ref } from 'vue';
import { useRoute } from 'vue-router';
import { clubApi, districts, money } from '@/clubApi';

const id = useRoute().params.id;
const filters = reactive({ district: '', indoor: '', surface: '', court_type: '', min_price: '', max_price: '' });
const weekdays = ['一', '二', '三', '四', '五', '六', '日'];
const freshness = { verified: '已核实', stale: '核实已过期', unverified: '待核实' };
const items = ref([]);
const venue = ref(null);
const error = ref('');
const loading = ref(false);
const more = ref(false);
const showMore = ref(false);
const mapOpen = ref(false);
const mapId = ref(null);
const withCoordinates = computed(() => items.value.filter(item => item.latitude !== null));
const mapVenue = computed(() => withCoordinates.value.find(item => item.id === mapId.value) || withCoordinates.value[0]);
const phone = computed(() => venue.value?.contact.match(/(?:\d{3,4}[- ]?)?\d{7,11}/)?.[0]);
let applied = {};

function mapUrl(item) {
  const { longitude: lng, latitude: lat } = item;
  const query = new URLSearchParams({
    bbox: [lng - 0.012, lat - 0.008, lng + 0.012, lat + 0.008].join(','),
    marker: [lat, lng].join(','), layer: 'mapnik',
  });
  return 'https://www.openstreetmap.org/export/embed.html?' + query;
}

function navigation(item) {
  const query = new URLSearchParams({ keywords: item.name, city: '常州', src: 'cztc', coordinate: 'gaode' });
  return 'https://uri.amap.com/search?' + query;
}

function priceRange(item) {
  const low = money(item.price_low);
  const high = money(item.price_high);
  return '常规参考价 ¥' + (low === high ? low : low + '–' + high) + '/小时';
}

async function load(append = false) {
  error.value = '';
  loading.value = true;
  try {
    if (id) {
      venue.value = await clubApi('/venues/' + id);
      return;
    }
    if (!append) {
      const cents = value => value === '' ? '' : Math.round(value * 100);
      applied = { ...filters, min_price: cents(filters.min_price), max_price: cents(filters.max_price) };
    }
    const result = await clubApi('/venues', { query: { ...applied, offset: append ? items.value.length : 0 } });
    items.value = append ? [...items.value, ...result.items] : result.items;
    more.value = result.more;
    if (!withCoordinates.value.some(item => item.id === mapId.value)) mapId.value = withCoordinates.value[0]?.id;
  } catch (failure) {
    error.value = failure.message;
  } finally {
    loading.value = false;
  }
}
load();
</script>

<style scoped>
.venue-map-toggle { margin-bottom: 12px; }
</style>

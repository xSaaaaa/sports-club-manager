<template>
  <router-link class="club-card" :to="'/main/events/' + event.id">
    <div class="club-card-top">
      <h2>{{ event.title }}</h2>
      <span class="club-label">{{ status }}</span>
    </div>
    <p>{{ when(event.open_time) }} · {{ event.venue_name }}</p>
    <p class="club-meta">
      {{ event.format || '网球' }}<template v-if="!event.legacy"> · {{ event.booking_status === 'confirmed' ? '场地已确认' : '场地待预订' }}</template>
    </p>
    <div class="club-card-top">
      <span class="club-meta">{{ fee }} · {{ level }}</span>
      <strong class="club-capacity" aria-label="已报名人数和上限">{{ event.confirmed }}/{{ event.max_num }}</strong>
    </div>
  </router-link>
</template>

<script setup>
import { computed } from 'vue';
import { money, statuses, when } from '@/clubApi';

const props = defineProps({ event: { type: Object, required: true } });
const status = computed(() => {
  const event = props.event;
  if (event.legacy) return '历史记录';
  return event.status === 'open' && event.confirmed >= event.max_num ? '候补开放' : statuses[event.status];
});
const fee = computed(() => {
  const { fee_min: low, fee_max: high, legacy_fee: legacy } = props.event;
  if (low === null) return legacy || '费用待确认';
  return '预计 ¥' + (low === high ? money(low) : money(low) + '–' + money(high)) + '/人';
});
const level = computed(() => {
  const { level_min: low, level_max: high, legacy_level: legacy } = props.event;
  return low === null ? legacy || '不限水平' : '水平 ' + low.toFixed(1) + '–' + high.toFixed(1);
});
</script>

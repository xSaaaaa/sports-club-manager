<template>
  <div class="club-shell">
    <header class="club-masthead">
      <router-link to="/main/events" class="club-brand">
        <img :src="logo" width="34" height="34" alt=""> 常网俱乐部
      </router-link>
      <router-link class="club-bell" to="/main/notifications" aria-label="站内通知">
        <van-icon name="bell" size="22" />
        <span v-if="unread" class="club-bell-count">{{ unread }}</span>
      </router-link>
    </header>
    <main class="club-page" id="club-content">
      <router-view :key="$route.path" @notifications-changed="loadUnread" />
    </main>
    <nav class="club-tabs" aria-label="会员导航">
      <router-link v-for="tab in tabs" :key="tab.path" :to="tab.path"
        :class="{ 'club-tab-active': $route.path.startsWith(tab.path) || (tab.text === '我的' && $route.path.includes('notifications')) }">
        <van-icon :name="tab.icon" size="22" /><span>{{ tab.text }}</span>
      </router-link>
    </nav>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue';
import { useRoute } from 'vue-router';
import { clubApi } from '@/clubApi';
import logo from '../../../public/club.svg';
import '@/assets/club-member.css';

const route = useRoute();
const unread = ref(0);
const tabs = [
  { path: '/main/events', text: '球局', icon: 'apps-o' },
  { path: '/main/venues', text: '场馆', icon: 'location-o' },
  { path: '/main/create', text: '发起', icon: 'add-o' },
  { path: '/main/mine', text: '我的', icon: 'user-o' },
];

async function loadUnread() {
  try {
    unread.value = (await clubApi('/notifications', { activity: false })).unread;
  } catch {
    unread.value = 0;
  }
}
watch(() => route.path, loadUnread, { immediate: true });
</script>

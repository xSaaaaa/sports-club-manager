<template>
  <h1>我的</h1>
  <p v-if="error" class="club-error" role="alert">{{ error }}</p>
  <p v-if="notice" role="status">{{ notice }}</p>
  <section v-if="profile" class="club-panel">
    <h2>{{ profile.name || profile.username }}</h2>
    <p>会员状态：{{ membershipText[profile.membership] }}</p>
    <div class="club-actions">
      <router-link v-if="profile.membership === 'rejected'" class="club-cta primary" :to="{ name: 'register', query: { next: route.query.next } }">重新申请入会</router-link>
      <router-link v-if="active" class="club-cta" to="/main/mine/profile">个人资料</router-link>
      <router-link class="club-cta" to="/main/notifications">站内通知</router-link>
      <button class="club-cta" @click="logout">退出登录</button>
    </div>
  </section>
  <template v-if="active">
    <form v-if="editing" class="club-panel club-fields" @submit.prevent="save">
      <label class="club-wide">昵称<input v-model.trim="form.name" maxlength="40" required></label>
      <label>自评水平<select v-model="form.tennis_level" required>
        <option :value="null" disabled>请选择</option><option v-for="level in levels" :key="level" :value="level">{{ level.toFixed(1) }}</option>
      </select></label>
      <label>常打区域<input v-model.trim="form.district" maxlength="40" list="my-districts">
        <datalist id="my-districts"><option v-for="area in districts" :key="area" :value="area" /></datalist>
      </label>
      <button class="club-wide club-cta primary" :disabled="loading">保存个人资料</button>
    </form>
    <template v-else>
      <div class="club-actions" aria-label="我的球局分类">
        <button v-for="(label, value) in categories" :key="value" class="club-cta"
          :class="{ primary: category === value }" :aria-pressed="category === value" @click="select(value)">{{ label }}</button>
      </div>
      <p v-if="loading" role="status">正在加载球局…</p>
      <p v-else-if="!items.length && !error">该分类暂无球局。</p>
      <ClubEventCard v-for="event in items" :key="event.id" :event="event" />
      <button v-if="more" class="club-cta" :disabled="loading" @click="load(true)">加载更多</button>
    </template>
  </template>
  <section class="club-panel">
    <h2>俱乐部规则与隐私</h2>
    <p>请按时到场，临近开场退出后请联系发起人。候补自动补位需本人同意。场地由球友自行预订，费用在线下 AA。</p>
    <p>球局和场馆资料仅供正常会员查看。球局名单展示昵称和自评水平。帐号与审核记录供俱乐部运维使用。请勿转发会员个人资料。</p>
    <router-link to="/privacy">查看隐私说明</router-link>
  </section>
  <section v-if="active" class="club-panel">
    <h2>历史功能</h2>
    <div class="club-actions">
      <router-link class="club-cta" to="/main/records">旧版报名与签到</router-link>
      <router-link v-if="legacyStaff" class="club-cta" to="/staff">旧版组织与扫码</router-link>
      <router-link class="club-cta" to="/main/others">密码与联系方式</router-link>
    </div>
  </section>
</template>

<script setup>
import { computed, reactive, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import Cookies from 'js-cookie';
import ClubEventCard from '@/components/ClubEventCard.vue';
import { clubApi, districts, levels } from '@/clubApi';

const route = useRoute();
const router = useRouter();
const editing = route.path.endsWith('/profile');
const profile = ref(null);
const active = computed(() => profile.value?.membership === 'active');
const items = ref([]);
const category = ref('organized');
const more = ref(false);
const error = ref('');
const notice = ref('');
const loading = ref(false);
const legacyStaff = ref(false);
const form = reactive({ name: '', tennis_level: null, district: '' });
const categories = { organized: '我发起的', confirmed: '我报名的', waitlisted: '我的候补', history: '历史球局' };
const membershipText = { active: '正常', pending: '待审核', rejected: '未通过', suspended: '已停用', restricted: '受限，请联系俱乐部' };

async function load(append = false) {
  loading.value = true;
  error.value = '';
  try {
    const data = await clubApi('/events', { query: { category: category.value, offset: append ? items.value.length : 0 } });
    items.value = append ? [...items.value, ...data.items] : data.items;
    more.value = data.more;
  } catch (failure) {
    error.value = failure.message;
  } finally {
    loading.value = false;
  }
}
async function select(value) {
  if (loading.value || category.value === value) return;
  category.value = value;
  items.value = [];
  more.value = false;
  await load();
}

async function initialize() {
  try {
    profile.value = await clubApi('/me');
    legacyStaff.value = profile.value.legacy_staff;
    if (editing) {
      for (const key of Object.keys(form)) form[key] = profile.value[key] ?? form[key];
    } else if (active.value) {
      await load();
    }
  } catch (failure) {
    error.value = failure.message;
  }
}

async function save() {
  loading.value = true;
  error.value = '';
  try {
    profile.value = await clubApi('/me', { method: 'PUT', body: form });
    notice.value = '个人资料已保存。';
  } catch (failure) {
    error.value = failure.message;
  } finally {
    loading.value = false;
  }
}

async function logout() {
  try {
    await fetch('/api/user/logout', { method: 'POST', body: new URLSearchParams({ token: Cookies.get('token') }) });
  } finally {
    Cookies.remove('token');
    await router.replace('/inbox');
  }
}

initialize();
</script>

<template>
  <router-link class="club-back" to="/main/events">‹ 球局列表</router-link>
  <p v-if="error" class="club-error" role="alert">{{ error }}</p>
  <p v-if="notice" class="club-note" role="status">{{ notice }}</p>
  <p v-if="!event && !error" role="status">正在加载球局…</p>
  <template v-if="event">
    <section class="club-panel">
      <span class="club-label">{{ event.legacy ? '历史记录' : statuses[event.status] }}</span>
      <h1>{{ event.title }}</h1>
      <p>{{ when(event.open_time) }} 至 {{ when(event.close_time) }}</p>
      <p><router-link v-if="event.venue_id" :to="'/main/venues/' + event.venue_id">{{ event.venue_name }}</router-link>
        <span v-else>{{ event.venue_name }}</span><span v-if="event.court_number"> · {{ event.court_number }}</span>
      </p>
      <p class="club-meta">{{ event.format || '网球' }} · {{ event.legacy ? level : `${bookingStatus} · ${level}` }}</p>
      <p>已报名 <strong class="club-capacity">{{ event.confirmed }}/{{ event.max_num }}</strong></p>
      <p v-if="event.deadline">报名截止 {{ when(event.deadline) }}</p>
      <p>{{ fee }}</p>
      <p v-if="event.fee_note" class="club-pre">{{ event.fee_note }}</p>
      <p v-if="event.cancel_reason">取消原因：{{ event.cancel_reason }}</p>
      <p v-if="event.description" class="club-pre">{{ event.description }}</p>
    </section>

    <div v-if="!event.legacy" class="club-actions">
      <button v-if="event.status === 'open' && !participating && !full" @click="join(false)" class="club-cta primary" :disabled="busy">直接报名</button>
      <button v-if="event.status === 'open' && !participating && full" @click="join(true)" class="club-cta primary" :disabled="busy || !consent">加入候补</button>
      <button v-if="pregame && participating && !event.owner" @click="leave" class="club-cta danger" :disabled="busy">
        {{ event.my_confirmed ? '退出报名' : '退出候补' }}
      </button>
      <button class="club-cta" @click="share" :disabled="preparingShare">{{ inWeChat ? '分享球局' : '分享链接' }}</button>
      <button class="club-cta" @click="copy" :disabled="preparingShare">复制链接</button>
    </div>
    <label v-if="!event.legacy && event.status === 'open' && !participating && full" class="club-inline">
      <input v-model="consent" type="checkbox"> 我同意有空位时按候补顺序自动补位
    </label>
    <p v-if="!event.legacy && event.my_queue">你在候补队列第 {{ event.my_queue }} 位。</p>
    <p v-if="!event.legacy && event.my_confirmed && !event.owner">你已报名这场球局。</p>
    <label v-if="manualLink" class="club-field">长按复制此链接<input :value="shareUrl" readonly @focus="$event.target.select()"></label>

    <section v-if="event.owner && !event.legacy && pregame" class="club-panel">
      <h2>管理球局</h2>
      <div class="club-actions">
        <router-link class="club-cta" :to="'/main/events/' + event.id + '/edit'">编辑球局</router-link>
        <button v-if="event.status === 'open'" class="club-cta" :disabled="busy" @click="change('close')">关闭报名</button>
        <button v-else class="club-cta" :disabled="busy" @click="mode = 'reopen'">重新开放报名</button>
        <button class="club-cta danger" :disabled="busy" @click="mode = 'cancel'">取消球局</button>
      </div>
      <form v-if="mode === 'reopen'" @submit.prevent="change('reopen', { deadline: deadline ? deadline + ':00+08:00' : null })">
        <label class="club-field">报名截止时间（北京时间）
          <input v-model="deadline" type="datetime-local" :max="event.open_time?.slice(0, 16)" required>
        </label>
        <button class="club-cta primary" :disabled="busy">确认开放</button>
      </form>
      <form v-if="mode === 'cancel'" @submit.prevent="change('cancel', { reason })">
        <label class="club-field">取消原因<textarea v-model.trim="reason" maxlength="200" required /></label>
        <button class="club-cta danger" :disabled="busy">确认取消并通知成员</button>
      </form>
    </section>

    <section v-if="!event.legacy && event.status === 'playing' && (event.owner || event.my_confirmed && event.checkin_opened)" class="club-panel">
      <h2>自愿签到</h2>
      <button v-if="event.owner && !event.checkin_opened" class="club-cta" :disabled="busy" @click="checkin('')">开启签到</button>
      <template v-if="event.checkin_code">
        <vue-qrcode :value="event.checkin_code" :width="132" />
        <p class="club-pre">{{ event.checkin_code }}</p>
      </template>
      <p v-if="event.checked_in">你已签到。</p>
      <form v-if="event.owner && event.checkin_opened" @submit.prevent="checkin(code)">
        <label class="club-field">成员签到码<input v-model.trim="code" required maxlength="128"></label>
        <button class="club-cta" :disabled="busy">确认签到</button>
        <button class="club-cta" type="button" :disabled="busy" @click="scanner = true">扫码签到</button>
      </form>
      <QrScanner v-if="scanner" @close="scanner = false" @decode="scan" />
    </section>
    <p v-if="event.status === 'ended' && event.checked_in" class="club-note">签到记录：已签到。</p>

    <section class="club-panel">
      <h2>报名名单</h2>
      <p v-if="event.organizer">发起人 {{ event.organizer.name }}</p>
      <ul class="club-list"><li v-for="(person, index) in event.participants" :key="index">
        {{ person.name }} <span v-if="person.tennis_level" class="club-meta">· {{ person.tennis_level.toFixed(1) }}</span>
      </li></ul>
      <template v-if="event.queue?.length">
        <h2>候补名单</h2>
        <ol><li v-for="(person, index) in event.queue" :key="index">{{ person.name }}</li></ol>
      </template>
    </section>
    <details v-if="!event.owner && !event.legacy" class="club-panel">
      <summary>举报球局</summary>
      <form @submit.prevent="report">
        <label class="club-field">举报原因<textarea v-model.trim="reportReason" maxlength="200" required /></label>
        <button class="club-cta" :disabled="busy">提交举报</button>
      </form>
    </details>
  </template>
</template>

<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import QrScanner from '@/components/QrScanner.vue';
import { clubApi, money, requestKey, statuses, when } from '@/clubApi';
import { eventShareData, inWeChat, setWeChatEventShare } from '@/wechatShare';

const route = useRoute();
const router = useRouter();
const emit = defineEmits(['notifications-changed']);
const endpoint = '/events/' + route.params.id;
const event = ref(null);
const error = ref('');
const notice = ref('');
const busy = ref(false);
const consent = ref(false);
const reason = ref('');
const deadline = ref('');
const mode = ref('');
const reportReason = ref('');
const detailUrl = new URL('/main/events/' + route.params.id, location.origin).href;
const shareUrl = ref(detailUrl);
const preparingShare = ref(false);
let shareImage;
let invite;
let disposed = false;
let wechatShare = Promise.resolve(false);
const manualLink = ref(false);
const code = ref('');
const scanner = ref(false);
const pregame = computed(() => ['open', 'closed'].includes(event.value.status));
const participating = computed(() => event.value.my_confirmed || Boolean(event.value.my_queue));
const full = computed(() => event.value.confirmed >= event.value.max_num);
const bookingStatus = computed(() =>
  event.value.booking_status === 'confirmed' ? '场地已确认' : '场地待预订');
const level = computed(() => {
  const { level_min: low, level_max: high, legacy_level: legacy } = event.value;
  return low === null ? legacy || '不限水平' : '水平 ' + low.toFixed(1) + '–' + high.toFixed(1);
});
const fee = computed(() => {
  const { fee_min: low, fee_max: high, legacy_fee: legacy } = event.value;
  return low === null ? legacy || '预计费用待确认' :
    '预计 AA ¥' + (low === high ? money(low) : money(low) + '–' + money(high)) + '/人';
});
const pendingKeys = new Map();

watch(() => [event.value?.title, event.value?.open_time, event.value?.close_time, event.value?.venue_name,
  event.value?.format, event.value?.level_min, event.value?.level_max, route.fullPath], () => {
  if (inWeChat && event.value && !event.value.legacy && String(event.value.id) === route.params.id) {
    wechatShare = invite.then(() => disposed || String(event.value.id) !== route.params.id ? false :
      setWeChatEventShare(eventShareData(event.value, shareUrl.value, shareImage)));
  }
});
onBeforeUnmount(() => {
  disposed = true;
  setWeChatEventShare(null);
});

async function load() {
  event.value = await clubApi(endpoint);
  if (!event.value.legacy && !invite) {
    preparingShare.value = true;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 4500);
    invite = clubApi(endpoint + '/share', { method: 'POST', signal: controller.signal }).then(result => {
      if (result.url) {
        shareUrl.value = result.url;
        shareImage = result.image;
      }
    }).catch(() => {}).finally(() => {
      clearTimeout(timer);
      preparingShare.value = false;
    });
  }
  deadline.value = event.value.deadline?.slice(0, 16) || '';
}

async function showError(failure) {
  error.value = failure.message;
  if (failure.status === 401) await router.replace({ name: 'login', query: { next: route.path } });
}

async function operate(path, body, describe, refresh = true) {
  if (busy.value) return;
  busy.value = true;
  error.value = '';
  notice.value = '';
  const signature = JSON.stringify([path, body]);
  const key = pendingKeys.get(signature) || requestKey();
  pendingKeys.set(signature, key);
  try {
    const result = await clubApi(endpoint + path, { method: 'POST', body, key });
    pendingKeys.delete(signature);
    notice.value = describe(result);
    if (refresh) await load();
    emit('notifications-changed');
    return true;
  } catch (failure) {
    await showError(failure);
    if (failure.status === 409 && refresh) await load().catch(() => {});
    return false;
  } finally {
    busy.value = false;
  }
}

function join(accept_auto_promotion) {
  return operate('/join', { accept_auto_promotion }, result =>
    result.participation === 'confirmed' ? '报名成功。' : '已加入候补。');
}
async function leave() {
  if (event.value.my_confirmed && event.value.late_leave && !window.confirm('距离开场不足两小时，退出后请联系发起人。确定退出？')) return;
  await operate('/leave', undefined, result => result.late ? '已退出，请联系发起人。' : '已退出。');
}
async function change(operation, extra = {}) {
  if (await operate('/registration', { operation, version: event.value.version, ...extra }, () => '球局状态已更新。')) mode.value = '';
}
async function report() {
  if (await operate('/report', { reason: reportReason.value }, () => '举报已提交。', false)) reportReason.value = '';
}
async function checkin(value) {
  if (await operate('/checkin', { code: value }, () => value ? '已签到。' : '已开启自愿签到。')) code.value = '';
}
function scan(value) {
  scanner.value = false;
  checkin(value);
}
async function copy() {
  try {
    await navigator.clipboard.writeText(shareUrl.value);
    notice.value = '链接已复制，可发给俱乐部会员。';
  } catch {
    manualLink.value = true;
    notice.value = '可长按链接复制。';
  }
}
async function share() {
  if (inWeChat) {
    if (shareUrl.value !== detailUrl) {
      location.assign(shareUrl.value);
      return;
    }
    const current = wechatShare;
    notice.value = '正在准备微信分享…';
    const ready = await current;
    if (current === wechatShare) {
      notice.value = ready ? '请点微信右上角「⋯」，选择发送给朋友或群聊。' :
        '卡片暂不可用，可通过微信右上角转发链接，或点「复制链接」。';
    }
    return;
  }
  if (!navigator.share) {
    await copy();
    return;
  }
  try {
    const { title, desc } = eventShareData(event.value, shareUrl.value, shareImage);
    await navigator.share({ title, text: desc, url: shareUrl.value });
  } catch (failure) {
    if (failure.name !== 'AbortError') await copy();
  }
}
load().catch(showError);
</script>

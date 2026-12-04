<template>
  <section class="club-ops">
    <h1>俱乐部维护</h1>
    <nav class="ops-nav" aria-label="后台维护功能">
      <button v-for="(label, key) in sections" :key="key" :class="{ selected: section === key }"
        :aria-pressed="section === key" :disabled="section === 'invites' && loading && key !== section"
        @click="select(key)">{{ label }}</button>
    </nav>
    <p v-if="error" class="ops-error" role="alert">{{ error }}</p>
    <p v-if="message" role="status">{{ message }}</p>
    <p v-if="loading" role="status">正在加载…</p>
    <div v-if="section === 'overview' && overview" class="ops-grid">
      <div v-for="(label, key) in metrics" :key="key" class="ops-panel">
        <h2>{{ label }}</h2><strong class="ops-metric">{{ overview[key] }}</strong>
      </div>
    </div>

    <template v-if="section === 'members'">
      <form class="ops-row" @submit.prevent="load()">
        <label>搜索会员 <input v-model.trim="query" placeholder="昵称或账号"></label>
        <label>会员状态 <select v-model="membership">
          <option value="">全部状态</option><option v-for="(label, state) in states" :key="state" :value="state">{{ label }}</option>
        </select></label>
        <button :disabled="loading">查询</button>
      </form>
      <p v-if="!items.length && !loading">没有符合条件的会员。</p>
      <article v-for="person in items" :key="person.id" class="ops-panel">
        <h2>{{ person.name }} <small>{{ person.username }}</small></h2>
        <p>{{ states[person.membership] }} · {{ roles[person.role] }}
          <span v-if="person.tennis_level"> · 水平 {{ person.tennis_level.toFixed(1) }}</span>
          <span v-if="person.district"> · {{ person.district }}</span>
        </p>
        <div v-if="canManage(person)" class="ops-row">
          <button v-if="person.membership === 'pending'" :disabled="loading" @click="membershipChange(person, 'approve')">通过申请</button>
          <button v-if="person.membership === 'pending'" :disabled="loading" @click="prepare('拒绝入会', () => membershipChange(person, 'reject', reason))">拒绝入会</button>
          <button v-if="['active', 'restricted'].includes(person.membership)" :disabled="loading" @click="prepare('停用会员', () => membershipChange(person, 'suspend', reason))">停用会员</button>
          <button v-if="['suspended', 'restricted'].includes(person.membership)" :disabled="loading" @click="membershipChange(person, 'restore')">恢复会员</button>
          <button v-if="superadmin && (person.membership === 'active' || person.role === 'admin')" :disabled="loading" @click="changeRole(person)">
            {{ person.role === 'admin' ? '撤销管理员' : '设为管理员' }}
          </button>
          <button v-if="person.role === 'member'" type="button" @click="openPasswordReset(person.id)">重置密码</button>
        </div>
        <form v-if="reset.userId === person.id && canManage(person)" class="ops-form" @submit.prevent="resetPassword">
          <label>新密码<input v-model="reset.password" :type="reset.visible ? 'text' : 'password'" autocomplete="new-password" required></label>
          <p>{{ passwordHint }}</p>
          <p v-if="reset.password && passwordError(reset.password)" class="ops-error">{{ passwordError(reset.password) }}</p>
          <label>确认密码<input v-model="reset.confirmation" :type="reset.visible ? 'text' : 'password'" autocomplete="new-password" required></label>
          <p v-if="reset.confirmation && reset.confirmation !== reset.password" class="ops-error">两次输入的密码不一致</p>
          <p v-if="reset.error" class="ops-error" role="alert">{{ reset.error }}</p>
          <div class="ops-row">
            <button type="button" :aria-pressed="reset.visible" @click="reset.visible = !reset.visible">{{ reset.visible ? '隐藏密码' : '显示密码' }}</button>
            <button type="button" :disabled="reset.busy" @click="openPasswordReset(null)">取消</button>
            <button type="submit" :disabled="reset.busy">{{ reset.busy ? '正在重置…' : '确认重置' }}</button>
          </div>
        </form>
      </article>
    </template>

    <ClubVenueAdmin v-if="section === 'venues'" />

    <template v-if="section === 'events'">
      <form class="ops-row" @submit.prevent="load()">
        <label>搜索球局 <input v-model.trim="query" placeholder="标题或场馆"></label>
        <label>球局状态 <select v-model="eventStatus">
          <option value="">全部状态</option><option v-for="(label, state) in statuses" :key="state" :value="state">{{ label }}</option>
        </select></label>
        <button :disabled="loading">查询</button>
      </form>
      <p v-if="!items.length && !loading">没有符合条件的球局。</p>
      <article v-for="event in items" :key="event.id" class="ops-panel">
        <h2>{{ event.title }} <small>{{ statuses[event.status] }}</small></h2>
        <p>{{ event.venue_name }} · {{ when(event.open_time) }} · {{ event.confirmed }}/{{ event.max_num }} 人</p>
        <p v-if="event.cancel_reason">取消原因：{{ event.cancel_reason }}</p>
        <div class="ops-row">
          <button @click="participants(event)">查看名单</button>
          <button v-if="!['ended', 'canceled'].includes(event.status)" @click="prepare('取消球局', () => cancelEvent(event))">管理员取消</button>
        </div>
        <ul v-if="focusedEvent === event.id" class="ops-list">
          <li v-for="person in roster" :key="person.id">
            {{ person.name }} · {{ person.participation === 'confirmed' ? '已报名' : '候补' }}
            <button v-if="person.can_remove" @click="prepare('移除参与者', () => removePerson(event, person))">移除</button>
            <button v-if="person.can_resign" @click="prepare('补签', () => resign(event, person))">补签</button>
          </li>
          <li v-if="!roster.length">暂无报名和候补。</li>
        </ul>
      </article>
    </template>

    <template v-if="section === 'reports'">
      <label class="ops-row"><input type="checkbox" v-model="resolved" @change="load()"> 查看已处理举报</label>
      <p v-if="!items.length && !loading">暂无举报。</p>
      <article v-for="report in items" :key="report.id" class="ops-panel">
        <h2>{{ report.title }}</h2><p>{{ report.reason }}</p>
        <p v-if="report.resolution">处理结果：{{ report.resolution }}</p>
        <button v-else @click="prepare('处理举报', () => outcome(report))">记录处理结果</button>
      </article>
    </template>

    <template v-if="section === 'rules' && rules">
      <form class="ops-panel ops-form" @submit.prevent="saveRules">
        <h2>报名与核价</h2>
        <label>开场前报名截止（分钟）<input type="number" v-model.number="rules.signup_minutes" min="0" max="1440" required></label>
        <label>价格过期阈值（天）<input type="number" v-model.number="rules.price_stale_days" min="1" max="365" required></label>
        <button :disabled="loading">保存规则</button>
      </form>
    </template>

    <template v-if="section === 'invites'">
      <article class="ops-panel ops-form">
        <h2>当前邀请码</h2>
        <template v-if="currentInvite">
          <p>{{ inviteStates[currentInvite.status] }} · 剩余 {{ currentInvite.remaining }} / {{ currentInvite.max_uses }} 次</p>
          <p>截止 {{ when(currentInvite.expires) }}（北京时间）</p>
          <div v-if="issuedInvite?.id === currentInvite.id" class="ops-form">
            <label>新邀请码<input :value="issuedInvite.code" readonly @focus="$event.target.select()"></label>
            <button type="button" @click="copyInvite">复制邀请码</button>
          </div>
        </template>
        <p v-else-if="!loading && !error">暂无邀请码。</p>
        <div class="ops-row invite-actions">
          <button type="button" :disabled="loading" @click="load()">刷新状态</button>
          <button v-if="currentInvite" type="button" :disabled="loading" @click="revokeInvite">停用邀请码</button>
        </div>
      </article>
      <form class="ops-panel ops-form" @submit.prevent="rotateInvite">
        <h2>签发邀请码</h2>
        <p>同一时间使用一个邀请码。签发新码会使旧码失效，明文仅本次显示。</p>
        <label>有效期（北京时间）<input v-model="invite.expires" type="datetime-local" required></label>
        <label>可用次数<input v-model.number="invite.max_uses" type="number" min="1" max="300" required></label>
        <button class="ops-primary" :disabled="loading">签发邀请码</button>
      </form>
    </template>

    <template v-if="section === 'audit'">
      <button @click="download" :disabled="loading">导出非敏感统计</button>
      <article v-for="record in items" :key="record.id" class="ops-panel">
        <h2>{{ record.kind }} <small>#{{ record.target_id }}</small></h2>
        <p>{{ when(record.created_at.replace(' ', 'T') + 'Z') }} · 操作者 {{ record.actor_id ?? '系统' }}</p>
        <pre>{{ record.detail }}</pre>
      </article>
    </template>

    <button v-if="more && ['members','events','reports','audit'].includes(section)" :disabled="loading" @click="load(true)">加载更多</button>

    <dialog ref="dialog">
      <form class="ops-form" @submit.prevent="confirmAction">
        <h2>{{ actionLabel }}</h2>
        <label>原因或处理说明<textarea v-model.trim="reason" maxlength="200" required /></label>
        <p v-if="error" class="ops-error" role="alert">{{ error }}</p>
        <div class="ops-row"><button type="button" @click="dialog.close()">返回</button><button :disabled="loading">确认</button></div>
      </form>
    </dialog>
  </section>
</template>

<script setup>
import { computed, reactive, ref } from 'vue';
import ClubVenueAdmin from './ClubVenueAdmin.vue';
import { clubApi } from '@/clubApi';
import { passwordError, passwordHint } from '@/password';

const section = ref('overview');
const admin = ref(null);
const reset = reactive({ userId: null, password: '', confirmation: '', visible: false, busy: false, error: '' });
const superadmin = computed(() => admin.value?.platform_role === 'superadmin');
const sections = computed(() => ({
  overview: '总览', members: '会员管理', invites: '邀请码', venues: '场馆管理', events: '球局治理', reports: '举报', rules: '规则设置',
  ...(superadmin.value ? { audit: '审计与导出' } : {}),
}));
const metrics = { pending: '待审核会员', active: '正常会员', upcoming: '未来两周球局', reports: '待处理举报', unverified_venues: '待核实场馆' };
const states = { pending: '待审核', active: '正常', rejected: '未通过', suspended: '已停用', restricted: '受限' };
const roles = { member: '会员', admin: '管理员', superadmin: '超级管理员' };
const statuses = { open: '招募中', closed: '已关闭报名', playing: '进行中', ended: '已结束', canceled: '已取消' };
const overview = ref(null);
const items = ref([]);
const more = ref(false);
const rules = ref(null);
const invite = reactive({ expires: '', max_uses: 20 });
const currentInvite = ref(null);
const inviteStates = { active: '使用中', expired: '已过期', exhausted: '次数已用完' };
const issuedInvite = ref(null);
const error = ref('');
const message = ref('');
const loading = ref(false);
const query = ref('');
const membership = ref('');
const eventStatus = ref('');
const resolved = ref(false);
const dialog = ref(null);
const actionLabel = ref('');
const reason = ref('');
const focusedEvent = ref(null);
const roster = ref([]);
let action;
let generation = 0;
const when = value => value ? new Date(value).toLocaleString('zh-CN', { timeZone: 'Asia/Shanghai' }) : '时间待确认';

function select(key) {
  if (key === section.value) return;
  section.value = key;
  query.value = '';
  issuedInvite.value = null;
  message.value = '';
  focusedEvent.value = null;
  load();
}
async function load(append = false) {
  const requested = section.value;
  const revision = ++generation;
  error.value = '';
  if (!append) {
    items.value = [];
    more.value = false;
  }
  if (requested === 'venues') {
    loading.value = false;
    return;
  }
  loading.value = true;
  try {
    const params = new URLSearchParams({ offset: append ? items.value.length : 0 });
    if (['members', 'events'].includes(requested)) params.set('query', query.value);
    if (requested === 'members' && membership.value) params.set('membership', membership.value);
    if (requested === 'events' && eventStatus.value) params.set('status', eventStatus.value);
    if (requested === 'reports') params.set('resolved', resolved.value);
    const data = await clubApi('/' + requested + '?' + params);
    if (revision !== generation) return;
    if (requested === 'overview') overview.value = data;
    else if (requested === 'rules') rules.value = data;
    else if (requested === 'invites') currentInvite.value = data.invite;
    else {
      items.value = append ? [...items.value, ...data.items] : data.items;
      more.value = data.more ?? data.items.length === 50;
    }
  } catch (failure) {
    if (revision === generation) error.value = failure.message;
  } finally {
    if (revision === generation) loading.value = false;
  }
}
function canManage(person) {
  return person.id !== admin.value?.id && person.role !== 'superadmin' && (person.role === 'member' || superadmin.value);
}

function openPasswordReset(userId) {
  if (!reset.busy) Object.assign(reset, { userId, password: '', confirmation: '', visible: false, error: '' });
}

async function resetPassword() {
  if (reset.busy || passwordError(reset.password) || reset.password !== reset.confirmation) return;
  reset.busy = true;
  reset.error = '';
  message.value = '';
  try {
    const response = await fetch('/admin/api/member/updateUserPassword', {
      method: 'POST',
      headers: { 'X-Club-Request': '1' },
      body: new URLSearchParams({ user_id: reset.userId, password: reset.password }),
    });
    if (!response.ok) throw new Error('暂时无法重置密码，请稍后重试');
    if ((await response.json()).status !== 1) throw new Error('无法重置此账号的密码，请确认权限后重试');
    message.value = '密码已重置，该会员需要重新登录。';
    reset.userId = null;
    reset.password = '';
    reset.confirmation = '';
  } catch (failure) {
    reset.error = failure.message;
  } finally {
    reset.busy = false;
  }
}
function prepare(label, callback) {
  error.value = '';
  actionLabel.value = label;
  reason.value = '';
  action = callback;
  dialog.value.showModal();
}
async function write(path, method, body, success, refresh = true) {
  if (loading.value) return false;
  loading.value = true;
  error.value = '';
  message.value = '';
  try {
    const result = await clubApi(path, { method, body });
    message.value = success;
    if (refresh) await load();
    return result;
  } catch (failure) {
    error.value = failure.message;
    return false;
  } finally {
    loading.value = false;
  }
}
async function confirmAction() {
  if (action && await action()) dialog.value.close();
}
function membershipChange(person, change, note = null) {
  return write('/members/' + person.id + '/membership', 'POST', { action: change, reason: note }, '会员状态已更新。');
}
function changeRole(person) {
  const role = person.role === 'admin' ? 'member' : 'admin';
  if (window.confirm('确认更改此会员的管理权限？')) {
    write('/members/' + person.id + '/role', 'PUT', { role }, '平台角色已更新。');
  }
}
function cancelEvent(event) {
  return write('/events/' + event.id + '/cancel', 'POST', { reason: reason.value }, '球局已取消并通知相关成员。');
}
async function participants(event, reload = false) {
  if (focusedEvent.value === event.id && !reload) {
    focusedEvent.value = null;
    return;
  }
  try {
    roster.value = (await clubApi('/events/' + event.id + '/participants')).items;
    focusedEvent.value = event.id;
  } catch (failure) {
    error.value = failure.message;
  }
}
async function removePerson(event, person) {
  const result = await write('/events/' + event.id + '/participants/' + person.id + '/remove', 'POST', { reason: reason.value }, '名单已更新。');
  if (result) await participants(event, true);
  return result;
}
async function resign(event, person) {
  const result = await write('/events/' + event.id + '/participants/' + person.id + '/checkin', 'POST', { reason: reason.value }, '补签已记录。', false);
  if (result) await participants(event, true);
  return result;
}
function outcome(report) {
  return write('/reports/' + report.id + '/resolve', 'POST', { reason: reason.value }, '举报已处理。');
}
function saveRules() {
  return write('/rules', 'PUT', rules.value, '规则已保存。');
}
async function rotateInvite() {
  if (currentInvite.value?.status === 'active' && !window.confirm('签发后旧邀请码立即失效，确认继续？')) return;
  const result = await write('/invites', 'POST', invite, '已签发，请复制邀请码。', false);
  if (result) {
    issuedInvite.value = result;
    currentInvite.value = { id: result.id, expires: invite.expires + '+08:00', max_uses: invite.max_uses,
      remaining: invite.max_uses, status: 'active' };
    await load();
  }
}
async function revokeInvite() {
  if (!window.confirm('确认停用此邀请码？')) return;
  const result = await write('/invites/' + currentInvite.value.id, 'DELETE', undefined, '邀请码已停用。', false);
  if (result) {
    issuedInvite.value = null;
    currentInvite.value = null;
    await load();
  }
}
async function copyInvite() {
  try {
    await navigator.clipboard.writeText(issuedInvite.value.code);
    message.value = '邀请码已复制。';
  } catch {
    message.value = '请选中新邀请码并手动复制。';
  }
}
async function download() {
  try {
    const result = await clubApi('/export');
    const url = URL.createObjectURL(new Blob([JSON.stringify(result, null, 2)], { type: 'application/json' }));
    const link = document.createElement('a');
    link.href = url;
    link.download = '常网俱乐部业务统计.json';
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  } catch (failure) {
    error.value = failure.message;
  }
}
async function initialize() {
  try {
    const response = await fetch('/admin/api/user/session');
    if (!response.ok) throw new Error('暂时无法加载管理员资料');
    admin.value = await response.json();
  } catch (failure) {
    error.value = failure.message;
  }
  await load();
}
initialize();
</script>

<style src="../club-ops.css"></style>

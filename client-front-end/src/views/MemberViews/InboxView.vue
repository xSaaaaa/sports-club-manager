<template>
  <router-link class="club-back" to="/main/mine">‹ 返回我的</router-link>
  <h1>账号设置</h1>
  <p v-if="error" class="club-error" role="alert">{{ error }}</p>
  <p v-if="notice" role="status">{{ notice }}</p>
  <p v-if="!account && !error" role="status">正在加载账号资料…</p>
  <template v-if="account">
    <section class="club-panel">
      <h2>{{ account.username }}</h2>
      <p v-if="account.student_id" class="club-meta">会员编号 {{ account.student_id }}</p>
    </section>

    <details class="club-panel">
      <summary>修改密码</summary>
      <form class="club-fields" @submit.prevent="changePassword">
        <PasswordField class="club-wide" v-model="password.current" label="当前密码" autocomplete="current-password" required />
        <PasswordField class="club-wide" v-model="password.new" label="新密码" autocomplete="new-password"
          :error-message="password.new || attempted ? passwordError(password.new) : ''" required />
        <p class="club-wide club-meta">{{ passwordHint }}</p>
        <PasswordField class="club-wide" v-model="password.confirm" label="确认新密码" autocomplete="new-password"
          :error-message="password.confirm || attempted ? mismatch : ''" required />
        <button class="club-cta primary club-wide" :disabled="busy">保存密码</button>
      </form>
    </details>

    <details class="club-panel">
      <summary>修改联系方式</summary>
      <form class="club-fields" @submit.prevent="saveContact">
        <label class="club-wide">当前密码<input v-model="contact.origin_pass" type="password" autocomplete="current-password" required maxlength="128"></label>
        <label class="club-wide">手机号<input v-model.trim="contact.phone" type="tel" autocomplete="tel" maxlength="20"></label>
        <label class="club-wide">找回邮箱<input v-model.trim="contact.email" type="email" autocomplete="email" maxlength="100"></label>
        <label class="club-wide">微信号<input v-model.trim="contact.wechat_id" maxlength="50"></label>
        <button class="club-cta primary club-wide" :disabled="busy">保存联系方式</button>
      </form>
    </details>

    <details v-if="wechat.linked_available" class="club-panel">
      <summary>微信登录绑定</summary>
      <div class="club-actions">
        <a v-if="wechat.enabled" class="club-cta" href="/api/wechat/start">授权微信并绑定账号</a>
      </div>
      <form class="club-fields" @submit.prevent="unlinkWechat">
        <label class="club-wide">当前密码<input v-model="wechatPassword" type="password" autocomplete="current-password" required maxlength="128"></label>
        <button class="club-cta danger club-wide" :disabled="busy">解除微信绑定</button>
      </form>
    </details>
  </template>
</template>

<script setup>
import { computed, reactive, ref } from 'vue';
import { useRouter } from 'vue-router';
import axios from 'axios';
import PasswordField from '@/components/PasswordField.vue';
import { passwordError, passwordHint } from '@/password';

const router = useRouter();
const account = ref(null);
const password = reactive({ current: '', new: '', confirm: '' });
const contact = reactive({ origin_pass: '', phone: '', email: '', wechat_id: '' });
const wechat = ref({});
const wechatPassword = ref('');
const error = ref('');
const notice = ref('');
const busy = ref(false);
const attempted = ref(false);
const mismatch = computed(() => password.new === password.confirm ? '' : '两次输入的新密码不一致');

async function initialize() {
  try {
    const { data } = await axios.post('/user/verify');
    if (!data.data) throw new Error('会话已失效，请重新登录。');
    account.value = data.data;
    const { phone, email, wechat_id } = data.data;
    Object.assign(contact, { phone: phone || '', email: email || '', wechat_id: wechat_id || '' });
  } catch (failure) {
    error.value = failure.response ? '暂时无法加载账号资料。' : failure.message;
  }
}

async function run(operation) {
  if (busy.value) return;
  busy.value = true;
  error.value = '';
  notice.value = '';
  try {
    await operation();
  } catch (failure) {
    error.value = failure.response?.data?.detail || failure.message;
  } finally {
    busy.value = false;
  }
}

async function update(path, fields, invalidMessage) {
  const { data } = await axios.post(path, new URLSearchParams(fields));
  if (data.status === 1) throw new Error('当前密码有误。');
  if (data.status !== 3) throw new Error(invalidMessage);
}

function changePassword() {
  attempted.value = true;
  error.value = '';
  if (passwordError(password.new) || mismatch.value) return;
  return run(async () => {
    await update('/user/password', { origin_pass: password.current, new_pass: password.new }, '请检查新密码格式，或重新登录后再试。');
    await router.replace({ name: 'login', query: { passwordChanged: '1' } });
  });
}

function saveContact() {
  return run(async () => {
    await update('/user/contact', contact, '请检查联系方式，或重新登录后再试。');
    contact.origin_pass = '';
    notice.value = '联系方式已保存。';
  });
}

function unlinkWechat() {
  return run(async () => {
    await axios.post('/wechat/unlink', { password: wechatPassword.value });
    wechatPassword.value = '';
    notice.value = '微信绑定已解除。';
  });
}

initialize();
axios.get('/wechat/options').then(({ data }) => { wechat.value = data; }).catch(() => {});
</script>

<style scoped>
summary { padding: 6px 0; font-weight: 650; cursor: pointer; }
details form { margin-top: 12px; }
</style>

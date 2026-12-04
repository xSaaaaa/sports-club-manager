<template>
  <main class="auth-card">
    <template v-if="!result">
      <router-link :to="{ name: 'login', query: { next } }">← 返回登录</router-link>
      <h1>注册会员</h1>
      <p>凭有效邀请码加入常网俱乐部。</p>
      <p v-if="error" ref="alert" class="auth-error" role="alert" tabindex="-1">{{ error }}</p>
      <form ref="formElement" novalidate @submit.prevent="apply">
        <van-field v-model.trim="form.username" name="username" label="账号" autocomplete="username"
          autocapitalize="off" :spellcheck="false" required v-bind="feedback('username')" />
        <van-field v-model.trim="form.name" name="name" label="昵称" autocomplete="nickname"
          required v-bind="feedback('name')" />
        <PasswordField v-model="form.password" name="password" label="密码" autocomplete="new-password"
          required v-bind="feedback('password', livePassword)" aria-describedby="registration-password-hint" />
        <p id="registration-password-hint" class="auth-hint">{{ passwordHint }}</p>
        <PasswordField v-model="confirmation" name="confirmation" label="确认密码" autocomplete="new-password"
          required v-bind="feedback('confirmation', liveConfirmation)" />
        <van-field v-model.trim="form.invite_code" name="invite_code" label="邀请码" maxlength="100"
          autocapitalize="off" :spellcheck="false" required v-bind="feedback('invite_code')" />
        <label class="registration-level">自评水平
          <select v-model="form.tennis_level" name="tennis_level" required
            :aria-invalid="Boolean(errors.tennis_level)" aria-describedby="registration-level-error">
            <option value="" disabled>请选择</option>
            <option v-for="level in levels" :key="level" :value="level">{{ level.toFixed(1) }}</option>
          </select>
        </label>
        <p v-if="errors.tennis_level" id="registration-level-error" class="auth-field-error">{{ errors.tennis_level }}</p>
        <van-field v-model.trim="form.district" name="district" label="常打区域" maxlength="40" placeholder="选填"
          v-bind="feedback('district')" />
        <van-field v-model.trim="form.email" name="email" label="找回邮箱" type="email" autocomplete="email"
          placeholder="选填" v-bind="feedback('email')" />
        <van-button block type="primary" native-type="submit" :loading="busy" :disabled="busy">
          {{ busy ? '正在注册…' : '注册会员' }}
        </van-button>
      </form>
    </template>
    <template v-else>
      <section ref="success" class="auth-result" role="status" tabindex="-1">
        <h1>注册成功</h1>
        <p v-if="result.membership === 'pending'">你的入会申请已提交，正在等待管理员审核。</p>
        <p v-else>欢迎加入常网俱乐部。</p>
        <dl>
          <div><dt>账号</dt><dd>{{ result.username }}</dd></div>
          <div><dt>会员状态</dt><dd>{{ result.membership === 'pending' ? '待审核' : '正常' }}</dd></div>
        </dl>
        <p v-if="result.membership === 'pending'">审核通过后，即可发布球局、报名参加活动及使用俱乐部会员功能。</p>
      </section>
      <nav aria-label="注册后可用操作">
        <router-link v-if="result.membership === 'pending'" class="club-button primary"
          :to="{ path: '/main/mine', query: { next } }">查看审核状态</router-link>
        <router-link v-else class="club-button primary" :to="next || '/main'">{{ next ? '返回原页面' : '进入俱乐部' }}</router-link>
        <router-link :to="result.membership === 'pending' ? '/inbox' : '/main/events'">
          {{ result.membership === 'pending' ? '返回首页' : '查看球局' }}
        </router-link>
      </nav>
    </template>
  </main>
</template>

<script setup>
import { computed, nextTick, reactive, ref, watch } from 'vue';
import { useRoute } from 'vue-router';
import { clubApi, levels, memberReturn } from '@/clubApi';
import PasswordField from '@/components/PasswordField.vue';
import { passwordError, passwordHint } from '@/password';

const route = useRoute();
const next = computed(() => memberReturn(route.query.next) || undefined);
const busy = ref(false);
const result = ref(null);
const error = ref('');
const alert = ref(null);
const success = ref(null);
const formElement = ref(null);
const errors = reactive({});
const form = reactive({ username: '', name: '', password: '', invite_code: '', tennis_level: '', district: '', email: '' });
const confirmation = ref('');
const emailPattern = /^[a-zA-Z0-9_+&*-]+(?:\.[a-zA-Z0-9_+&*-]+)*@(?:[a-zA-Z0-9-]+\.)+[a-zA-Z]{2,7}$/;
const livePassword = computed(() => form.password ? passwordError(form.password) : '');
const liveConfirmation = computed(() => confirmation.value && confirmation.value !== form.password ? '两次输入的密码不一致' : '');

function feedback(field, live = '') {
  const message = errors[field] || live;
  return { error: Boolean(message), errorMessage: message, 'aria-invalid': Boolean(message) };
}

function clearError(field) {
  delete errors[field];
  if (!Object.keys(errors).length) error.value = '';
}

for (const field of Object.keys(form)) watch(() => form[field], () => {
  clearError(field);
  if (field === 'password') clearError('confirmation');
});
watch(confirmation, () => clearError('confirmation'));

const messages = {
  username: '请输入账号，最多 30 个字符',
  name: '请输入姓名或昵称，最多 40 个字符',
  password: '请输入符合要求的密码，最多 128 个字符',
  confirmation: '请再次输入密码',
  invite_code: '请输入有效的邀请码',
  tennis_level: '请选择自评水平',
  district: '常打区域最多 40 个字符',
  email: '邮箱格式不正确或超过 100 个字符',
};

async function focusError() {
  await nextTick();
  const field = [...formElement.value.elements].find(element => errors[element.name]);
  const target = field || alert.value;
  target?.focus({ preventScroll: true });
  // Keep the error text in view as the mobile keyboard opens.
  const container = field?.closest('.van-field, .registration-level') || target;
  requestAnimationFrame(() => container?.scrollIntoView({ block: 'center' }));
}

async function apply() {
  if (busy.value) return;
  Object.keys(errors).forEach(field => delete errors[field]);
  const invalid = {
    username: !form.username || Array.from(form.username).length > 30,
    name: !form.name || Array.from(form.name).length > 40,
    confirmation: !confirmation.value,
    invite_code: !form.invite_code,
    tennis_level: !levels.includes(form.tennis_level),
    email: form.email && (form.email.length > 100 || !emailPattern.test(form.email)),
  };
  for (const [field, invalidValue] of Object.entries(invalid)) if (invalidValue) errors[field] = messages[field];
  if (passwordError(form.password)) errors.password = passwordError(form.password);
  if (liveConfirmation.value) errors.confirmation = liveConfirmation.value;
  if (Object.keys(errors).length) {
    error.value = '请检查下方标出的注册信息。';
    return focusError();
  }
  busy.value = true;
  error.value = '';
  try {
    result.value = await clubApi('/apply', { method: 'POST', body: form });
    await nextTick();
    success.value?.focus();
    success.value?.scrollIntoView({ block: 'start' });
  } catch (failure) {
    error.value = failure.status ? failure.message : '网络连接失败，请检查网络后重试。';
    Object.assign(errors, failure.errors);
    for (const location of failure.fields || []) {
      const field = location[location.length - 1];
      if (Object.hasOwn(messages, field)) errors[field] = messages[field];
    }
    await focusError();
  } finally {
    busy.value = false;
  }
}
</script>

<style scoped>
.registration-level { display: grid; grid-template-columns: 6.2em minmax(0, 1fr); align-items: center; gap: 12px; padding: 8px 16px; color: #33483b; font-size: 14px; }
.registration-level select { width: 100%; min-height: 40px; padding: 0 8px; font-size: 16px; border: 1px solid #afc2b1; border-radius: 6px; background: #fff; }
.registration-level select[aria-invalid="true"] { border-color: #a92820; }
.auth-result { background: #eef5e9; border-radius: 10px; padding: 14px 18px; overflow-wrap: anywhere; }
.auth-result h1 { margin-top: 0; }
.auth-result dl { display: grid; gap: 8px; margin: 16px 0 0; }
.auth-result dl div { display: grid; grid-template-columns: 5em 1fr; gap: 8px; }
.auth-result dd { margin: 0; font-weight: 600; }
.auth-card nav { align-items: center; }
</style>

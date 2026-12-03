<template>
  <main class="auth-card">
    <router-link :to="{ name: 'login', query: { next } }">← 返回登录</router-link>
    <h1>注册会员</h1>
    <p v-if="!submitted">凭有效邀请码注册，成功后即可登录。密码至少 8 位，须包含大小写字母、数字和特殊符号。</p>
    <p v-if="error" class="auth-error" role="alert">{{ error }}</p>
    <van-form v-if="!submitted" @submit="apply">
      <van-field v-model.trim="form.username" name="username" label="账号" autocomplete="username" maxlength="30" required />
      <van-field v-model="form.password" name="password" label="密码" type="password" autocomplete="new-password" maxlength="128" required />
      <van-field v-model.trim="form.invite_code" name="invite_code" label="邀请码" maxlength="100" autocapitalize="off" :spellcheck="false" required />
      <van-field v-model.trim="form.name" name="name" label="昵称" maxlength="40" required />
      <label class="registration-level">自评水平
        <select v-model="form.tennis_level" required>
          <option value="" disabled>请选择</option><option v-for="level in levels" :key="level" :value="level">{{ level.toFixed(1) }}</option>
        </select>
      </label>
      <van-field v-model.trim="form.district" name="district" label="常打区域" maxlength="40" placeholder="选填" />
      <van-field v-model.trim="form.email" name="email" label="找回邮箱" type="email" maxlength="100" placeholder="选填" />
      <van-button block type="primary" native-type="submit" :loading="busy">注册会员</van-button>
    </van-form>
    <template v-else>
      <p role="status">注册成功，你已成为普通会员。</p>
      <router-link class="club-button primary" :to="{ name: 'login', query: { next } }">立即登录</router-link>
    </template>
  </main>
</template>

<script setup>
import { computed, reactive, ref } from 'vue';
import { useRoute } from 'vue-router';
import { clubApi, eventReturn, levels } from '@/clubApi';

const route = useRoute();
const next = computed(() => eventReturn(route.query.next) || undefined);
const busy = ref(false);
const submitted = ref(false);
const error = ref('');
const form = reactive({ username: '', password: '', name: '', invite_code: '', tennis_level: '', district: '', email: '' });

async function apply() {
  if (busy.value) return;
  if (typeof form.tennis_level !== 'number') {
    error.value = '请选择自评水平。';
    return;
  }
  busy.value = true;
  error.value = '';
  try {
    await clubApi('/apply', { method: 'POST', body: form });
    submitted.value = true;
  } catch (failure) {
    error.value = failure.message;
  } finally {
    busy.value = false;
  }
}
</script>

<style scoped>
.registration-level { display: grid; grid-template-columns: 6.2em minmax(0, 1fr); align-items: center; gap: 12px; padding: 8px 16px; color: #33483b; font-size: 14px; }
.registration-level select { width: 100%; min-height: 36px; padding: 0 8px; font-size: 16px; border: 1px solid #afc2b1; border-radius: 6px; background: #fff; }
</style>

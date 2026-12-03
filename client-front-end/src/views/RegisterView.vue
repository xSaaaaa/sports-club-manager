<template>
  <main class="auth-card">
    <router-link :to="{ name: 'login', query: { next } }">← 返回登录</router-link>
    <h1>申请加入俱乐部</h1>
    <p>提交后由俱乐部审核。密码至少 8 位，须包含大小写字母、数字和特殊符号。</p>
    <p v-if="message" role="status">{{ message }}</p>
    <van-form v-if="!submitted" @submit="apply">
      <van-field v-model.trim="form.username" name="username" label="账号" autocomplete="username" maxlength="30" required />
      <van-field v-model="form.password" name="password" label="密码" type="password" autocomplete="new-password" maxlength="128" required />
      <van-field v-model.trim="form.invite_code" name="invite_code" label="邀请码" maxlength="100" required />
      <van-field v-model.trim="form.name" name="name" label="昵称" maxlength="40" required />
      <label class="registration-level">自评水平
        <select v-model="form.tennis_level" required>
          <option value="" disabled>请选择</option><option v-for="level in levels" :key="level" :value="level">{{ level.toFixed(1) }}</option>
        </select>
      </label>
      <van-field v-model.trim="form.district" name="district" label="常打区域" maxlength="40" placeholder="选填" />
      <van-field v-model.trim="form.email" name="email" label="找回邮箱" type="email" maxlength="100" placeholder="选填" />
      <van-button block type="primary" native-type="submit" :loading="busy">提交申请</van-button>
    </van-form>
    <router-link v-if="submitted" :to="{ name: 'login', query: { next } }">登录查看审核结果</router-link>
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
const message = ref('');
const form = reactive({ username: '', password: '', name: '', invite_code: '', tennis_level: '', district: '', email: '' });

async function apply() {
  if (busy.value) return;
  if (typeof form.tennis_level !== 'number') {
    message.value = '请选择自评水平。';
    return;
  }
  busy.value = true;
  message.value = '';
  try {
    await clubApi('/apply', { method: 'POST', body: form });
    submitted.value = true;
    message.value = '入会申请已提交，请等待俱乐部审核。';
  } catch (failure) {
    message.value = failure.message;
  } finally {
    busy.value = false;
  }
}
</script>

<style scoped>
.registration-level { display: flex; align-items: center; gap: 25px; padding: 10px 16px; color: #33483b; font-size: 14px; }
.registration-level select { min-height: 36px; border: 1px solid #afc2b1; border-radius: 6px; background: #fff; }
</style>

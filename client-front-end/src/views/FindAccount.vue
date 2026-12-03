<template>
  <main class="auth-card">
    <router-link to="/login">← 返回登录</router-link>
    <h1>找回账号</h1>
    <form v-if="!account" @submit.prevent="find">
      <van-cell-group>
        <van-field v-model.trim="name" label="登记姓名" maxlength="40" required />
        <van-field v-model.trim="memberId" label="会员编号" maxlength="32" required />
      </van-cell-group>
      <van-button block type="primary" native-type="submit" :loading="busy">找回账号</van-button>
    </form>
    <p v-if="error" class="auth-error" role="alert">{{ error }}</p>
    <template v-if="account">
      <p role="status">你的账号是 <strong>{{ account }}</strong></p>
      <router-link class="club-button primary" to="/login">前往登录</router-link>
    </template>
  </main>
</template>

<script setup>
import { ref } from 'vue';
import axios from 'axios';

const name = ref('');
const memberId = ref('');
const account = ref('');
const error = ref('');
const busy = ref(false);

async function find() {
  if (busy.value) return;
  busy.value = true;
  error.value = '';
  try {
    const body = new URLSearchParams({ name: name.value, student_id: memberId.value });
    const { data } = await axios.post('/find/queryUserName', body);
    if (data.status === 0) account.value = data.data;
    else error.value = '未找到匹配的账号，请核对登记姓名和会员编号。';
  } catch {
    error.value = '暂时无法查询，请稍后重试。';
  } finally {
    busy.value = false;
  }
}
</script>

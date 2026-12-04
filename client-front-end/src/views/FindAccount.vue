<template>
  <main class="auth-card">
    <router-link :to="{ name: 'login', query: { next } }">← 返回登录</router-link>
    <h1>找回账号</h1>
    <p>请使用登记姓名和会员编号查询账号。缺少会员编号时，请联系俱乐部。</p>
    <van-form v-if="!account" @submit="find">
      <van-cell-group>
        <van-field v-model.trim="name" label="登记姓名" maxlength="40" autocomplete="name"
          :rules="[{ required: true, message: '请输入登记姓名' }]" />
        <van-field v-model.trim="memberId" label="会员编号" maxlength="32"
          :rules="[{ required: true, message: '请输入会员编号' }]" />
      </van-cell-group>
      <van-button block type="primary" native-type="submit" :loading="busy">找回账号</van-button>
    </van-form>
    <p v-if="error" class="auth-error" role="alert">{{ error }}</p>
    <template v-if="account">
      <p role="status">你的账号是 <strong>{{ account }}</strong></p>
      <router-link class="club-button primary" :to="{ name: 'login', query: { next } }">前往登录</router-link>
    </template>
  </main>
</template>

<script setup>
import { computed, ref } from 'vue';
import { useRoute } from 'vue-router';
import axios from 'axios';
import { memberReturn } from '@/clubApi';

const route = useRoute();
const next = computed(() => memberReturn(route.query.next) || undefined);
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
  } catch (failure) {
    error.value = failure.response?.status === 429 ? '查询次数过多，请稍后重试。'
      : failure.response ? '暂时无法查询，请稍后重试。' : '网络连接失败，请检查网络后重试。';
  } finally {
    busy.value = false;
  }
}
</script>

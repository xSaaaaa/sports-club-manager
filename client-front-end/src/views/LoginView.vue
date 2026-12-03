<template>
  <main class="auth-card">
    <router-link to="/inbox">← 返回</router-link>
    <img :src="logo" width="56" height="56" alt="">
    <h1>登录常网俱乐部</h1>
    <van-form @submit="submit">
      <van-field v-model.trim="username" name="username" label="账号" autocomplete="username"
        :rules="[{ required: true, message: '请输入账号' }]" />
      <van-field v-model="password" name="password" type="password" label="密码" autocomplete="current-password"
        :rules="[{ required: true, message: '请输入密码' }]" />
      <van-button block type="primary" native-type="submit" :loading="busy">登录</van-button>
    </van-form>
    <nav>
      <router-link :to="{ name: 'register', query: { next: returnPath || undefined } }">申请入会</router-link>
      <router-link to="/findAccount">找回账号</router-link><router-link to="/resetPassword">重置密码</router-link>
    </nav>
  </main>
</template>

<script>
import { showFailToast } from 'vant';
import { clubApi, eventReturn, sessionCookie } from '@/clubApi';
import logo from '../../public/club.svg';

export default {
  data: () => ({ logo, username: '', password: '', busy: false }),
  computed: {
    returnPath() { return eventReturn(this.$route.query.next); }
  },
  methods: {
    async submit() {
      if (this.busy) return;
      this.busy = true;
      try {
        const result = await clubApi('/login', { method: 'POST', body: { username: this.username, password: this.password } });
        sessionCookie(result.token);
        if (result.membership === 'active') await this.$router.replace(this.returnPath || '/main');
        else await this.$router.replace({ path: '/main/mine', query: { next: this.returnPath || undefined } });
      } catch (failure) {
        showFailToast(failure.message);
      } finally {
        this.busy = false;
      }
    }
  }
};
</script>

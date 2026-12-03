<template>
  <main class="auth-card">
    <router-link to="/inbox">← 返回</router-link>
    <img :src="logo" width="56" height="56" alt="">
    <h1>登录常网俱乐部</h1>
    <van-form @submit="submit">
      <van-field v-model.trim="username" label="账号" autocomplete="username"
        :rules="[{ required: true, message: '请输入账号' }]" />
      <van-field v-model="password" type="password" label="密码" autocomplete="current-password"
        :rules="[{ required: true, message: '请输入密码' }]" />
      <van-button block type="primary" native-type="submit" :loading="busy">登录</van-button>
    </van-form>
    <nav><router-link to="/findAccount">找回账号</router-link><router-link to="/resetPassword">重置密码</router-link></nav>
  </main>
</template>

<script>
import Cookies from 'js-cookie';
import { showFailToast } from 'vant';
import logo from '../../public/club.svg';

export default {
  data: () => ({ logo, username: '', password: '', busy: false }),
  methods: {
    async submit() {
      if (this.busy) return;
      this.busy = true;
      try {
        const data = new URLSearchParams({ username: this.username, password: this.password });
        const { data: result } = await this.$http.post('/user/login', data);
        if (result.data && result.status >= 1 && result.status <= 3) {
          Cookies.set('token', result.data, { sameSite: 'strict', secure: location.protocol === 'https:' });
          await this.$router.replace(result.status === 3 ? '/staff' : '/main');
        } else {
          showFailToast({ '-1': '会员资料待审核', '0': '账号已停用，请联系俱乐部' }[result.status] || '账号或密码有误');
        }
      } catch {
        showFailToast('暂时无法登录，请稍后重试');
      } finally {
        this.busy = false;
      }
    }
  }
};
</script>

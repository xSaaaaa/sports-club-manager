<template>
  <main class="welcome">
    <div class="welcome-photo" aria-hidden="true"></div>
    <section class="welcome-content">
      <div class="wordmark">
        <img :src="logo" width="48" height="48" alt="">
        <span>CZ Tennis Club</span>
      </div>
      <h1>常网俱乐部</h1>
      <p>查看常州网球球局、报名候补和管理出场记录。</p>
      <div class="welcome-actions">
        <router-link class="club-button primary" to="/login">账号密码登录</router-link>
        <a v-if="wechatEnabled" class="club-button" href="/api/wechat/start">微信登录</a>
        <router-link class="club-button" to="/register">注册会员</router-link>
      </div>
    </section>
  </main>
</template>

<script>
import Cookies from 'js-cookie';
import logo from '../../public/club.svg';

export default {
  data: () => ({ logo, wechatEnabled: false }),
  async created() {
    if (Cookies.get('token')) {
      try {
        const { data } = await this.$http.post('/user/verify?token=' + Cookies.get('token'));
        if (data.status > 0) return this.$router.replace(data.data.state === 3 ? '/staff' : '/main');
        Cookies.remove('token');
      } catch {
        // Keep sign-in and registration available during a failed verification.
      }
    }
    try {
      const { data } = await this.$http.get('/wechat/options');
      this.wechatEnabled = data.enabled;
    } catch {
      this.wechatEnabled = false;
    }
  }
};
</script>

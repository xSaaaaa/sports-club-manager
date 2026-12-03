<template>
  <main class="auth-card">
    <router-link to="/inbox">← 返回登录</router-link>
    <h1>微信登录</h1>
    <p v-if="message" role="status">{{ message }}</p>
    <template v-if="mode">
      <van-tabs v-model:active="mode">
        <van-tab title="绑定会员账号" name="bind" />
        <van-tab title="注册新会员" name="register" />
      </van-tabs>
      <van-form @submit="submit">
        <van-field v-model.trim="username" label="账号" autocomplete="username" required />
        <van-field v-model="password" label="密码" type="password" :autocomplete="mode === 'register' ? 'new-password' : 'current-password'" required />
        <template v-if="mode === 'register'">
          <van-field v-model.trim="name" label="昵称" required />
          <van-field v-model.trim="inviteCode" label="邀请码" required />
          <van-field v-model.number="tennisLevel" label="自评水平" type="number" placeholder="1.0–7.0，步进 0.5" required />
          <van-field v-model.trim="district" label="常打区域" placeholder="选填" />
          <van-field v-model.trim="email" label="邮箱" type="email" placeholder="选填" />
          <p>凭有效邀请码注册并登录。密码至少 8 位，包含大小写字母、数字和特殊符号。</p>
        </template>
        <van-button block type="primary" native-type="submit" :loading="busy">{{ mode === 'bind' ? '绑定并登录' : '提交注册' }}</van-button>
      </van-form>
    </template>
  </main>
</template>

<script>
import { sessionCookie } from '@/clubApi';

export default {
  data: () => ({
    mode: '', username: '', password: '', name: '', email: '', inviteCode: '', tennisLevel: '', district: '',
    message: '正在确认授权…', busy: false
  }),
  async mounted() {
    if (this.$route.query.error) {
      this.message = '微信授权取消或失效，请返回后重试。';
      return;
    }
    await this.complete('/wechat/complete');
  },
  methods: {
    submit() {
      return this.complete('/wechat/' + this.mode, {
        username: this.username, password: this.password, name: this.name, email: this.email,
        invite_code: this.inviteCode, tennis_level: this.tennisLevel === '' ? null : this.tennisLevel, district: this.district
      });
    },
    async complete(url, fields) {
      this.busy = true;
      this.message = '';
      try {
        const { data } = await this.$http.post(url, fields);
        if (data.status === -3) this.mode = 'bind';
        else if (data.data) {
          sessionCookie(data.data);
          await this.$router.replace([2, 3].includes(data.status) ? '/main' : '/main/mine');
        } else this.message = '账号暂不可用，请联系俱乐部。';
      } catch (error) {
        this.message = error.response?.data?.detail || '无法完成微信登录，请重试。';
      } finally {
        this.busy = false;
      }
    }
  }
};
</script>

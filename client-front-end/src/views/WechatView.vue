<template>
  <main class="auth-card">
    <router-link to="/inbox">← 返回登录</router-link>
    <h1>微信登录</h1>
    <p v-if="message" :class="{ 'auth-error': Boolean(mode) }" role="status">{{ message }}</p>
    <section v-if="registered">
      <h2>注册成功</h2>
      <p>欢迎加入常网俱乐部。账号：{{ username }}</p>
      <nav aria-label="注册后可用操作">
        <router-link class="club-button primary" to="/main">进入俱乐部</router-link>
        <router-link to="/main/events">查看球局</router-link>
      </nav>
    </section>
    <template v-else-if="mode">
      <van-tabs v-model:active="mode">
        <van-tab title="绑定会员账号" name="bind" />
        <van-tab title="注册新会员" name="register" />
      </van-tabs>
      <van-form @submit="submit">
        <van-field v-model.trim="username" label="账号" autocomplete="username" required />
        <PasswordField v-model="password" label="密码" :autocomplete="mode === 'register' ? 'new-password' : 'current-password'"
          :error-message="mode === 'register' && password ? passwordError(password) : ''" required />
        <template v-if="mode === 'register'">
          <van-field v-model.trim="name" label="昵称" required />
          <van-field v-model.trim="inviteCode" label="邀请码" required />
          <van-field v-model.number="tennisLevel" label="自评水平" type="number" placeholder="1.0–7.0，步进 0.5" required />
          <van-field v-model.trim="district" label="常打区域" placeholder="选填" />
          <van-field v-model.trim="email" label="邮箱" type="email" placeholder="选填" />
          <p class="auth-hint">{{ passwordHint }}</p>
          <PasswordField v-model="confirmation" label="确认密码" autocomplete="new-password" :error-message="mismatch" />
        </template>
        <van-button block type="primary" native-type="submit" :loading="busy">{{ mode === 'bind' ? '绑定并登录' : '提交注册' }}</van-button>
      </van-form>
    </template>
  </main>
</template>

<script>
import PasswordField from '@/components/PasswordField.vue';
import { passwordError, passwordHint } from '@/password';

export default {
  components: { PasswordField },
  data: () => ({
    mode: '', username: '', password: '', name: '', email: '', inviteCode: '', tennisLevel: '', district: '',
    message: '正在确认授权…', busy: false, confirmation: '', passwordHint, registered: false,
  }),
  computed: {
    mismatch() { return this.confirmation && this.confirmation !== this.password ? '两次输入的密码不一致' : ''; },
  },
  async mounted() {
    if (this.$route.query.error) {
      this.message = '微信授权取消或失效，请返回后重试。';
      return;
    }
    await this.complete('/wechat/complete');
  },
  methods: {
    passwordError,
    submit() {
      if (this.busy) return;
      if (this.mode === 'register' && (passwordError(this.password) || this.mismatch || !this.confirmation)) {
        this.message = passwordError(this.password) || '请确认两次输入的密码一致。';
        return;
      }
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
        else if ([1, 2, 3, -1, -4].includes(data.status)) {
          if (this.mode === 'register' && data.status === 2) {
            this.registered = true;
            return;
          }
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

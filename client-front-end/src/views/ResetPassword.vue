<template>
  <main class="auth-card">
    <router-link :to="{ name: 'login', query: { next } }">← 返回登录</router-link>
    <h1>重置密码</h1>
    <van-form @submit="send">
      <van-field v-model.trim="username" label="账号" autocomplete="username" :rules="[{ required: true, message: '请输入账号' }]" />
      <van-field v-model.trim="email" label="登记邮箱" type="email" autocomplete="email" :rules="[{ required: true, message: '请输入登记邮箱' }]" />
      <van-button block type="default" native-type="submit" :loading="sending" :disabled="sending">发送验证码</van-button>
    </van-form>
    <p v-if="mailNotice" role="status">{{ mailNotice }}</p>
    <van-form v-if="!done" @submit="reset">
      <van-field v-model.trim="code" label="验证码" autocomplete="one-time-code"
        :rules="[{ required: true, message: '请输入邮箱收到的验证码' }]" />
      <PasswordField v-model="password" label="新密码" autocomplete="new-password"
        :error-message="password || attempted ? passwordError(password) : ''" />
      <p class="auth-hint">{{ passwordHint }}</p>
      <PasswordField v-model="confirmation" label="确认密码" autocomplete="new-password"
        :error-message="confirmation || attempted ? mismatch : ''" />
      <van-button block type="primary" native-type="submit" :loading="resetting" :disabled="resetting">重置密码</van-button>
    </van-form>
    <p v-if="error" class="auth-error" role="alert">{{ error }}</p>
    <div v-if="done" role="status">
      <p>密码已重置，请使用新密码登录。</p>
      <router-link class="club-button primary" :to="{ name: 'login', query: { next } }">前往登录</router-link>
    </div>
  </main>
</template>

<script>
import { memberReturn } from '@/clubApi';
import PasswordField from '@/components/PasswordField.vue';
import { passwordError, passwordHint } from '@/password';

export default {
  components: { PasswordField },
  data: () => ({ username: '', email: '', code: '', password: '', confirmation: '', sending: false,
    resetting: false, attempted: false, mailNotice: '', error: '', done: false, passwordHint }),
  computed: {
    next() { return memberReturn(this.$route.query.next) || undefined; },
    mismatch() { return this.confirmation === this.password && this.confirmation ? '' : '两次输入的密码不一致'; },
  },
  methods: {
    passwordError,
    async send() {
      if (this.sending) return;
      this.sending = true;
      this.error = '';
      try {
        const body = new URLSearchParams({ username: this.username, email: this.email });
        const { data } = await this.$http.post('/find/sendResetEmail', body, { timeout: 15000 });
        this.mailNotice = data.status === 1 ? '如果账号与登记邮箱匹配，请查收验证码。验证码 30 分钟内有效。' : '';
        if (!this.mailNotice) this.error = '邮件发送暂不可用，请联系俱乐部。';
      } catch (failure) {
        this.error = failure.response?.status === 429 ? '发送尝试过多，请稍后重试。'
          : failure.response ? '暂时无法发送，请稍后重试。' : '网络连接失败，请检查网络后重试。';
      }
      finally { this.sending = false; }
    },
    async reset() {
      if (this.resetting) return;
      this.attempted = true;
      this.error = '';
      if (passwordError(this.password) || this.mismatch) return;
      this.resetting = true;
      try {
        const body = new URLSearchParams({ code: this.code, password: this.password });
        const { data } = await this.$http.post('/find/resetPassword', body);
        this.done = data.status === 0;
        if (!this.done) this.error = '验证码无效或已过期，请检查邮件或重新获取。';
      } catch (failure) {
        this.error = failure.response?.status === 429 ? '重置尝试过多，请稍后重试。'
          : failure.response ? '暂时无法重置，请稍后重试。' : '网络连接失败，请检查网络后重试。';
      }
      finally { this.resetting = false; }
    }
  }
};
</script>

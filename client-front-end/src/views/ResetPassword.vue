<template>
  <main class="auth-card">
    <router-link to="/login">← 返回登录</router-link>
    <h1>重置密码</h1>
    <van-form @submit="send">
      <van-field v-model.trim="username" label="账号" autocomplete="username" required />
      <van-field v-model.trim="email" label="登记邮箱" type="email" required />
      <van-button block type="default" native-type="submit" :loading="sending">发送邮件</van-button>
    </van-form>
    <van-form @submit="reset">
      <van-field v-model.trim="code" label="验证码" autocomplete="one-time-code" required />
      <van-field v-model="password" label="新密码" type="password" autocomplete="new-password" maxlength="128" required />
      <p>密码至少 8 位，包含大小写字母、数字和特殊符号。</p>
      <van-button block type="primary" native-type="submit" :loading="resetting">重置密码</van-button>
    </van-form>
    <p v-if="message" role="status">{{ message }}</p>
  </main>
</template>

<script>
export default {
  data: () => ({ username: '', email: '', code: '', password: '', sending: false, resetting: false, message: '' }),
  methods: {
    async send() {
      this.sending = true;
      try {
        const body = new URLSearchParams({ username: this.username, email: this.email });
        const { data } = await this.$http.post('/find/sendResetEmail', body, { timeout: 15000 });
        this.message = data.status === 1 ? '如账号和邮箱匹配且邮件服务可用，请查收验证码。' : '邮件发送暂不可用，请联系俱乐部。';
      } catch { this.message = '暂时无法发送，请稍后重试。'; }
      finally { this.sending = false; }
    },
    async reset() {
      this.resetting = true;
      try {
        const body = new URLSearchParams({ code: this.code, password: this.password });
        const { data } = await this.$http.post('/find/resetPassword', body);
        this.message = data.status === 0 ? '密码已重置，请重新登录。' : '请检查验证码及密码格式。';
      } catch { this.message = '暂时无法重置，请稍后重试。'; }
      finally { this.resetting = false; }
    }
  }
};
</script>

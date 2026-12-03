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
          <van-field v-model.trim="name" label="姓名" required />
          <van-field v-model.trim="email" label="邮箱" type="email" required />
          <p>密码至少 8 位，包含大小写字母、数字和特殊符号。提交后由俱乐部审核。</p>
        </template>
        <van-button block type="primary" native-type="submit" :loading="busy">{{ mode === 'bind' ? '绑定并登录' : '提交注册' }}</van-button>
      </van-form>
    </template>
  </main>
</template>

<script>
import Cookies from 'js-cookie';

export default {
  data: () => ({ mode: '', username: '', password: '', name: '', email: '', message: '正在确认授权…', busy: false }),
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
        username: this.username, password: this.password, name: this.name, email: this.email
      });
    },
    async complete(url, fields) {
      this.busy = true;
      this.message = '';
      try {
        const { data } = await this.$http.post(url, fields);
        if (data.status === -3) this.mode = 'bind';
        else if (data.status === -1) {
          this.mode = '';
          this.message = '已提交会员资料，请等待审核。';
        } else if (data.status > 0 && data.data) {
          Cookies.set('token', data.data, { sameSite: 'strict', secure: location.protocol === 'https:' });
          await this.$router.replace(data.status === 3 ? '/staff' : '/main');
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

<template>
  <main class="auth-card">
    <router-link to="/inbox">← 返回</router-link>
    <img :src="logo" width="56" height="56" alt="">
    <h1>登录常网俱乐部</h1>
    <p v-if="$route.query.passwordChanged === '1'" role="status">密码已修改，请使用新密码登录。</p>
    <p v-if="error" class="auth-error" role="alert">{{ error }}</p>
    <van-form @submit="submit">
      <van-field v-model.trim="username" name="username" label="账号" autocomplete="username"
        autocapitalize="off" :spellcheck="false" @update:model-value="error = ''"
        :rules="[{ required: true, message: '请输入账号' }]" />
      <PasswordField v-model="password" name="password" label="密码" autocomplete="current-password"
        @update:model-value="error = ''"
        :rules="[{ required: true, message: '请输入密码' }]" />
      <van-button block type="primary" native-type="submit" :loading="busy" :disabled="busy">登录</van-button>
    </van-form>
    <nav>
      <router-link :to="{ name: 'register', query: { next: returnPath || undefined } }">注册会员</router-link>
      <router-link :to="{ name: 'findAccount', query: { next: returnPath || undefined } }">找回账号</router-link>
      <router-link :to="{ name: 'resetPassword', query: { next: returnPath || undefined } }">忘记密码</router-link>
    </nav>
  </main>
</template>

<script>
import { clubApi, memberReturn } from '@/clubApi';
import PasswordField from '@/components/PasswordField.vue';
import logo from '../../public/club.svg';

export default {
  components: { PasswordField },
  data: () => ({ logo, username: '', password: '', busy: false, error: '' }),
  computed: {
    returnPath() { return memberReturn(this.$route.query.next); }
  },
  methods: {
    async submit() {
      if (this.busy) return;
      this.busy = true;
      this.error = '';
      try {
        const result = await clubApi('/login', { method: 'POST', body: { username: this.username, password: this.password } });
        if (result.membership === 'active') await this.$router.replace(this.returnPath || '/main');
        else await this.$router.replace({ path: '/main/mine', query: { next: this.returnPath || undefined } });
      } catch (failure) {
        this.error = failure.status === 422 ? '请检查账号和密码的长度。'
          : failure.status ? failure.message : '网络连接失败，请检查网络后重试。';
      } finally {
        this.busy = false;
      }
    }
  }
};
</script>

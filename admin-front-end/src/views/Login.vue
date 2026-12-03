<template>
  <main class="admin-login">
    <form @submit.prevent="submit">
      <img :src="logo" width="52" height="52" alt="">
      <h1>常网俱乐部</h1>
      <p>管理后台</p>
      <label for="admin-user">管理员账号</label>
      <input id="admin-user" v-model.trim="username" autocomplete="username" required />
      <label for="admin-password">密码</label>
      <input id="admin-password" v-model="password" type="password" autocomplete="current-password" required />
      <button type="submit" :disabled="busy">{{ busy ? '正在登录…' : '登录' }}</button>
      <p v-if="message" role="alert">{{ message }}</p>
      <a :href="$findUrl">会员入口</a>
    </form>
  </main>
</template>

<script>
import Cookies from 'js-cookie';
import logo from '../../public/club.svg';

export default {
  data: () => ({ logo, username: '', password: '', busy: false, message: '' }),
  methods: {
    async submit() {
      this.busy = true;
      this.message = '';
      try {
        const body = new URLSearchParams({ username: this.username, password: this.password });
        const { data } = await this.$http.post('/user/login', body);
        if (data.status !== 0) {
          this.message = '管理员账号或密码有误';
          return;
        }
        Cookies.set('admin_token', data.data, { sameSite: 'strict', secure: location.protocol === 'https:' });
        await this.$router.replace('/main');
      } catch { this.message = '暂时无法登录，请稍后重试'; }
      finally { this.busy = false; }
    }
  }
};
</script>

<style scoped>
.admin-login { min-height: 100vh; display: grid; place-items: center; padding: 18px; box-sizing: border-box; background: #163d2c; }
form { width: min(100%, 420px); box-sizing: border-box; padding: clamp(22px, 6vw, 42px); background: #f7faee; border-radius: 16px; }
h1 { margin: 16px 0 6px; font-size: 30px; }
p { margin: 0 0 20px; color: #4c6355; }
label, input, button { display: block; width: 100%; box-sizing: border-box; }
label { margin: 15px 0 6px; }
input { min-height: 44px; border-radius: 6px; border: 1px solid #b5c7b4; background: white; padding: 8px 12px; }
button { margin: 22px 0 14px; min-height: 44px; border: 0; border-radius: 7px; background: #24553c; color: white; cursor: pointer; }
</style>

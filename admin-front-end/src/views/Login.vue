<template>
  <main class="admin-login">
    <form @submit.prevent="submit">
      <img :src="logo" width="52" height="52" alt="">
      <h1>常网俱乐部</h1>
      <p>管理后台</p>
      <p v-if="$route.query.passwordChanged === '1'" role="status">密码已修改，请使用新密码登录。</p>
      <label for="admin-user">管理员账号</label>
      <input id="admin-user" v-model.trim="username" autocomplete="username" required />
      <label for="admin-password">密码</label>
      <input id="admin-password" v-model="password" :type="visible ? 'text' : 'password'" autocomplete="current-password" required />
      <button type="button" class="password-toggle" :aria-pressed="visible" @click="visible = !visible">{{ visible ? '隐藏密码' : '显示密码' }}</button>
      <button type="submit" :disabled="busy">{{ busy ? '正在登录…' : '登录' }}</button>
      <p v-if="message" role="alert">{{ message }}</p>
      <a :href="$findUrl">会员入口</a>
    </form>
  </main>
</template>

<script>
import logo from '../../public/club.svg';

export default {
  data: () => ({ logo, username: '', password: '', visible: false, busy: false, message: '' }),
  methods: {
    async submit() {
      if (this.busy) return;
      this.busy = true;
      this.message = '';
      try {
        const body = new URLSearchParams({ username: this.username, password: this.password });
        const { data } = await this.$http.post('/user/login', body);
        if (data.status !== 0) {
          this.message = '管理员账号或密码有误';
          return;
        }
        await this.$router.replace('/main');
      } catch (failure) {
        this.message = failure.response?.status === 429 ? '尝试次数过多，请稍后重试'
          : failure.response ? '登录服务暂时不可用，请稍后重试' : '网络连接失败，请检查网络后重试';
      }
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
.password-toggle { width: auto; margin: 4px 0 0; padding: 0 8px; background: transparent; color: #24553c; }
p[role="alert"] { padding: 10px; border-radius: 6px; color: #7a241b; background: #fff0eb; }
</style>

<template>
  <main class="auth-card">
    <router-link to="/inbox">← 返回</router-link>
    <h1>注册会员</h1>
    <p>审核通过后即可报名俱乐部球局。</p>
    <van-form @submit="submit">
      <van-field v-model.trim="fields.username" label="账号" autocomplete="username" maxlength="30" required />
      <van-field v-model.trim="fields.name" label="姓名" autocomplete="name" maxlength="40" required />
      <van-field v-model.trim="fields.email" type="email" label="邮箱" autocomplete="email" maxlength="100" required />
      <van-field v-model.trim="fields.phone" type="tel" label="手机号" autocomplete="tel" maxlength="20" />
      <van-field v-model="fields.password" type="password" label="密码" autocomplete="new-password" maxlength="128" required />
      <p>密码至少 8 位，包含大小写字母、数字和特殊符号。</p>
      <p v-if="message" role="status">{{ message }}</p>
      <van-button block type="primary" native-type="submit" :loading="busy">提交注册</van-button>
    </van-form>
  </main>
</template>

<script>
export default {
  data: () => ({ fields: { username: '', name: '', email: '', phone: '', password: '' }, message: '', busy: false }),
  methods: {
    async submit() {
      if (Object.entries(this.fields).some(([field, value]) => field !== 'phone' && !value)) {
        this.message = '请填写账号、姓名、邮箱和密码。';
        return;
      }
      this.busy = true;
      try {
        const { data } = await this.$http.post('/user/register', new URLSearchParams(this.fields));
        if (data.status === 0) {
          this.message = '注册成功，请等待俱乐部审核。';
          this.fields.password = '';
        } else this.message = '请检查表单，确认账号可用且密码符合要求。';
      } catch { this.message = '注册暂未完成，请检查填写内容后重试。'; }
      finally { this.busy = false; }
    }
  }
};
</script>

<template>
  <lay-layer v-model="changePasswordShow" title="修改密码" :area="['min(500px, 94vw)', 'auto']" z-index="1000">
    <form class="admin-password-form" @submit.prevent="savePassword">
      <label>当前密码<input v-model="changeInf.ori_pass" :type="passwordVisible ? 'text' : 'password'" autocomplete="current-password" required></label>
      <label>新密码<input v-model="changeInf.new_pass" :type="passwordVisible ? 'text' : 'password'" autocomplete="new-password" required></label>
      <p class="admin-password-hint">{{ passwordHint }}</p>
      <p v-if="changeInf.new_pass && newPasswordError" class="admin-password-error">{{ newPasswordError }}</p>
      <label>确认密码<input v-model="changeInf.cfm_pass" :type="passwordVisible ? 'text' : 'password'" autocomplete="new-password" required></label>
      <p v-if="passwordMismatch" class="admin-password-error">两次输入的密码不一致</p>
      <p v-if="passwordFailure" class="admin-password-error" role="alert">{{ passwordFailure }}</p>
      <button type="button" :aria-pressed="passwordVisible" @click="passwordVisible = !passwordVisible">
        {{ passwordVisible ? '隐藏密码' : '显示密码' }}
      </button>
      <button type="submit" :disabled="changingPassword">{{ changingPassword ? '正在修改…' : '保存密码' }}</button>
    </form>
  </lay-layer>

  <lay-layer v-model="updateContactShow" title="修改联系方式" :area="['500px', '375px']" z-index="1000">
    <div style="padding: 20px;">
      <lay-form :model="changeInf">
        <lay-form-item label="密码" prop="password" required>
          <lay-input v-model="changeInf.ori_pass" type="password">></lay-input>
        </lay-form-item>
        <lay-form-item label="手机号" prop="text" required>
          <lay-input v-model="changeInf.phone" type="test">></lay-input>
        </lay-form-item>
        <lay-form-item label="微信号" prop="text" required>
          <lay-input v-model="changeInf.wechat_id" type="text">></lay-input>
        </lay-form-item>
        <lay-form-item label="邮箱" prop="text">
          <lay-input v-model="changeInf.email" type="text">></lay-input>
        </lay-form-item>
        <div style="text-align: right">
          <lay-button style="margin-top: 10px;" @click="this.updateContactShow = false"><lay-icon type="layui-icon-close"/> 取消</lay-button>
          <lay-button type="primary" style="margin-top: 10px; " @click="onVerifyCodeCall(2)"><lay-icon type="layui-icon-release"/> 提交</lay-button>
        </div>
      </lay-form>
    </div>
  </lay-layer>

  <lay-layout class="layout">
    <lay-header>
      <div class="admin-header">
        <h3><lay-avatar :src="require('../../public/club.svg')" radius />常网俱乐部 · 管理后台</h3>
        <div class="admin-account-actions">
          <span>{{ userInf.name }}</span>
          <button type="button" @click="onEventCall(2)">修改联系方式</button>
          <button type="button" @click="onEventCall(1)">修改密码</button>
          <button type="button" @click="logout">退出登录</button>
        </div>
      </div>
    </lay-header>
    <main class="admin-content"><router-view /></main>
  </lay-layout>
</template>

<script>
import { passwordError, passwordHint } from "@/password";
import { layer } from "@layui/layui-vue";

export default {
  setup(){
  },
  created() {
    this.$http.post('/user/verify')
        .then(response => {
          this.userInf = response.data.data || {};
        })
        .catch(error =>{
          // console.log(error);
        });
  },
  data(){
    return{
      isLevel: false,
      verifyCodeShow: false,
      verifyEventId: 0,
      changePasswordShow: false,
      passwordVisible: false,
      passwordFailure: '',
      changingPassword: false,
      passwordHint,
      updateContactShow: false,
      changeInf:{
        ori_pass: '',
        new_pass: '',
        cfm_pass:'',
        phone: '',
        email: '',
        wechat_id: ''
      },
      userInf:{},
    }
  },
  computed: {
    newPasswordError() { return passwordError(this.changeInf.new_pass); },
    passwordMismatch() { return this.changeInf.cfm_pass && this.changeInf.cfm_pass !== this.changeInf.new_pass; },
  },
  methods:{
    async logout() {
      try {
        await this.$http.post('/user/logout');
        await this.$router.replace('/login');
      } catch {
        layer.msg('暂时无法退出，请稍后重试');
      }
    },
    async savePassword() {
      if (this.changingPassword) return;
      this.passwordFailure = '';
      if (this.newPasswordError || this.passwordMismatch) return;
      this.changingPassword = true;
      try {
        const body = new URLSearchParams({ origin_pass: this.changeInf.ori_pass, new_pass: this.changeInf.new_pass });
        const { data } = await this.$http.post('/user/password', body);
        if (data.status === 3) {
          this.changePasswordShow = false;
          await this.$router.replace({ path: '/login', query: { passwordChanged: '1' } });
        } else {
          this.passwordFailure = data.status === 1 ? '当前密码有误' : '暂时无法修改密码，请重新登录后再试';
        }
      } catch {
        this.passwordFailure = '暂时无法修改密码，请稍后重试';
      } finally {
        this.changingPassword = false;
      }
    },
    onVerifyCodeSuccess(){
      this.verifyCodeShow = false;
      if(this.verifyEventId === 2){
        const { ori_pass, email, phone, wechat_id } = this.changeInf;
        const body = new URLSearchParams({ origin_pass: ori_pass, email, phone, wechat_id });
        this.$http.post('/user/contact', body)
            .then(response =>{
              if(response.data.status <= 0){
                layer.msg('Account Abnormal', {icon: 2, time: 1500});
              }
              if(response.data.status === 1){
                layer.msg('The original password was entered incorrectly.', {icon: 2, time: 1500});
              }
              if(response.data.status === 2){
                layer.msg('Database abnormality', {icon: 2, time: 1500});
              }
              if(response.data.status === 3){
                layer.msg('Update Successfully', {icon: 1, time: 1500});
                this.userInf.wechat_id = this.changeInf.wechat_id;
                this.userInf.phone = this.changeInf.phone;
                this.userInf.email = this.changeInf.email;
                this.updateContactShow = false;
                setTimeout(() => {
                  this.$router.go(0);
                }, 1500);
              }
            })
            .catch(error =>{
              // console.log(error);
              layer.msg('网络错误', {icon: 2, time: 1500});
            });
      }
    },
    onVerifyCodeClose(){
      this.verifyCodeShow = false;
    },
    onVerifyCodeCall(id){
      this.verifyEventId = id;
      if(id === 2){
        if(this.changeInf.ori_pass === ''){
          layer.msg('Need to verify password', {icon: 7, time: 1500});
          return;
        }
        if(this.changeInf.wechat_id === ''){
          layer.msg('WeChat ID can\'t be empty', {icon: 7, time: 1500});
          return;
        }
        if(this.changeInf.phone === ''){
          layer.msg('The phone number can\'t be empty', {icon: 7, time: 1500});
          return;
        }
      }
      this.onVerifyCodeSuccess();
    },
    onEventCall(value){
      if(value === 1){
        this.changeInf.ori_pass = '';
        this.changeInf.new_pass = '';
        this.changeInf.cfm_pass = '';
        this.passwordVisible = false;
        this.passwordFailure = '';
        this.changePasswordShow = true;
      }
      if(value === 2){
        this.changeInf.ori_pass = '';
        this.changeInf.phone = this.userInf.phone;
        this.changeInf.email = this.userInf.email;
        this.changeInf.wechat_id = this.userInf.wechat_id;
        this.updateContactShow = true;
      }
    }
  }
}
</script>
<style lang="less">
.layout .layui-header {
  width: 100%;
  background: #163d2c;
  color: white;
}
.admin-header, .admin-header h3, .admin-account-actions { display: flex; align-items: center; gap: 10px; }
.admin-header { min-height: 60px; padding: 0 16px; justify-content: space-between; }
.admin-header h3 { font-size: 16px; }
.admin-header button { border: 1px solid #ffffff70; border-radius: 6px; background: transparent; color: inherit; padding: 5px 9px; cursor: pointer; }
.admin-password-form { padding: 16px; display: grid; gap: 8px; }
.admin-password-form label { display: grid; gap: 4px; }
.admin-password-form input { min-width: 0; padding: 8px; border: 1px solid #afc2b1; border-radius: 6px; }
.admin-password-form button { min-height: 36px; padding: 6px 12px; justify-self: start; }
.admin-password-hint { color: #405849; }
.admin-password-error { color: #9b271e; }
.admin-content { width: 100%; min-width: 0; }
@media (max-width: 640px) {
  .layout .layui-header { height: auto; }
  .admin-header { flex-wrap: wrap; padding: 8px 12px; }
  .admin-account-actions { width: 100%; flex-wrap: wrap; }
  .admin-header button { min-height: 36px; }
}
</style>

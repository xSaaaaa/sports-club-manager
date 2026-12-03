<template>
  <lay-layer v-model="changePasswordShow" title="修改密码" :area="['500px', '320px']" z-index="1000">
    <div style="padding: 20px;">
      <lay-form :model="changeInf" required>
        <lay-form-item label="当前密码" prop="password" label-width="130px">
          <lay-input v-model="changeInf.ori_pass" type="password">></lay-input>
        </lay-form-item>
        <lay-form-item label="新密码" prop="password" label-width="130px">
          <lay-input v-model="changeInf.new_pass" type="password">></lay-input>
        </lay-form-item>
        <lay-form-item label="确认密码" prop="password" label-width="130px">
          <lay-input v-model="changeInf.cfm_pass" type="password">></lay-input>
        </lay-form-item>
        <div style="text-align: right">
          <lay-button style="margin-top: 10px;" @click="this.changePasswordShow = false"><lay-icon type="layui-icon-close"/> 取消</lay-button>
          <lay-button type="primary" style="margin-top: 10px; " @click="onVerifyCodeCall(1)"><lay-icon type="layui-icon-release"/> 提交</lay-button>
        </div>
      </lay-form>
    </div>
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
import Cookies from "js-cookie";
import { layer } from "@layui/layui-vue";

export default {
  setup(){
  },
  created() {
    this.$http.post('/user/verify?token='+Cookies.get('admin_token'))
        .then(response => {
          this.userInf = response.data.data;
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
  methods:{
    logout(){
      this.$http.post('/user/logout?token='+Cookies.get('admin_token')).then(function (a){}).catch(function(a){});
      Cookies.remove('admin_token');
      layer.msg('Logout Successfully!', {time: 1500});
      this.$router.push('/login');
    },
    onVerifyCodeSuccess(){
      this.verifyCodeShow = false;
      if(this.verifyEventId === 1){
        const pattern = /^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[$@$!%*?&])[A-Za-z\d$@$!%*?&]{8,}/;
        if(pattern.test(this.changeInf.new_pass) === false){
          this.disabled = false;
          layer.msg("The currently set password does not meet the rules: The password must be at least 8 characters long and contain uppercase and lowercase letters, numbers, and special symbols",
              {icon:7, time: 1500});
          return;
        }
        const token = Cookies.get('admin_token');
        this.$http.post(`/user/password?token=${token}&origin_pass=${encodeURIComponent(this.changeInf.ori_pass)}&new_pass=${encodeURIComponent(this.changeInf.new_pass)}`)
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
              Cookies.remove('admin_token');
              this.$router.replace('/login');
                layer.msg('Modification Successful', {icon: 1, time: 1500});
                this.changePasswordShow = false;
              }
            })
            .catch(error =>{
              // console.log(error);
              layer.msg('网络错误', {icon: 2, time: 1500});
            });
      }
      if(this.verifyEventId === 2){
        const token = Cookies.get('admin_token');
        this.$http.post(`/user/contact?token=${token}&origin_pass=${encodeURIComponent(this.changeInf.ori_pass)}&email=${encodeURIComponent(this.changeInf.email)}&phone=${encodeURIComponent(this.changeInf.phone)}&wechat_id=${encodeURIComponent(this.changeInf.wechat_id)}`)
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
      if(id === 1){
        if(this.changeInf.ori_pass === '' || this.changeInf.new_pass === '' || this.changeInf.cfm_pass === ''){
          layer.msg('Password cannot be empty', {icon: 7, time: 1500});
          return;
        }
        if(this.changeInf.new_pass !== this.changeInf.cfm_pass){
          layer.msg('Inconsistency between two passwords', {icon: 7, time: 1500});
          return;
        }
      }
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
.admin-content { width: 100%; min-width: 0; }
@media (max-width: 640px) {
  .layout .layui-header { height: auto; }
  .admin-header { flex-wrap: wrap; padding: 8px 12px; }
  .admin-account-actions { width: 100%; flex-wrap: wrap; }
  .admin-header button { min-height: 36px; }
}
</style>

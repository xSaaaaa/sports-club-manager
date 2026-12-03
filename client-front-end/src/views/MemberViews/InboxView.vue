<template>
  <van-toast v-model:show="loading" type="loading" overlay="true" duration="0"
             forbid_click="true" message="加载中…"></van-toast>
  <van-action-sheet v-model:show="setPasswordShow" :z-index="100" title="修改密码">
    <van-cell-group>
      <van-field
          label-width="9em"
          v-model="changeInf.originPass"
          type="password"
          name="原密碼"
          label="当前密码"
          placeholder=""
      />
      <van-field
          label-width="8em"
          v-model="changeInf.newPass"
          type="password"
          name="新密碼"
          label="新密码"
          placeholder=""
      />
      <van-field
          label-width="9em"
          v-model="changeInf.confirmPass"
          type="password"
          name="密碼確認"
          label="确认密码"
          placeholder=""
      />
      <br/>
      <van-row justify="center">
        <van-button round block type="primary" @click="changePassPre" icon="guide-o" style="width: 200px">
          Change Password
        </van-button>
      </van-row>
      <br/>
    </van-cell-group>
  </van-action-sheet>
  <van-action-sheet v-model:show="setContactShow" :z-index="100" title="修改联系方式">
    <p style="font-size: 8pt; color: gray; margin-left: 10pt"> Note: To update member personal information, you must contact customer service with a copy of your ID card to register!</p>
    <van-cell-group>
      <van-field
          v-model="changeInf.originPass"
          type="password"
          name="密碼"
          label="密码"
          placeholder="请输入当前密码"
      />
      <van-field
          v-model="changeInf.phone"
          type="tel"
          name="手機號碼"
          label="手机号"
          placeholder="请输入手机号"
      />
      <van-field
          v-model="changeInf.email"
          type="text"
          name="郵箱"
          label="邮箱"
          placeholder="请输入邮箱"
      />
      <van-field
          v-model="changeInf.wechat_id"
          name="微信號"
          label="微信号"
          placeholder="用于球局联络"
      />
      <br/>
      <van-row justify="center">
        <van-button round block type="primary" @click="changeContactPre" icon="guide-o" style="width: 200px">
          Update
        </van-button>
      </van-row>
      <br/>
    </van-cell-group>
  </van-action-sheet>
  <van-cell-group inset>
    <div style="margin: 20px 20px 0px 20px">
      {{memInf.name}}，你好
    </div>
    <van-cell></van-cell>
    <van-cell title="账号" size="small">{{memInf.username}}</van-cell>
    <van-cell title="会员编号">{{memInf.student_id}}</van-cell>
    <van-cell title="手机号">{{memInf.phone}}</van-cell>
    <van-cell title="邮箱" v-if="memInf.email !== ''">{{memInf.email}}</van-cell>
    <van-cell title="微信号">{{memInf.wechat_id}}</van-cell>
    <van-cell title="状态">{{memberStatus}}</van-cell>
    <van-cell title="缺席次数" v-if="memInf.state >= 0 && memInf.state <= 2">{{memInf.unsigned_num}}</van-cell>
    <van-cell title="组织次数" v-if="memInf.state === 3">{{memInf.unsigned_num}}</van-cell>
  </van-cell-group>
  <br/>
  <van-cell-group inset>
    <van-cell title="账号操作"/>
    <van-cell title="修改密码"  is-link @click="onChangePassShow"/>
    <van-cell title="修改联系方式"  is-link @click="onChangeContactShow"/>
    <van-cell v-if="wechatAvailable" title="绑定或解除微信" is-link @click="wechatDialog = true" />
    <van-dialog v-model:show="wechatDialog" title="微信账号" :show-confirm-button="false" close-on-click-overlay>
      <div style="padding: 16px">
        <a v-if="wechatLoginEnabled" href="/api/wechat/start">授权微信并绑定账号</a>
        <van-field v-model="wechatPassword" type="password" placeholder="输入会员密码以解除绑定" />
        <van-button block plain type="danger" @click="unlinkWechat">解除微信绑定</van-button>
      </div>
    </van-dialog>
    <van-cell title="退出登录" is-link @click="signout"/>
  </van-cell-group>
  <br/>
  <br/>
  <br/>
  <br/>
</template>

<script>
import Cookies from "js-cookie";
import {showSuccessToast, showFailToast, showToast, showDialog} from "vant";
import { showConfirmDialog } from 'vant';

export default {
  data(){
    return {
      memInf: {
        name: '',
        username: '',
        student_id: '',
        phone: '',
        email: '',
        wechat_id: '',
        state: 0,
        unsigned_num: 0
      },
      changeInf: {
        originPass: '',
        newPass: '',
        confirmPass: '',
        wechat_id: '',
        phone: '',
        email: '',
      },
      loading: false,
      wechatAvailable: false,
      wechatLoginEnabled: false,
      wechatDialog: false,
      wechatPassword: '',
      setPasswordShow: false,
      setContactShow: false,
      isChangePassVerifyShow: false,
      isChangeContactVerifyShow: false,

    };
  },
  computed: {
    memberStatus() {
      switch (this.memInf.state) {
        case 0:
          return '停用';
        case 1:
          return '限制报名';
        case 2:
          return '正常';
        case 3:
          return '组织者'
        case 4:
          return '管理员'
      }
      return 'Unknown';
    }
  },
  created(){
    this.$http.get('/wechat/options').then(({ data }) => {
      this.wechatAvailable = data.linked_available;
      this.wechatLoginEnabled = data.enabled;
    }).catch(() => {});
    this.loading = true;
    if(this.$route.name === 'member_membership')
      this.$memberVerify();
    else
      this.$staffVerify();
    this.$http.post('/user/verify?token='+Cookies.get('token'))
        .then(response => {

          this.memInf = response.data.data;
          this.loading = false;
        })
        .catch(error =>{
          this.loading = false;

        });
  },
  methods: {
    async unlinkWechat() {
      if (!this.wechatPassword) return showFailToast('请输入当前密码');
      try {
        await this.$http.post('/wechat/unlink', { token: Cookies.get('token'), password: this.wechatPassword });
        this.wechatDialog = false;
        showSuccessToast('微信绑定已解除');
      } catch { showFailToast('解除绑定失败，请检查密码后重试'); }
      finally { this.wechatPassword = ''; }
    },
    signout(){
      this.$http.post('/user/logout?token='+Cookies.get('token')).then(function (a){}).catch(function(a){});
      Cookies.remove('token');
      showFailToast('This account has been logged out.');
      this.$router.push('/inbox');
    },
    onChangePassShow(){
      this.changeInf.confirmPass = '';
      this.changeInf.newPass = '';
      this.changeInf.originPass = '';
      this.setPasswordShow = true;
    },
    changePassPre(){
      if(this.changeInf.originPass === '' || this.changeInf.newPass === '' || this.changeInf.confirmPass === ''){
        showFailToast('Password cannot be empty');
        return;
      }
      if(this.changeInf.newPass !== this.changeInf.confirmPass){
        showFailToast('Inconsistency between two passwords');
        return;
      }
      this.onChangePassClick();
    },
    onChangePassClick(){
      this.isChangePassVerifyShow = false;
      this.loading = true;
      const pattern = /^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[$@$!%*?&])[A-Za-z\d$@$!%*?&]{8,}/;
      if(pattern.test(this.changeInf.newPass) === false){
        this.loading = false;
        showToast("The currently set password does not meet the rules: The password must be at least 8 characters long and contain uppercase and lowercase letters, numbers, and special symbols");
        return;
      }
      const token = Cookies.get('token');
      this.$http.post(`/user/password?token=${token}&origin_pass=${encodeURIComponent(this.changeInf.originPass)}&new_pass=${encodeURIComponent(this.changeInf.newPass)}`)
          .then(response =>{
            this.loading = false;
            if(response.data.status <= 0){
              showFailToast('Account Abnormal');
            }
            if(response.data.status === 1){
              showFailToast('The original password was entered incorrectly.');
            }
            if(response.data.status === 2){
              showFailToast('Database abnormality');
            }
            if(response.data.status === 3){
              Cookies.remove('token');
              this.$router.replace('/login');
              showSuccessToast('Modification Successful');
              this.setPasswordShow = false;
            }
          })
          .catch(error =>{
            this.loading = false;

            showSuccessToast('Modification Successful');
          });
    },
    onChangeContactShow(){
      this.changeInf.phone = this.memInf.phone;
      this.changeInf.email = this.memInf.email;
      this.changeInf.wechat_id = this.memInf.wechat_id;
      this.changeInf.originPass = '';
      this.setContactShow = true;
    },
    changeContactPre(){
      if(this.changeInf.originPass === ''){
        showFailToast('Password cannot be empty');
        return;
      }
      if(this.changeInf.phone === ''){
        showFailToast('The phone number cannot be empty.');
        return;
      }
      if(this.changeInf.wechat_id === ''){
        showFailToast('WeChat ID can\'t be empty');
        return;
      }
      this.onChangeContactClick();
    },
    onChangeContactClick(){
      this.loading = true;
      this.isChangeContactVerifyShow = false;
      this.isChangePassVerifyShow = false;
      const token = Cookies.get('token');
      this.$http.post(`/user/contact?token=${token}&origin_pass=${encodeURIComponent(this.changeInf.originPass)}&email=${encodeURIComponent(this.changeInf.email)}&phone=${encodeURIComponent(this.changeInf.phone)}&wechat_id=${encodeURIComponent(this.changeInf.wechat_id)}`)
          .then(response =>{
            this.loading = false;
            if(response.data.status <= 0){
              showFailToast('Account Abnormal');
            }
            if(response.data.status === 1){
              showFailToast('Incorrect password, authentication failed');
            }
            if(response.data.status === 2){
              sshowFailToast('Database abnormality');
            }
            if(response.data.status === 3){
              showSuccessToast('Contact Updates Successful');
              this.memInf.wechat_id = this.changeInf.wechat_id;
              this.memInf.phone = this.changeInf.phone;
              this.memInf.email = this.changeInf.email;
              this.setContactShow = false;
            }
          })
          .catch(error =>{
            this.loading = false;

            showFailToast('Internet Error ');
          });
    },
    close(){
      this.isChangeContactVerifyShow = false;
      this.isChangePassVerifyShow = false;
    },
    getByteLength(str) {
      let len = 0;
      for (let i = 0; i < str.length; i++) {
        const code = str.charCodeAt(i);
        if (code >= 0 && code <= 128) {
          len += 1;
        } else {
          len += 2;
        }
      }
      return len;
    }
  }
}
</script>

<style scoped lang="scss">
.device-card {
  display: flex;
  align-items: center;
  border: 1px solid #ccc;
  border-radius: 10px;
  padding: 16px;
  width: 80%;
  margin-left: auto;
  margin-right: auto;
  margin-top: 15pt;
  max-width: 350px;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.1);
}

.device-icon {
  flex-shrink: 0;
  margin-right: 16px;
  width: 88px;
  height: 88px;
  display: flex;
  align-items: center;
  justify-content: center;
  background-image: url('~@/assets/equipment.png');
  background-size: contain;
  background-repeat: no-repeat;
}

.device-info {
  flex-grow: 1;
  text-align: center;
}

.device-name {
  font-size: 16px;
  font-weight: bold;
  margin-bottom: 8px;
}

.device-id {
  color: #666;
  margin-bottom: 12px;
}

.delete-button {
  background-color: #ff4d4f;
  color: white;
  border: none;
  border-radius: 5px;
  padding: 8px 16px;
  cursor: pointer;
  font-size: 12px;
}

.delete-button:hover {
  background-color: #ff1a1c;
}
</style>
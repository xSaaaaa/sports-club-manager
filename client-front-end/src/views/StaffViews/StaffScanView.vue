<template>
  <van-toast v-model:show="loading" type="loading" overlay="true" duration="0"
             forbid_click="true" message="加載中..."></van-toast>
  <div>
    <QrScanner v-if="showQrCodeReader" @decode="onDecodeHandler" @close="qrReaderClose" />
  </div>
  <van-nav-bar
      title="扫码签到"
      left-text="返回"
      left-arrow
      fixed
      @click-left="onClickLeft"
      placeholder
  />

  <van-notice-bar left-icon="volume-o" color="#1989fa" background="#ecf9ff" v-if="!show_sign && !isLoading"
                  style="position: fixed; z-index: 1000; width: 100%">
    <van-swipe
        vertical
        class="notice-swipe"
        :autoplay="16000"
        :touchable="false"
        :show-indicators="false"
        ref="swipe"
    >
      <van-swipe-item>{{ notice_messgae }}, this result is only used to verify the validity of this records!</van-swipe-item>
      <van-swipe-item v-if="!this.show_sign && !this.signed">If there are special circumstances that prevent you from signing in, you can send this screenshot to an administrator to complete the Re-Sign operation!</van-swipe-item>
    </van-swipe>
  </van-notice-bar>

  <br v-if="!show_sign && !isLoading"/>
  <br v-if="!show_sign && !isLoading"/>
  <div v-if="isLoading">
    <van-empty image="search" description="加载中…" />
  </div>
  <br/>
  <div v-if="!isLoading">
    <van-cell-group inset>
      <van-row justify="center" style="margin: 0px 0px 0px 0px;">
        <h4>{{actionInf.title}}&nbsp;</h4>
      </van-row>
      <van-row justify="center" style="margin: -22px 0px 0px 0px; font-size: 10pt; color: gray">
        <vue-qrcode :value="sign_code" :width="180"/>
      </van-row>
      <van-row justify="center" style="margin: 0px 0px 20px 0px; font-size: 8pt; font-weight: bold; color: gray">
        {{sign_code}}
      </van-row>
      <van-cell title="场地">{{actionInf.place}}</van-cell>
      <van-cell title="日期">{{actionInf.date}}</van-cell>
      <van-cell title="时间">{{actionInf.time_range}}</van-cell>
      <van-cell title="网球拍">{{borrow ? 'Need' : 'No Need'}}</van-cell>
      <van-cell title="状态" v-if="!this.show_sign">{{signed ? '已签到' : 'Unsigned'}}</van-cell>
      <van-cell v-if="!this.show_sign && !this.signed"></van-cell>
    </van-cell-group>
    <br/>
    <van-cell-group inset>
      <van-cell title="报名信息"/>
      <van-cell title="姓名">{{memInf.name}}</van-cell>
      <van-cell title="会员编号">{{memInf.student_id}}</van-cell>
      <van-cell title="手机号">{{memInf.phone}}</van-cell>
      <van-cell title="邮箱" v-if="memInf.email !== ''">{{memInf.email}}</van-cell>
      <van-cell title="微信号">{{memInf.wechat_id}}</van-cell>
    </van-cell-group>
    <van-submit-bar
        v-if="show_sign"
        tip="Please check the information carefully to make sure it is correct, and then finish signing in!"
        tip-icon="info-o"
        placeholder>
      <template #button>
        <van-button icon="sign" round type="warning" @click="onSignClick">签到</van-button>
      </template>
    </van-submit-bar>
  </div>
  <br/>
</template>

<script>
import QrScanner from '@/components/QrScanner';
import VueQrcode from "@/main";
import Cookies from "js-cookie";
import {showFailToast, showSuccessToast, showToast, showDialog} from "vant";

export default {
  data(){
    return {
      isLoading: true,
      showQrCodeReader: false,
      sign_code: '',
      notice_messgae: '',
      memInf: {
        name: 'loading...',
        username: 'loading...',
        student_id: 'loading...',
        phone: 'loading...',
        email: 'loading...',
        wechat_id: 'loading...',
        state: 3
      },
      borrow: false,
      signed: false,
      loading: false,
      actionInf: {
        title: 'loading...',
        place:'loading...',
        date: 'loading...',
        time_range: 'loading...'
      },
      show_sign: false
    };
  },
  components:{
    VueQrcode,
    QrScanner
  },
  created() {
    this.$staffVerify();
    this.showQrCodeReader = true;
  },
  methods:{
    qrReaderClose(){
      this.showQrCodeReader = false;
      this.$router.push({path:'/staff'});
    },
    onDecodeHandler(data){
      this.sign_code = data;
      this.showQrCodeReader = false;
      this.$http.post(`/staff/querySign?token=${Cookies.get('token')}&sign_code=${this.sign_code}`)
          .then(response => {
            if(response.status !== 200){
              this.$router.push({path:'/staff'});
              showFailToast("系统错误");
            }
            if(response.data.status < 0)
              this.$staffVerify();
            if(response.data.status === 0){
              this.$router.push({path:'/staff'});
              showFailToast("The current QR code information is invalid");
            }
            else{
              this.actionInf = response.data.data.act_inf;
              this.memInf = response.data.data.mem_inf;
              this.borrow = response.data.data.borrow;
              this.signed = response.data.data.signed;
              if(response.data.status === 1){
                this.notice_messgae = "The current code has been signed";
                showDialog({
                  message: 'The current QR code has been signed, this result is only used to verify the validity of this records',
                  confirmButtonText: '确定'
                }).then(() => {
                  // on close
                });
              }
              if(response.data.status === 2){
                this.notice_messgae = "You are not the person in charge of the relative action and cannot sign in";
                showDialog({
                  message: 'You are not the person in charge of the action to which this code belongs and cannot sign in for it, this result is only used to verify the validity of this records!',
                  confirmButtonText: '确定'
                }).then(() => {
                  // on close
                });
              }
              if(response.data.status === 3){
                this.notice_messgae = "The action it belongs to is not enabled for check-in, so you cannot check-in for it.";
                showDialog({
                  message: 'The action it belongs to is not enabled for check-in, so you cannot sign for it. this result is only used to verify the validity of this records!',
                  confirmButtonText: '确定'
                }).then(() => {
                  // on close
                });
              }
              if(response.data.status === 4){
                this.notice_messgae = "The action for which the current record belongs has been completed and cannot be signed for";
                showDialog({
                  message: 'The action for which the current record belongs has been completed and cannot be signed for, this result is only used to verify the validity of this records!',
                  confirmButtonText: '确定'
                }).then(() => {
                  // on close
                });
              }
              if(response.data.status === 5){
                this.show_sign = true;
                showToast("Please check the information carefully and make sure it is correct before signing in!");
              }
              this.isLoading = false;
            }
          })
          .catch(error =>{

            this.$router.push({path:'/staff'});
            showFailToast("网络错误");
          });
      this.isLoading = false;
    },
    onClickLeft(){
      this.$router.push({path:'/staff'});
    },
    onSignClick(){
      this.loading = true;
      this.$http.post(`/staff/finishSign?token=${Cookies.get('token')}&sign_code=${this.sign_code}`)
          .then(response => {
            this.loading = false;
            if(response.status !== 200){
              this.$router.push({path:'/staff'});
              showFailToast("系统错误");
            }
            if(response.data.status < 0)
              this.$staffVerify();
            if(response.data.status === 0){
              this.$router.push({path:'/staff'});
              showFailToast("Information Inviled");
            }
            if(response.data.status === 1){
              this.$router.push({path:'/staff'});
              showFailToast("The current code has been signed.");
            }
            if(response.data.status === 2){
              this.$router.push({path:'/staff'});
              showFailToast("The current code does not belong to this action.");
            }
            if(response.data.status === 3){
              this.$router.push({path:'/staff'});
              showFailToast("The current action is not open for signing in.");
            }
            if(response.data.status === 4){
              this.$router.push({path:'/staff'});
              showFailToast("The current action has ended and you cannot sign in.");
            }
            if(response.data.status === 5){
              this.$router.push({path:'/staff'});
              showSuccessToast("签到成功");
            }
          })
          .catch(error => {
            this.loading = false;

            this.$router.push({path:'/staff'});
            showFailToast("网络错误");
          });
    }
  }
};
</script>
<style scoped>
.notice-swipe {
  height: 40px;
  line-height: 40px;
}
</style>



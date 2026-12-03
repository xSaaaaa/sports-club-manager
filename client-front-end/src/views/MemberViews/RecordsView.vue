<template>
  <van-toast v-model:show="loading" type="loading" overlay="true" duration="0"
             forbid_click="true" message="加载中…"></van-toast>
  <van-action-sheet v-model:show="transfor_show" title="转让名额" z-index="100">
    <van-cell-group>
      <van-cell title="转让规则" label="报名截止后可转让名额。填写对方账号可定向转让，留空时符合条件的会员可接受。接受后原签到码失效。"/>
      <van-field
          v-model="username"
          name="username"
          label="账号"
          placeholder="接收人账号"
      />
      <br/>
      <van-row justify="center">
        <van-button round block type="success" @click="send_transfor_first" icon="guide-o" style="width: 200px">
          Transfer Initiation
        </van-button>
      </van-row>
      <br/>
    </van-cell-group>
  </van-action-sheet>
  <van-action-sheet v-model:show="wechat_show" title="微信联系群" z-index="100">
    <van-cell-group>
      <van-cell title="通知">
        <template #label>
          Please long press the QR code below and select “Scan QR Code” to join the wechat group after the jump.
          Please use your registered WeChat {{wechat_id}} join this group. If you join under a different account, you may be removed from the chat by the administrator.
          If your WeChat account has changed, please update your contact information in a timely manner.
        </template>
      </van-cell>
      <van-row justify="center" style="margin: 0px 0px 0px 0px; font-size: 10pt; color: gray">
        <vue-qrcode :value="wechat_url" :width="300"/>
      </van-row>
      <van-row justify="center" style="margin: 0px 0px 0px 0px; font-size: 8pt; color: gray">
        *Long press QR code to join the group, for account owner only
      </van-row>
      <br/>
    </van-cell-group>
  </van-action-sheet>
  <van-pull-refresh
      pulling-text="下拉刷新"
      loosing-text="松开后刷新"
      loading-text="加载中…"
      success-text="刷新成功"
      v-model="isLoading"
      @refresh="onRefresh"
  >
    <div v-if="recordList.length === 0">
      <van-empty description="暂无出场记录" />
    </div>
    <van-row justify="center">
      <div v-for="item in recordList">
        <van-cell-group inset style="width: min(90vw, 430px)">
          <van-row justify="center" style="margin: 10px 0px 0px 0px;">
            <van-image
                width="90"
                height="90"
                :src="require('../../../public/club.svg')"
            />
          </van-row>
          <van-row justify="center" style="margin: 5px 0px 5px 0px; font-size: 12pt">
            {{item.action_title}}
          </van-row>
          <van-row justify="center" style="margin: 0px 0px 0px 0px; font-size: 9pt; color: gray">
            Time: {{item.action_time_range}} &nbsp; {{item.action_date}}
          </van-row>
          <van-row justify="center" style="margin: 0px 0px 0px 0px; font-size: 9pt; color: gray">
            Location: {{item.action_place}} &nbsp; &nbsp; Racket: {{item.borrow ? 'Borrowed' : 'Unborrowed'}}
          </van-row>
          <van-row justify="center" style="margin: 0px 0px 0px 0px; font-size: 9pt; color: gray">
            {{item.account_name}}({{item.account_student_id}})
          </van-row>
          <van-divider/>
          <van-row justify="center" style="margin: 10px 0px 0px 0px; font-size: 8pt;">
            {{item.sign_code}}
          </van-row>
          <van-row justify="center" style="margin: 0px 0px 0px 0px; font-size: 10pt; font-weight: bold; color: gray">
            <vue-qrcode :value="item.sign_code" :width="240"/>
          </van-row>
          <van-row justify="center" style="margin: 0px 0px 10px 0px; font-size: 8pt; color: gray">
            *Please show this code to verify, for account owner only
          </van-row>

          <van-divider/>
          &nbsp&nbsp
          <van-cell style="margin: -38px 0px 10px 0px;">
            <template #title>
              <div style="font-size: 9pt; margin: 6px 0px 0px 10px; font-weight: bold;">
                {{item.state == 1 ? "已签到" : "Unsigned"}}
              </div>
            </template>
            <div v-if="item.action_state < 4">
              <van-button v-if="item.action_state === 3" @click="onTransforClick(item.id)" type="warning" size="mini" icon="share-o">转让</van-button>&nbsp
              <van-button v-if="item.action_state === 3" @click="onWechatClick(item.id)" type="success" size="mini" icon="chat-o">WeChat</van-button>
              <van-button v-if="item.action_state < 3" @click="onCanclClick(item.id)" type="danger" size="mini" icon="cross" :disabled="buttonDisabled">Quit Participation</van-button>
            </div>
            <div v-else-if="item.action_state == 4" style="font-size: 8pt; color: red; font-weight: bold; margin: 7px 0px 0px 0px;">
              In Progress
            </div>
            <div v-else style="font-size: 8pt; color: black; margin: 7px 0px 0px 0px;">
              Terminated
            </div>
          </van-cell>
        </van-cell-group>
        <br/>
      </div>
    </van-row>
    <br/>
    <br/>
  </van-pull-refresh>
</template>

<script>
import VueQrcode from "@/main";
import {showConfirmDialog, showFailToast, showSuccessToast} from 'vant';
import Cookies from "js-cookie";

export default {
  components: {VueQrcode},
  created(){
    this.loading = true;
    this.onRefresh();
  },
  data(){
    return{
      buttonDisabled: false,
      isLoading: false,
      isShow: false,
      currentId: -1,
      recordList: [ ],
      wechat_id: '',
      wechat_url: '',
      wechat_show: false,
      transfor_show: false,
      transfor_account: '',
      loading: false,
      username: ''
    };
  },
  methods: {
    onRefresh() {
      this.isLoading = true;
      this.$http.post('/action/queryRecord?token='+Cookies.get('token'))
          .then(response => {
            this.loading = false;
            this.isLoading = false;
            if(response.status === 200){
              if(response.data.status <= 0){
                this.$memberVerify();
                return;
              }
              this.recordList = response.data.data;
            }
          })
          .catch(error =>{
            this.loading = false;
            this.isLoading = false;

          });
    },
    onTransforClick(id) {
      this.currentId = id;
      this.username = '';
      this.transfor_show = true;
    },
    onCanclClick(id) {
      this.currentId = id;
      showConfirmDialog({
        title: '确认操作',
        confirmButtonText: '继续',
        cancelButtonText: '取消',
        message:
            '取消后，名额将按候补顺序补给其他会员。确定取消报名？',
      }).then(() => {
            this.buttonDisabled = true;
            this.loading = true;
            this.$http.post('/action/cancelAction?token='+Cookies.get('token')
                +`&record_id=${this.currentId}`)
                .then(response => {
                  this.loading = false;
                  if(response.status !== 200){
                    showFailToast("系统错误");
                    this.buttonDisabled = false;
                  }
                  if(response.data.status === -2){
                    this.$memberVerify();
                  }
                  if(response.data.status === -1){
                    showFailToast("The record does not exist, please refresh the page");
                    this.buttonDisabled = false;
                  }
                  if(response.data.status === 0){
                    showFailToast("The current action has ended for participation and cannot be canceled");
                    this.buttonDisabled = false;
                  }
                  if(response.data.status === 1){
                    showFailToast("User information does not match records");
                    this.buttonDisabled = false;
                  }
                  if(response.data.status === 2){
                    showSuccessToast("Quit participation successful!");
                    this.onRefresh();
                    this.buttonDisabled = false;
                  }
                })
                .catch(error => {
                  this.loading = false;

                  showFailToast("网络错误");
                  this.buttonDisabled = false;
                });
      }).catch(() => {});
    },
    onWechatClick(id){
      this.loading = true;
      this.currentId = id;
      this.buttonDisabled = true;
      this.$http.post('/action/queryWechatGroup?token='+Cookies.get('token')
          +`&record_id=${this.currentId}`)
          .then(response => {
            this.loading = false;
            if(response.status !== 200){
              showFailToast("系统错误");
              this.buttonDisabled = false;
            }
            if(response.data.status <= 0){
              showFailToast("Please refresh the page and try again");
              this.buttonDisabled = false;
            }
            if(response.data.status > 0){
              this.wechat_id = response.data.data.wechat_id;
              this.wechat_url = response.data.data.wechat_url;
              this.wechat_show = true;
            }
          })
          .catch(error => {
            this.loading = false;
            showFailToast("网络错误");
            this.buttonDisabled = false;
          })

    },
    close(){
      this.isShow = false;
    },
    send_transfor_first(){
      this.send_transfor();
    },
    send_transfor(){
      this.loading = true;
      this.isShow = false;
      this.buttonDisabled = true;
      this.$http.post(`transfer/transferRecord?token=${Cookies.get('token')}&record_id=${this.currentId}
                           &receive_user=${encodeURIComponent(this.username)}`)
          .then(response => {
            this.loading = false;
            if(response.status !== 200){
              showFailToast("系统错误");
              this.buttonDisabled = false;
            }
            if(response.data.status === -2){
              this.$memberVerify();
            }
            if(response.data.status === -1){
              showFailToast("Please refresh the page and try again");
              this.buttonDisabled = false;
              this.transfor_show = false;
            }
            if(response.data.status === 0){
              showFailToast("The current action is already in progress/has terminated, so the transfer cannot be initiated.");
              this.buttonDisabled = false;
              this.transfor_show = false;
              this.onRefresh();
            }
            if(response.data.status === 1){
              showFailToast("The account does not match, please refresh the page and try again");
              this.buttonDisabled = false;
              this.transfor_show = false;
            }
            if(response.data.status === 2){
              showFailToast("The current record has been transferred. Please wait patiently for the receiving user to complete the operation.");
              this.buttonDisabled = false;
              this.transfor_show = false;
            }
            if(response.data.status === 3){
              showFailToast("The receiving user message was not found. Please check carefully whether the username is complete and correct.");
              this.buttonDisabled = false;
            }
            if(response.data.status === 4){
              showSuccessToast("The transfer is successful and the other party will receive your transfer");
              this.buttonDisabled = false;
              this.transfor_show = false;
            }
          })
          .catch(error => {
            this.loading = false;
            showFailToast("网络错误");
            this.buttonDisabled = false;
          });
    }
  }
}
</script>
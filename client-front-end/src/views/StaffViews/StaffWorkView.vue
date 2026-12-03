<template>
  <van-pull-refresh
      pulling-text="下拉刷新"
      loosing-text="松开后刷新"
      loading-text="加载中…"
      success-text="刷新成功"
      v-model="isLoading"
      @refresh="onRefresh"
  >
    <div v-if="workList.length === 0">
      <van-empty description="暂无负责的球局" />
    </div>
    <van-row justify="center">
      <div v-for="(item, index) in workList">
        <van-cell-group inset style="width: min(90vw, 430px)">
          <van-row justify="center" style="margin: 10px 0px 0px 0px;">
            <van-image
                width="90"
                height="90"
                :src="require('../../../public/club.svg')"
            />
          </van-row>
          <van-row justify="center" style="margin: -20px 0px 0px 0px;">
            <h4>{{item.action_title}}</h4>
          </van-row>
          <van-cell title="球局日期">{{item.action_date}}</van-cell>
          <van-cell title="球局时间">{{item.action_time_range}}</van-cell>
          <van-cell title="球局场地">{{item.action_place}}</van-cell>
          <van-cell title="借用球拍">{{item.borrow_num}} {{item.borrow_num > 1 ? "支" : "支"}} </van-cell>
          <van-cell title="报名名单">
            <template #label style="font-size: 8pt" v-if="item.action_member_show">
              展开查看
            </template>
            <van-button v-if="!item.action_member_show" :disabled="disabled" type="primary" icon="add-o" size="mini" @click="onMemberQuery(index)">详情</van-button>
          </van-cell>
          <van-collapse v-model="item.action_names" v-if="item.action_member_show">
            <van-collapse-item v-for="j in item.action_member_list" :title="j.name" :name="j.student_id">
              会员编号：{{j.student_id}}
              <br/>
              微信号：{{j.wechat_id}}
              <br/>
              手机号：{{j.phone}}
              <br/>
              借用球拍：{{j.borrow ? "需要借用" : "不需要"}}
            </van-collapse-item>
          </van-collapse>
          <van-cell>
            <div v-if="item.action_state === 1">草稿</div>
            <div v-else-if="item.action_state === 2">报名中</div>
            <van-button v-else-if="item.action_state === 3" @click="onBeginClick(index)" type="success" size="small" icon="play-circle-o" :disabled="disabled">开始签到</van-button>
            <van-button v-else-if="item.action_state === 4" @click="onEndClick(index)" type="danger" size="small" icon="stop-circle-o" :disabled="disabled">结束球局</van-button>
            <div v-else>已结束</div>
          </van-cell>
        </van-cell-group>
        <br/>
      </div>
    </van-row>
  </van-pull-refresh>
  <br/>
  <br/>
</template>

<script>
import {showFailToast, showSuccessToast} from "vant";
import Cookies from "js-cookie";
export default {
  data(){
    return {
      isLoading: false,
      workList: [],
      disabled: false

    };
  },
  created(){
    this.$staffVerify();
    this.onRefresh();
  },
  methods:{
    onRefresh(){
      this.isLoading = true;
      this.$http.post('/staff/queryAction?token='+Cookies.get('token'))
          .then(response => {
            if(response.status === 200 && response.data.status === 1)
              this.workList = response.data.data;
            for(var i in this.workList)
              this.workList[i].action_member_show = false;
          })
          .catch(error =>{
            showFailToast("网络错误");

          });
      this.isLoading = false;
    },
    onBeginClick(index){
      this.disabled = true;
      this.$http.post(`/staff/startSign?token=${Cookies.get('token')}&action_id=${this.workList[index].id}`)
          .then(response => {
            if(response.status !== 200)
              showFailToast("系统错误");
            if(response.data.status < 0)
              this.$staffVerify();
            if(response.data.status === 0)
              showFailToast("Please refresh the page and try again");
            if(response.data.status === 1)
              showFailToast("Enrollment is not yet closed, please try again later.");
            if(response.data.status === 2)
              showFailToast("Current account not on duty for this action");
            if(response.data.status === 3)
              showFailToast("The current action is not yet ready for check-in, please try again later.");
            if(response.data.status === 4){
              showSuccessToast("签到已开启，请扫描会员的签到码。");
              this.workList[index].action_state = 4;
            }
            this.disabled=false;
          })
          .catch(error =>{

            showFailToast("网络错误");
            this.disabled=false;
          });
    },
    onEndClick(index){
      this.disabled = true;
      this.$http.post(`/staff/stopAction?token=${Cookies.get('token')}&action_id=${this.workList[index].id}`)
          .then(response => {
            if(response.status !== 200)
              showFailToast("系统错误");
            if(response.data.status < 0)
              this.$staffVerify();
            if(response.data.status === 0)
              showFailToast("Please refresh the page and try again");
            if(response.data.status === 1)
              showFailToast("Enrollment is not yet open, please try again later.");
            if(response.data.status === 2)
              showFailToast("Current account not on duty for this action");
            if(response.data.status === 3)
              showFailToast("The current action is not allowed to terminate yet, please try again later.");
            if(response.data.status === 4){
              showSuccessToast("The current action has ended, thank you for your duty, hard work!");
              this.workList[index].action_state = 5;
            }
            this.disabled=false;
          })
          .catch(error =>{

            showFailToast("网络错误");
            this.disabled=false;
          });
    },
    onMemberQuery(index){
      this.disabled = true;
      this.$http.post(`/staff/queryActionMember?token=${Cookies.get('token')}&action_id=${this.workList[index].id}`)
          .then(response => {
            if(response.status === 200 && response.data.status === 1){
              this.workList[index].action_member_list = response.data.data;
              this.workList[index].action_names = [];
              this.workList[index].action_member_show = true;
              this.disabled = false;
            }
          })
          .catch(error =>{

            showFailToast("网络错误");
            this.disabled=false;
          });

    }
  }
}
/*

* */
</script>

<style scoped lang="scss">

</style>
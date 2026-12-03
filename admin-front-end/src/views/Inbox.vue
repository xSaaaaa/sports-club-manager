<template>
  <main class="dashboard">
    <header>
      <h1>俱乐部概览</h1>
      <router-link to="/main/action/create"><lay-button type="primary">创建球局</lay-button></router-link>
    </header>
    <p v-if="loading" role="status">正在读取统计…</p>
    <dl class="stats" v-else>
      <div><dt>会员</dt><dd>{{ totalMembers }}</dd></div>
      <div><dt>组织者</dt><dd>{{ totalStuffs }}</dd></div>
      <div><dt>球局</dt><dd>{{ totalActions }}</dd></div>
      <div><dt>报名记录</dt><dd>{{ totalRecords }}</dd></div>
      <div><dt>缺席记录</dt><dd>{{ totalUnsignedRecords }}</dd></div>
      <div><dt>人均组织场次</dt><dd>{{ avaregeWorkTimes }}</dd></div>
    </dl>
    <div class="rankings">
      <section>
        <h2>管理员</h2>
        <dl v-if="userInf" class="account">
          <dt>账号</dt><dd>{{ userInf.username }}</dd>
          <dt>姓名</dt><dd>{{ userInf.name }}</dd>
          <dt v-if="userInf.phone">手机号</dt><dd v-if="userInf.phone">{{ userInf.phone }}</dd>
          <dt v-if="userInf.email">邮箱</dt><dd v-if="userInf.email">{{ userInf.email }}</dd>
          <dt v-if="userInf.wechat_id">微信号</dt><dd v-if="userInf.wechat_id">{{ userInf.wechat_id }}</dd>
        </dl>
      </section>
      <section>
        <h2>缺席次数</h2>
        <ol v-if="unsignMemberList.length">
          <li v-for="item in unsignMemberList" :key="item.id || item.name">{{ item.name }} · {{ item.unsigned_num }} 次</li>
        </ol>
        <p v-else>暂无记录</p>
      </section>
      <section>
        <h2>组织场次</h2>
        <ol v-if="stuffMemberList.length">
          <li v-for="item in stuffMemberList" :key="item.id || item.name">{{ item.name }} · {{ item.unsigned_num }} 场</li>
        </ol>
        <p v-else>暂无记录</p>
      </section>
    </div>
  </main>
</template>

<script>
import Cookies from "js-cookie";

export default {
  created() {
    this.loading = true;
    this.$http.post('/member/queryInboxData?token=' + Cookies.get("admin_token"))
    .then(response => {
      this.loading = false;
      if(response.status !== 200){
        return;
      }
      if(response.data.status === -1){
        this.$clear();
        return;
      }
      this.totalActions = response.data.data.totalActions;
      this.avaregeWorkTimes = response.data.data.avarageWorkTimes;
      this.totalUnsignedRecords = response.data.data.totalUnsignedRecords;
      this.totalStuffs = response.data.data.totalStuffs;
      this.totalMembers = response.data.data.totalMembers;
      this.totalRecords = response.data.data.totalRecords;
      this.userInf = response.data.data.user_inf;
      this.stuffMemberList = response.data.data.StuffMemberList ?? [];
      this.unsignMemberList = response.data.data.UnsignMemberList ?? [];

    }).catch(error => {
      this.loading = false;
    })
  },
  data(){
    return{
      loading: false,
      userInf: null,
      totalActions: 0,
      totalRecords: 0,
      totalMembers: 0,
      totalStuffs: 0,
      totalUnsignedRecords: 0,
      avaregeWorkTimes: 0.0,
      stuffMemberList:[],
      unsignMemberList:[]
    };
  }
}
</script>

<style scoped>
.dashboard { box-sizing: border-box; width: 100%; max-width: 1180px; margin: 0 auto; padding: clamp(14px, 3vw, 36px); }
.dashboard header { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 14px; margin-bottom: 22px; }
.dashboard h1 { font-size: clamp(22px, 4vw, 32px); }
.dashboard h2 { font-size: 18px; margin-bottom: 14px; }
.stats, .rankings { display: grid; grid-template-columns: repeat(auto-fit,minmax(min(100%, 140px),1fr)); gap: 12px; }
.stats > div, .rankings > section { background: white; border: 1px solid #d9e3d7; border-radius: 12px; padding: 16px; }
.stats dt, .rankings p { color: #4c6355; }
.stats dd { margin: 8px 0 0; color: #163d2c; font-size: 25px; font-weight: 650; }
.rankings { margin-top: 18px; grid-template-columns: repeat(auto-fit,minmax(min(100%, 210px),1fr)); }
.rankings li { margin-bottom: 8px; }
.account { display: grid; grid-template-columns: max-content 1fr; gap: 7px 12px; }
.account dd { margin: 0; overflow-wrap: anywhere; }
</style>

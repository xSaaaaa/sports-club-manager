<template>
  <lay-layer v-model="loading" type="3" shade-close="false"/>
  <lay-layer v-model="disabled" type="3" shade-close="false"/>
  <lay-layer v-model="editUserShow" title="编辑账号" :area="['600px', '620px']" z-index="1000">
    <lay-form :model="editUserInf">
      <lay-quote>Account Information</lay-quote>
      <lay-row space="10" style="margin-top: 10pt; width: 590px">
        <lay-col md="14">
          <lay-form-item label="账号" prop="text" style="text-align: left"  label-width="100px" required>
            <lay-input v-model="editUserInf.username" type="test" style="width: 222px"></lay-input>
          </lay-form-item>
        </lay-col>
        <lay-col md="10">
          <lay-form-item label="状态" prop="text">
            <lay-select v-model="editUserInf.state" placeholder="Select..." style="width: 150px" >
              <lay-select-option :value="-1" label="待审核"></lay-select-option>
            </lay-select>
          </lay-form-item>
        </lay-col>
      </lay-row>
      <lay-quote>Personal Information</lay-quote>
      <lay-row space="4" style="margin-top: 10pt; width: 590px">
        <lay-col md="12">
          <lay-form-item label="姓名" prop="text" style="text-align: left" required>
            <lay-input v-model="editUserInf.name" type="text" style="width: 200px"></lay-input>
          </lay-form-item>
        </lay-col>
        <lay-col md="12">
          <lay-form-item label="会员卡号" prop="text" style="text-align: left" required>
            <lay-input v-model="editUserInf.card_id" type="text" style="width: 200px"></lay-input>
          </lay-form-item>
        </lay-col>
        <lay-col md="24">
          <lay-form-item label="会员编号" prop="text" style="text-align: left;" label-width="104px" required>
            <lay-input v-model="editUserInf.student_id" type="text" style="width: 466px"></lay-input>
          </lay-form-item>
        </lay-col>
      </lay-row>
      <lay-quote>Contact information</lay-quote>
      <lay-row space="4" style="margin-top: 10pt; width: 590px">
        <lay-col md="12">
          <lay-form-item label="手机号" prop="text" style="text-align: left" required>
            <lay-input v-model="editUserInf.phone" type="text" style="width: 200px"></lay-input>
          </lay-form-item>
        </lay-col>
        <lay-col md="12">
          <lay-form-item label="微信号" prop="text" style="text-align: left" required>
            <lay-input v-model="editUserInf.wechat_id" type="text" style="width: 200px"></lay-input>
          </lay-form-item>
        </lay-col>
        <lay-col md="24">
          <lay-form-item label="邮箱" prop="text" style="text-align: left">
            <lay-input v-model="editUserInf.email" type="text" style="width: 496px"></lay-input>
          </lay-form-item>
        </lay-col>
      </lay-row>
      <div style="text-align: right; margin-top: -3px;">
        <lay-button @click="this.editUserShow = false"><lay-icon type="layui-icon-close"/> 取消</lay-button>
        <lay-button type="primary" style="margin-right: 20px" @click="onEditSubmit" :disabled="disabled"><lay-icon type="layui-icon-release"/> 提交</lay-button>
      </div>
    </lay-form>
  </lay-layer>

  <lay-table
      :page="page"
      :columns="columns"
      :data-source="dataSource"
      style="margin: 10pt; height: calc(100vh - 70pt);"
      :default-toolbar="true"
      @change="change">
    <template #toolbar>
      <lay-row>
        <lay-col md="24">
          <lay-breadcrumb style="margin-left: 6pt">
            <lay-breadcrumb-item title="会员账号"></lay-breadcrumb-item>
            <lay-breadcrumb-item title="审核"></lay-breadcrumb-item>
          </lay-breadcrumb>
        </lay-col>
        <lay-col md="24" style="margin-top: 4pt">
          <lay-input v-model="preQuery.name" size="sm" type="text" style="width: 120pt" placeholder="姓名" prefix-icon="layui-icon-user"></lay-input>
          <lay-input v-model="preQuery.student_id" size="sm" type="text" style="width: 180pt; margin-left: 10pt" placeholder="会员编号" prefix-icon="layui-icon-read"></lay-input>
          <lay-button type="primary" size="sm" style="margin-left: 10pt" prefix-icon="layui-icon-search" @click="queryData(-1)" :disabled="loading">Query</lay-button>
        </lay-col>
      </lay-row>
    </template>
    <template #empty>
      <lay-empty description="暂无记录"></lay-empty>
    </template>
    <template v-slot:operator="{ rowIndex }">
      <lay-button size="xs" type="normal" :disabled="this.loading" @click="onEditShow(rowIndex)"><lay-icon type="layui-icon-tabs"/> 编辑</lay-button>
      <lay-button size="xs" type="primary" :disabled="this.loading" @click="onPassSubmit(rowIndex)" style="background: green"><lay-icon type="layui-icon-ok"/> Approval</lay-button>
      <lay-button size="xs" type="danger" :disabled="this.loading" @click="onDeleteSubmit(rowIndex)"><lay-icon type="layui-icon-delete"/> 删除</lay-button>
    </template>
  </lay-table>
</template>

<script>
import {layer} from "@layui/layui-vue";
import Cookies from "js-cookie";

export default {
  beforeRouteLeave (to, from, next) {
    if (this.intervalId) {
      clearInterval(this.intervalId);
    }
    next();
  },
  created() {
    this.loading = true;
    this.queryData();
    this.intervalId = setInterval(this.queryData, 10000);
  },
  beforeDestroy() {
    // 销毁计时器
    if (this.intervalId) {
      clearInterval(this.intervalId);
    }
  },
  data(){
    return{
      preQuery:{
        name: '',
        student_id: ''
      },
      query:{
        name: '',
        student_id: ''
      },
      loading: false,
      page:{
        current: 1,
        limit: 10,
        total: 0
      },
      columns:[
        { title:"账号", minWidth:"320px", resize:true, key:"username"},
        { title:"姓名", minWidth:"160px", resize:true, key:"name" },
        { title:"会员编号", minWidth:"240px", resize:true, key:"student_id" },
        { title:"会员卡号", minWidth:"160px", resize:true, key:"card_id" },
        { title:"微信号", minWidth:"200px", resize:true, key:"wechat_id"},
        { title:"手机号", minWidth:"200px", resize:true, key:"phone" },
        { title:"State", minWidth:"160px", resize:true, key:"status_name" },
        { title:"Operation" , width: "260px", customSlot:"operator", key:"operator", fixed: "right", ignoreExport: true }
      ],
      dataSource:[],
      editUserInf:{
        id: -1,
        username: '',
        name: '',
        phone: '',
        state: -1,
        student_id: '',
        wechat_id: '',
        email: '',
        card_id: '',
      },
      editUserShow: false,
      disabled: false,
      currentIndex: -1
    };
  },
  methods: {
    change() {
      this.queryData();
    },
    queryData(val){
      if(val != null){
        this.query.name = this.preQuery.name;
        this.query.student_id = this.preQuery.student_id;
        this.loading = true;
      }
      this.$http.post(`/member/queryReviewMembers?token=${Cookies.get('admin_token')}&name=${encodeURIComponent(this.query.name)}
&student_id=${encodeURIComponent(this.query.student_id)}&page_size=${this.page.limit}&page_number=${this.page.current}`)
          .then(res => {
            if(res.status !== 200){
              layer.msg('系统错误', {icon: 2, time: 1500});
              this.loading = false;
              return;
            }
            // console.log(res.data.data);
            if(res.data.status < 0){
              if (this.intervalId) {
                clearInterval(this.intervalId);
              }
              this.$clear();
              this.loading = false;
              return;
            }
            for(var i in res.data.data)
              this.computedStatusName(res.data.data[i]);
            this.dataSource = res.data.data;
            this.page.total = res.data.status;
            this.loading = false;
          })
          .catch(error => {
            layer.msg('Internet Error！', {icon: 2, time: 1500});
            this.loading = false;
          })
    },
    computedStatusName(obj){
      obj.status_name = '';
      switch(obj.state){
        case -1:
          obj.status_name = '待审核'; break;
        case 0:
          obj.status_name = '停用'; break;
        case 1:
          obj.status_name = '缺席管理'; break;
        case 2:
          obj.status_name = '正常'; break;
        case 3:
          obj.status_name = '组织者'; break;
        case 4:
          obj.status_name = '管理员';
      }
    },
    onEditShow(id){
      this.currentIndex = id;
      this.editUserInf = JSON.parse(JSON.stringify(this.dataSource[id]));
      this.editUserShow = true;
    },
    onEditSubmit(){
      if(this.editUserInf.username === '' || this.editUserInf.name === '' || this.editUserInf.card_id === '' ||
      this.editUserInf.phone === '' || this.editUserInf.wechat_id === '' || this.editUserInf.student_id === ''){
        layer.msg('Required fields cannot be blank', {icon: 7, time: 1500});
        return;
      }
      this.disabled = true;
      this.$http.post(`/member/updateUserInf?token=${Cookies.get('admin_token')}&id=${this.editUserInf.id}&username=${encodeURIComponent(this.editUserInf.username)}&name=${encodeURIComponent(this.editUserInf.name)}\
&card_id=${encodeURIComponent(this.editUserInf.card_id)}&phone=${encodeURIComponent(this.editUserInf.phone)}&state=${encodeURIComponent(this.editUserInf.state)}&wechat_id=${encodeURIComponent(this.editUserInf.wechat_id)}\
&email=${encodeURIComponent(this.editUserInf.email)}&student_id=${encodeURIComponent(this.editUserInf.student_id)}`)
          .then(res => {
            if(res.status === 200){
              if(res.data.status === -2) {
                this.$clear();
                return;
              }
              if(res.data.status === -1){
                this.disabled = false;
                this.editUserShow = false;
                layer.msg('It is not allowed to edit the information of the currently registered user.',{icon: 7, time: 1500});
                return;
              }
              if(res.data.status === 0){
                this.disabled = false;
                layer.msg('Currently modified username duplicates with other accounts',{icon: 7, time: 1500});
                return;
              }
              if(res.data.status === 1){
                this.disabled = false;
                this.editUserShow = false;
                layer.msg('The current account has been deleted, please refresh the page and try again',{icon: 7, time: 1500});
                return;
              }
              this.dataSource[this.currentIndex] = JSON.parse(JSON.stringify(this.editUserInf));
              this.computedStatusName(this.dataSource[this.currentIndex]);
              this.disabled = false;
              this.editUserShow = false;
              layer.msg('Update successfully!',{icon: 1, time: 1500});
            }else{
              layer.msg('系统错误',{icon: 1, time: 1500});
            }
          })
          .catch(res => {
            layer.msg('网络错误', {icon: 2, time: 1500})
          })
    },
    onDeleteSubmit(index){
      layer.confirm(`Whether to confirm the deletion of the account “${this.dataSource[index].username}”, the information won't be recoverable, should I continue?`,
          {
            title:"Query",
            icon: 3,
            btn: [
              {text:'确认', callback: (id) => {
                  layer.close(id);
                  this.$http.post(`/member/deleteUser?token=${Cookies.get('admin_token')}&user_id=${this.dataSource[index].id}`)
                      .then(res => {
                        if(res.status === 200){
                          if(res.data.status === -2) {
                            this.$clear();
                            return;
                          }
                          if(res.data.status === -1){
                            this.disabled = false;
                            this.changePasswordShow = false;
                            layer.msg('Deletion of currently logged in account is not allowed',{icon: 7, time: 1500});
                            return;
                          }
                          if(res.data.status === 0){
                            this.disabled = false;
                            this.changePasswordShow = false;
                            layer.msg('The current account has been deleted, please refresh the page and try again',{icon: 7, time: 1500});
                            return;
                          }
                          this.dataSource[this.currentIndex] = JSON.parse(JSON.stringify(this.editUserInf));
                          this.computedStatusName(this.dataSource[this.currentIndex]);
                          this.disabled = false;
                          this.changePasswordShow = false;
                          layer.msg('Current account deleted successfully',{icon: 1, time: 1500});
                          if(this.dataSource.length === 1 && this.page.current > 1){
                            this.page.current = this.page.current - 1;
                          }
                          this.queryData();
                        }else{
                          layer.msg('系统错误',{icon: 1, time: 1500});
                        }
                      })
                      .catch(res => {
                        layer.msg('网络错误', {icon: 2, time: 1500})
                      })

                }
              },
              {text:'取消', callback: (id) => {
                  layer.close(id);
              }
              }
            ]
          }
      );
    },
    onPassSubmit(index){
      this.$http.post(`/member/passUser?token=${Cookies.get('admin_token')}&user_id=${this.dataSource[index].id}`)
          .then(res => {
            if(res.status === 200){
              if(res.data.status === -2) {
                this.$clear();
                return;
              }
              if(res.data.status === 0){
                this.disabled = false;
                this.changePasswordShow = false;
                layer.msg('The current account has been deleted, please refresh the page and try again.',{icon: 7, time: 1500});
                return;
              }
              this.dataSource[this.currentIndex] = JSON.parse(JSON.stringify(this.editUserInf));
              this.computedStatusName(this.dataSource[this.currentIndex]);
              this.disabled = false;
              this.changePasswordShow = false;
              layer.msg('Current Account Approved',{icon: 1, time: 1500});
              if(this.dataSource.length === 1 && this.page.current > 1){
                this.page.current = this.page.current - 1;
              }
              this.queryData();
            }else{
              layer.msg('系统错误',{icon: 1, time: 1500});
            }
          })
          .catch(res => {
            layer.msg('网络错误', {icon: 2, time: 1500})
          });
    }
  }
}

</script>

<style>

</style>

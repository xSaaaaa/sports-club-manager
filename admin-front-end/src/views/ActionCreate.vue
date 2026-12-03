<template>
  <main class="match-form">
    <h1>创建球局</h1>
    <lay-form :model="form">
      <lay-form-item label="球局名称"><lay-input v-model="form.title" /></lay-form-item>
      <lay-form-item label="场馆及场地"><lay-input v-model="form.place" placeholder="例：奥体中心 3 号场" /></lay-form-item>
      <lay-form-item label="类型">
        <lay-select v-model="form.format">
          <lay-select-option v-for="format in formats" :key="format" :value="format" :label="format" />
        </lay-select>
      </lay-form-item>
      <lay-form-item label="人数上限"><lay-input-number v-model="form.max_num" :min="1" :max="40" /></lay-form-item>
      <lay-form-item label="开始时间"><input v-model="form.open_time" type="datetime-local" aria-label="开始时间" /></lay-form-item>
      <lay-form-item label="报名截止"><input v-model="form.registration_deadline" type="datetime-local" aria-label="报名截止" /><p>留空时，开场前 30 分钟截止。</p></lay-form-item>
      <lay-form-item label="结束时间"><input v-model="form.close_time" type="datetime-local" aria-label="结束时间" /></lay-form-item>
      <lay-form-item label="组织者">
        <lay-select v-model="form.staff_user_id" placeholder="选择组织者">
          <template #header><lay-input v-model="search" placeholder="按姓名搜索" @input="loadStaff" /></template>
          <lay-select-option v-for="member in staff" :key="member.id" :value="member.id" :label="member.name" />
        </lay-select>
      </lay-form-item>
      <lay-form-item label="参考水平"><lay-input v-model="form.level" placeholder="例：2.5–3.0" /></lay-form-item>
      <lay-form-item label="费用说明"><lay-input v-model="form.fee" placeholder="例：场地费现场均摊" /></lay-form-item>
      <lay-form-item label="球局说明"><lay-textarea v-model="form.description" /></lay-form-item>
      <lay-form-item label="报名规则"><lay-textarea v-model="form.rules" /></lay-form-item>
      <lay-button type="primary" :disabled="busy" @click="save">保存草稿</lay-button>
    </lay-form>
  </main>
</template>

<script>
import Cookies from 'js-cookie';
import { layer } from '@layui/layui-vue';

export default {
  data: () => ({
    form: { title: '', place: '', format: '双打', max_num: 4, open_time: '', close_time: '', registration_deadline: '',
      staff_user_id: null, level: '', fee: '', description: '', rules: '' },
    formats: ['单打', '双打', '自由练球'], staff: [], search: '', busy: false
  }),
  created() { this.loadStaff(); },
  methods: {
    async loadStaff() {
      const body = new URLSearchParams({ token: Cookies.get('admin_token'), name: this.search });
      try {
        const { data } = await this.$http.post('/member/queryStaffMembers', body);
        if (data.status < 0) return this.$clear();
        this.staff = data.data;
      } catch { layer.msg('无法加载组织者'); }
    },
    async save() {
      const form = this.form;
      if (!form.title.trim() || !form.place.trim() || !form.staff_user_id || !form.open_time || form.open_time >= form.close_time || (form.registration_deadline && form.registration_deadline > form.open_time)) {
        layer.msg('请填写球局名称、场地、组织者和有效的起止时间');
        return;
      }
      this.busy = true;
      const body = new URLSearchParams({
        ...form, token: Cookies.get('admin_token'),
        date: form.open_time.slice(0, 10), time_range: form.open_time.slice(11) + ' – ' + form.close_time.slice(11)
      });
      try {
        const { data } = await this.$http.post('/action/create', body);
        if (data.status === -2) return this.$clear();
        if (data.status !== 1) return layer.msg('组织者账号不可用');
        layer.msg('草稿已保存');
        await this.$router.push('/main/action');
      } catch (error) { layer.msg(error.response?.data?.detail || '保存失败，请重试'); }
      finally { this.busy = false; }
    }
  }
};
</script>

<style scoped>
.match-form { max-width: 660px; margin: 24px auto; padding: clamp(16px, 4vw, 32px); background: #fff; border: 1px solid #d9e3d7; border-radius: 12px; }
.match-form h1 { font-size: 24px; margin-bottom: 24px; }
.match-form input[type="datetime-local"] { max-width: 100%; min-height: 36px; border: 1px solid #cad8c8; border-radius: 4px; padding: 4px 8px; }
</style>

<template>
  <van-nav-bar title="扫码签到" left-text="返回" left-arrow fixed placeholder @click-left="$router.push('/staff')" />
  <main class="auth-card">
    <h1>签到</h1>
    <van-button type="primary" block @click="scanning = true">打开摄像头</van-button>
    <van-form @submit="lookup(code)">
      <van-field v-model.trim="code" label="签到码" placeholder="扫描或粘贴签到码" maxlength="36" />
      <van-button block native-type="submit" :loading="busy">查询签到码</van-button>
    </van-form>
    <p v-if="message" role="status">{{ message }}</p>
    <van-cell-group v-if="record" inset>
      <van-cell title="球局">{{ record.act_inf.title }}</van-cell>
      <van-cell title="场地">{{ record.act_inf.place }}</van-cell>
      <van-cell title="姓名">{{ record.mem_inf.name }}</van-cell>
      <van-cell title="会员编号">{{ record.mem_inf.student_id }}</van-cell>
      <van-button v-if="status === 5" type="primary" block :loading="busy" @click="confirm">确认签到</van-button>
    </van-cell-group>
  </main>
  <QrScanner v-if="scanning" @decode="lookup" @close="scanning = false" />
</template>

<script>
import Cookies from 'js-cookie';
import QrScanner from '@/components/QrScanner.vue';

export default {
  components: { QrScanner },
  data: () => ({ scanning: false, code: '', checkedCode: '', busy: false, message: '', record: null, status: 0 }),
  created() { this.$staffVerify(); },
  methods: {
    async lookup(value) {
      if (this.busy) return;
      this.scanning = false;
      this.record = null;
      this.status = 0;
      this.code = String(value || '').trim();
      if (!this.code) {
        this.message = '请扫描球局签到码或输入签到码。';
        return;
      }
      this.busy = true;
      this.message = '';
      this.checkedCode = this.code;
      try {
        const body = new URLSearchParams({ token: Cookies.get('token'), sign_code: this.checkedCode });
        const { data } = await this.$http.post('/staff/querySign', body);
        if (data.status < 0) return this.$staffVerify();
        this.status = data.status;
        this.record = data.data;
        this.message = { 0: '签到码无效', 1: '已签到', 2: '此球局由其他组织者负责', 3: '签到尚未开始', 4: '球局已结束' }[data.status] || '';
      } catch { this.message = '暂时无法查询，请重试。'; }
      finally { this.busy = false; }
    },
    async confirm() {
      if (this.status !== 5 || this.busy) return;
      this.busy = true;
      try {
        const body = new URLSearchParams({ token: Cookies.get('token'), sign_code: this.checkedCode });
        const { data } = await this.$http.post('/staff/finishSign', body);
        if (data.status === 5 || data.status === 1) {
          this.status = 1;
          this.message = data.status === 5 ? '签到成功' : '该会员已经签到';
        } else {
          this.status = data.status;
          this.record = null;
          this.message = '签到状态已变更，请重新查询。';
        }
      } catch { this.message = '签到失败，请重试。'; }
      finally { this.busy = false; }
    }
  }
};
</script>

<template>
  <main class="match-board">
    <header class="match-heading">
      <h1>网球球局</h1>
      <van-button size="small" plain :loading="loading" @click="load">刷新</van-button>
    </header>
    <van-empty v-if="!loading && !matches.length" description="暂无开放报名的球局" />
    <section v-else class="match-grid" aria-label="开放报名的球局">
      <article v-for="match in matches" :key="match.id" class="match">
        <header>
          <span>{{ match.format || '网球' }}</span>
          <h2>{{ match.title }}</h2>
          <p>{{ match.date }} · {{ match.time_range }}</p>
        </header>
        <dl>
          <dt>场地</dt><dd>{{ match.place }}</dd>
          <dt v-if="match.registration_deadline">报名截止</dt><dd v-if="match.registration_deadline">{{ match.registration_deadline.replace("T", " ").slice(0, 16) }}</dd>
          <dt>报名</dt><dd>{{ match.attending }} / {{ match.max_num }} 人 · 候补 {{ match.waiting }} 人</dd>
          <dt v-if="match.organizer">组织者</dt><dd v-if="match.organizer">{{ match.organizer }}</dd>
          <dt v-if="match.level">参考水平</dt><dd v-if="match.level">{{ match.level }}</dd>
          <dt v-if="match.fee">费用</dt><dd v-if="match.fee">{{ match.fee }}</dd>
        </dl>
        <p v-if="match.description">{{ match.description }}</p>
        <p class="rules">{{ match.rules || '报名开放期间可取消，空位按候补顺序补位。' }}</p>
        <van-button block type="primary" :disabled="busy" @click="submit(match, match.attending >= match.max_num)">
          {{ match.attending >= match.max_num ? '加入候补' : '报名球局' }}
        </van-button>
      </article>
    </section>
  </main>
</template>

<script>
import Cookies from 'js-cookie';
import { showConfirmDialog, showFailToast, showSuccessToast } from 'vant';

export default {
  data: () => ({ matches: [], loading: false, busy: false }),
  created() { this.$memberVerify(); this.load(); },
  methods: {
    async load() {
      this.loading = true;
      try {
        const { data } = await this.$http.post('/action/queryAction?token=' + Cookies.get('token'));
        if (data.status === 1) this.matches = data.data;
      } catch { showFailToast('加载球局失败，请重试'); }
      finally { this.loading = false; }
    },
    async submit(match, wait) {
      if (this.busy) return;
      this.busy = true;
      try {
        const body = new URLSearchParams({ token: Cookies.get('token'), action_id: match.id });
        if (!wait) {
          const { data } = await this.$http.post('/action/attendAction', body);
          if (data.status === 3) return showSuccessToast('报名成功，请在出场记录中查看');
          if (data.status !== 2) return showFailToast(data.status === 1 ? '你已报名或候补' : '当前无法报名');
          try {
            await showConfirmDialog({ title: '球局已满', message: '有人取消时，空位将按加入顺序补给候补会员。', confirmButtonText: '加入候补' });
          } catch { return; }
        }
        const { data } = await this.$http.post('/waiting/waitCreate', body);
        if (data.status === 3) showSuccessToast('已加入候补');
        else showFailToast({ 1: '有空位了，请报名', 2: '你已报名或候补' }[data.status] || '当前无法候补');
      } catch { showFailToast('提交失败，请重试'); }
      finally { await this.load(); this.busy = false; }
    }
  }
};
</script>

<style scoped>
.match-board { max-width: 1160px; margin: 0 auto; padding: 16px 16px 80px; }
.match-heading { display: flex; align-items: center; justify-content: space-between; }
.match-heading h1 { font-size: 26px; }
.match-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 300px), 1fr)); gap: 14px; }
.match { background: white; border: 1px solid #d9e3d7; border-radius: 14px; overflow: hidden; padding: 16px; }
.match header { color: white; background: #163d2c; margin: -16px -16px 16px; padding: 18px; }
.match header span { color: #dcf478; font-size: 14px; }
.match h2 { font-size: 22px; margin: 8px 0; overflow-wrap: anywhere; }
.match header p { margin: 0; color: #e2ebdf; }
.match dl { display: grid; grid-template-columns: max-content minmax(0, 1fr); gap: 8px 16px; }
.match dt, .rules { color: #4c6355; }
.match dd { margin: 0; overflow-wrap: anywhere; }
.match p { line-height: 1.5; overflow-wrap: anywhere; }
</style>

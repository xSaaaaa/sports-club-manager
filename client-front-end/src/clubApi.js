import Cookies from 'js-cookie';

export async function clubApi(path, { method = 'GET', body, key, query, signal } = {}) {
  const params = new URLSearchParams();
  for (const [name, value] of Object.entries(query || {})) {
    if (value !== '' && value !== null && value !== undefined) params.set(name, value);
  }
  const headers = { 'Content-Type': 'application/json' };
  const token = Cookies.get('token');
  if (token) headers['X-Club-Token'] = token;
  if (key) headers['Idempotency-Key'] = key;
  const response = await fetch('/api/club' + path + (params.size ? '?' + params : ''), {
    method, headers, signal, body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await response.json();
  if (!response.ok) {
    throw Object.assign(new Error(data.detail || '操作失败，请稍后重试'), { status: response.status });
  }
  return data;
}

export function requestKey() {
  if (typeof crypto.randomUUID === 'function') return crypto.randomUUID();
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 15) | 64;
  bytes[8] = (bytes[8] & 63) | 128;
  const hex = Array.from(bytes, b => b.toString(16).padStart(2, '0')).join('');
  return [hex.slice(0, 8), hex.slice(8, 12), hex.slice(12, 16), hex.slice(16, 20), hex.slice(20)].join('-');
}

export function eventReturn(value) {
  return typeof value === 'string' && /^\/main\/events\/\d+$/.test(value) ? value : '';
}

export function sessionCookie(token) {
  Cookies.set('token', token, { sameSite: 'strict', secure: location.protocol === 'https:' });
}

export const formats = ['单打', '双打', '对拉', '训练', '其他'];
export const statuses = { open: '招募中', closed: '报名已关闭', playing: '进行中', ended: '已结束', canceled: '已取消' };
export const levels = Array.from({ length: 13 }, (_, index) => 1 + index / 2);
export const districts = ['天宁区', '钟楼区', '新北区', '武进区', '金坛区', '溧阳市', '常州经开区'];
export const money = cents => (cents / 100).toLocaleString('zh-CN', { maximumFractionDigits: 2 });
export const when = value => value ? new Intl.DateTimeFormat('zh-CN', {
  timeZone: 'Asia/Shanghai', month: 'numeric', day: 'numeric', weekday: 'short', hour: '2-digit',
  minute: '2-digit', hourCycle: 'h23',
}).format(new Date(value)) : '时间待确认';

export function shanghaiLocal(date = new Date()) {
  return new Date(date.getTime() + 8 * 3600000).toISOString().slice(0, 16);
}

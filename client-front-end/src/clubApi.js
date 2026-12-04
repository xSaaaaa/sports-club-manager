export async function clubApi(path, { method = 'GET', body, key, query, signal, activity = true } = {}) {
  const params = new URLSearchParams();
  for (const [name, value] of Object.entries(query || {})) {
    if (value !== '' && value !== null && value !== undefined) params.set(name, value);
  }
  const headers = { 'Content-Type': 'application/json', 'X-Club-Request': '1' };
  if (activity) headers['X-Club-Activity'] = '1';
  if (key) headers['Idempotency-Key'] = key;
  const controller = new AbortController();
  const timeout = signal ? undefined : setTimeout(() => controller.abort(), 15000);
  let response;
  try {
    response = await fetch('/api/club' + path + (params.toString() ? '?' + params : ''), {
      method, headers, signal: signal || controller.signal, body: body === undefined ? undefined : JSON.stringify(body),
    });
  } finally {
    clearTimeout(timeout);
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = typeof data.detail === 'string' ? data.detail : data.detail?.message;
    const message = response.status >= 500 ? '服务暂时不可用，请稍后重试。'
      : detail || (response.status === 429 ? '尝试次数过多，请稍后重试。' : '操作失败，请稍后重试。');
    throw Object.assign(new Error(message), {
      status: response.status, errors: data.detail?.errors, fields: data.fields,
    });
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

export function memberReturn(value) {
  if (typeof value !== 'string') return '';
  return /^\/main(?:\/(?:events(?:\/\d+(?:\/edit)?)?|venues(?:\/\d+)?|create|mine(?:\/(?:profile|account))?|notifications))?$/.test(value)
    ? value : '';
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

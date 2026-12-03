import Cookies from 'js-cookie';

export async function clubApi(path, { method = 'GET', body } = {}) {
  const response = await fetch('/admin/api/club' + path, {
    method,
    headers: { 'X-Club-Token': Cookies.get('admin_token') || '', 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.detail || '操作失败，请稍后重试');
  return data;
}

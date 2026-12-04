export async function clubApi(path, { method = 'GET', body } = {}) {
  const response = await fetch('/admin/api/club' + path, {
    method,
    headers: { 'X-Club-Request': '1', 'X-Club-Activity': '1', 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(response.status >= 500 ? '服务暂时不可用，请稍后重试' : data.detail || '操作失败，请稍后重试');
  return data;
}

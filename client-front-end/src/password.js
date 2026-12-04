export const passwordHint = '至少 8 个字符，包含大写和小写英文字母。';

export function passwordError(value) {
  const length = Array.from(value).length;
  if (length < 8) return '密码至少需要 8 个字符';
  if (length > 128) return '密码最多允许 128 个字符';
  if (!/[A-Z]/.test(value)) return '密码需要包含大写英文字母';
  if (!/[a-z]/.test(value)) return '密码需要包含小写英文字母';
  return '';
}

import { onMounted, ref } from 'vue';
import { api } from './api';

export const post = (path, body = {}) => api(path, { method: 'POST', body });
export function usePage(load) {
  const busy = ref(false),
    error = ref(''),
    notice = ref('');
  async function run(fn, message = '', refresh = true) {
    if (busy.value) return;
    busy.value = true;
    error.value = '';
    notice.value = '';
    try {
      const result = await fn();
      if (refresh) await load();
      notice.value = message;
      return result;
    } catch (e) {
      error.value = e.message;
    } finally {
      busy.value = false;
    }
  }
  onMounted(() => run(load, '', false));
  return { busy, error, notice, run };
}
export function saveBlob(data, name, type) {
  const url = URL.createObjectURL(new Blob([data], { type }));
  const link = document.createElement('a');
  link.href = url;
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
export async function sendFile(file, fields = {}) {
  if (!file) return;
  if (file.size > 20 * 1024 * 1024) throw Error('单个附件上限为 20 MB');
  const base64 = await new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result.split(',')[1]);
    reader.onerror = () => reject(Error('文件读取失败'));
    reader.readAsDataURL(file);
  });
  return post('/files', { name: file.name, base64, ...fields });
}
export const roleNames = {
  user: '申报用户',
  consultant: '咨询师',
  admin: '管理员',
  auditor: '审计员',
  content: '内容运营',
};

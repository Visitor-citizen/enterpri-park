import { DEMO } from './demo/config.js';

export async function api(path, options = {}) {
  // GitHub Pages 静态演示：不请求后端，改由内置快照响应（见 src/demo/mock.js）
  if (DEMO) {
    const { mockApi } = await import('./demo/mock.js');
    return mockApi(path, options);
  }
  const headers = new Headers(options.headers);
  let body = options.body;
  if (
    body != null &&
    typeof body === 'object' &&
    !(body instanceof FormData) &&
    !(body instanceof Blob) &&
    !(body instanceof URLSearchParams)
  ) {
    headers.set('Content-Type', 'application/json');
    body = JSON.stringify(body);
  }
  const response = await fetch('/api' + path, { ...options, headers, body, credentials: 'same-origin' });
  const contentType = response.headers.get('content-type') || '';
  const data =
    response.status === 204
      ? null
      : contentType.includes('json')
        ? await response.json()
        : await response.text();
  if (!response.ok) {
    const detail = data?.detail;
    const message = Array.isArray(detail) ? detail.map((item) => item.msg).join('，') : detail;
    const error = new Error(message || '请求未成功，请稍后重试');
    error.status = response.status;
    throw error;
  }
  return data;
}

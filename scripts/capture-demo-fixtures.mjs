#!/usr/bin/env node
/**
 * 采集 GitHub Pages 静态演示所需的只读样例数据。
 *
 * GitHub Pages 只能托管静态文件，无法运行 FastAPI / PostgreSQL / Redis，
 * 因此在线演示由前端内置的 mock 接口（app/frontend/src/demo/mock.js）返回
 * 从这里采集的真实接口快照。演示库更新后可重新运行本脚本刷新快照。
 *
 * 用法（在仓库根目录，确保本机站点正在运行）：
 *   PowerShell:
 *     $env:DEMO_PASSWORD = (Select-String -Path app\backend\.env -Pattern '^DEMO_PASSWORD=').Line.Split('=')[1]
 *     node scripts/capture-demo-fixtures.mjs
 *   Bash:
 *     DEMO_PASSWORD=... node scripts/capture-demo-fixtures.mjs
 *
 * 可选环境变量：BASE（默认 http://127.0.0.1:8081）、OUT（默认 app/frontend/src/demo/fixtures.json）
 */

import { writeFile, mkdir } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const BASE = (process.env.BASE || 'http://127.0.0.1:8081').replace(/\/+$/, '');
const PASSWORD = process.env.DEMO_PASSWORD || '';
const ACCOUNTS = ['admin', 'user', 'consultant', 'content', 'auditor'];
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const OUT = process.env.OUT
  ? path.resolve(process.env.OUT)
  : path.join(ROOT, 'app', 'frontend', 'src', 'demo', 'fixtures.json');

if (!PASSWORD) {
  console.error('缺少 DEMO_PASSWORD 环境变量（取自本机 app/backend/.env）。');
  process.exit(1);
}

const ROLE_PATHS = {
  user: [
    '/auth/me',
    '/inbox',
    '/projects',
    '/projects?recommended=false&ignored=false',
    '/projects?recommended=false&ignored=true',
    '/projects?recommended=true&ignored=false',
    '/projects?recommended=true&ignored=true',
    '/consultants',
    '/achievements',
    '/consultations',
    '/agent',
    '/chats',
    '/members',
    '/files',
  ],
  consultant: [
    '/auth/me',
    '/inbox',
    '/achievements',
    '/consultations',
    '/agent',
    '/chats',
    '/members',
    '/files',
  ],
  admin: [
    '/auth/me',
    '/inbox',
    '/admin/dashboard',
    '/admin/accounts',
    '/admin/projects',
    '/admin/policies',
    '/admin/logs',
    '/admin/knowledge',
    '/admin/monitor',
    '/admin/health',
    '/admin/models',
    '/admin/configs/recommendRules',
    '/admin/configs/agentConfig',
    '/admin/configs/systemConfig',
    '/admin/configs/monitorRules',
  ],
  content: [
    '/auth/me',
    '/inbox',
    '/admin/policies',
    '/admin/logs',
    '/admin/knowledge',
    '/admin/configs/agentConfig',
  ],
  auditor: [
    '/auth/me',
    '/inbox',
    '/admin/dashboard',
    '/admin/monitor',
    '/admin/logs',
    '/admin/knowledge',
    '/admin/health',
    '/admin/configs/monitorRules',
  ],
};

/** 清除附件列表：GitHub Pages 上没有 /api/files/{id} 下载接口，避免演示中出现死链接。 */
function stripAttachments(value) {
  if (Array.isArray(value)) return value.map(stripAttachments);
  if (value && typeof value === 'object') {
    const output = {};
    for (const [key, item] of Object.entries(value)) {
      output[key] = key === 'files' && Array.isArray(item) ? [] : stripAttachments(item);
    }
    return output;
  }
  return value;
}

async function login(username) {
  const response = await fetch(`${BASE}/api/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password: PASSWORD }),
  });
  if (!response.ok) {
    throw new Error(`演示账号 ${username} 登录失败：HTTP ${response.status} ${await response.text()}`);
  }
  const cookies =
    typeof response.headers.getSetCookie === 'function'
      ? response.headers.getSetCookie()
      : [response.headers.get('set-cookie') || ''];
  const cookie = cookies
    .map((item) => item.split(';')[0].trim())
    .filter(Boolean)
    .join('; ');
  if (!cookie) throw new Error(`演示账号 ${username} 未收到会话 Cookie`);
  return cookie;
}

async function request(cookie, url, init = {}) {
  const headers = { ...(init.headers || {}) };
  if (cookie) headers.Cookie = cookie;
  const response = await fetch(`${BASE}/api${url}`, { ...init, headers });
  const text = await response.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = text;
  }
  return { ok: response.ok, status: response.status, data };
}

function errorEntry(result) {
  const detail =
    result.data && typeof result.data === 'object' && 'detail' in result.data
      ? result.data.detail
      : result.data || `HTTP ${result.status}`;
  return {
    __error: {
      status: result.status,
      detail: typeof detail === 'string' ? detail : JSON.stringify(detail),
    },
  };
}

async function captureRole(username) {
  const cookie = await login(username);
  const entries = {};
  const get = async (url) => {
    const result = await request(cookie, url);
    entries[url] = result.ok ? stripAttachments(result.data) : errorEntry(result);
    if (!result.ok) console.warn(`  ! ${username} ${url} → HTTP ${result.status}`);
    return result.ok ? result.data : null;
  };
  for (const url of ROLE_PATHS[username]) await get(url);

  const ids = (list) => (Array.isArray(list) ? list.map((item) => item?.id).filter(Boolean) : []);
  if (username === 'user') {
    for (const id of ids(entries['/projects'] && !entries['/projects'].__error ? entries['/projects'] : [])) {
      await get(`/assist/${id}`);
    }
  }
  for (const id of ids(entries['/consultations'] && !entries['/consultations'].__error ? entries['/consultations'] : [])) {
    await get(`/consultations/${id}`);
  }
  for (const id of ids(entries['/agent'] && !entries['/agent'].__error ? entries['/agent'] : [])) {
    await get(`/agent/${id}`);
  }
  for (const id of ids(entries['/chats'] && !entries['/chats'].__error ? entries['/chats'] : [])) {
    await get(`/chats/${id}`);
  }
  if (username === 'admin' || username === 'auditor') {
    const scan = await request(cookie, '/admin/monitor', { method: 'POST' });
    entries['POST /admin/monitor'] = scan.ok ? stripAttachments(scan.data) : errorEntry(scan);
  }
  if (username === 'admin') {
    const rules = entries['/admin/configs/recommendRules'];
    if (rules && !rules.__error) {
      const preview = await request(cookie, '/admin/rules/preview', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(rules),
      });
      entries['POST /admin/rules/preview'] = preview.ok
        ? stripAttachments(preview.data)
        : errorEntry(preview);
    }
  }
  return entries;
}

async function main() {
  console.log(`采集地址：${BASE}`);
  const common = {};
  for (const url of ['/portal', '/auth/options']) {
    const result = await request('', url);
    if (!result.ok) throw new Error(`公共接口 ${url} 失败：HTTP ${result.status}`);
    common[url] = stripAttachments(result.data);
  }

  const roles = {};
  for (const account of ACCOUNTS) {
    console.log(`· 采集角色 ${account}`);
    roles[account] = await captureRole(account);
  }

  const output = {
    meta: {
      capturedAt: new Date().toISOString(),
      source: BASE,
      accounts: ACCOUNTS,
      note: '由 scripts/capture-demo-fixtures.mjs 从本机真实部署采集的只读接口快照，用于 GitHub Pages 静态演示；写操作在演示中被前端 mock 拒绝。',
    },
    common,
    roles,
  };
  await mkdir(path.dirname(OUT), { recursive: true });
  await writeFile(OUT, `${JSON.stringify(output, null, 2)}\n`, 'utf8');
  const size = Buffer.byteLength(JSON.stringify(output));
  const count = ACCOUNTS.reduce((sum, account) => sum + Object.keys(roles[account]).length, 0);
  console.log(`已写入 ${OUT}（${count} 条角色快照，约 ${(size / 1024).toFixed(0)} KB）`);
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});

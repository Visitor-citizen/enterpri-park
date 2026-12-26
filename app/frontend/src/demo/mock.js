/**
 * GitHub Pages 静态演示用的接口替身。
 *
 * GitHub Pages 只能托管静态文件，不能运行 FastAPI / PostgreSQL / Redis。
 * 启用 VITE_DEMO_MODE=true 时，api.js 不再请求 /api/，而是由本模块返回
 * fixtures.json 中的只读接口快照（由 scripts/capture-demo-fixtures.mjs 从本机真实部署采集）。
 *
 * 支持：门户浏览、五个演示角色登录/退出、各角色页面的只读浏览；
 * 不支持：注册、短信验证码、任何写操作（统一返回 403 与明确提示）。
 */
import fixtures from './fixtures.json';
import { demoAccounts } from './config.js';

const SESSION_KEY = 'enterprise.demo.account';
const READ_ONLY_MESSAGE = 'GitHub Pages 静态演示仅提供只读样例：该写操作已禁用，数据不会保存。';

function failure(status, detail) {
  const error = new Error(detail);
  error.status = status;
  return error;
}

function readAccount() {
  try {
    return localStorage.getItem(SESSION_KEY) || '';
  } catch {
    return '';
  }
}

function writeAccount(account) {
  try {
    if (account) localStorage.setItem(SESSION_KEY, account);
    else localStorage.removeItem(SESSION_KEY);
  } catch {
    /* 隐私模式下 localStorage 不可用时退化为仅本次页面会话有效 */
  }
}

function currentUser() {
  const account = readAccount();
  return (fixtures.roles[account] && fixtures.roles[account]['/auth/me']) || null;
}

function parseBody(body) {
  if (body == null) return {};
  if (typeof body === 'string') {
    try {
      return JSON.parse(body);
    } catch {
      return {};
    }
  }
  return body;
}

/** 先按角色精确匹配完整路径（含查询串），再退回公共数据与去掉查询串的路径。 */
function resolveRead(account, path) {
  const pathname = path.split('?')[0];
  const scopes = [];
  if (account && fixtures.roles[account]) scopes.push(fixtures.roles[account]);
  scopes.push(fixtures.common);
  for (const scope of scopes) {
    if (Object.prototype.hasOwnProperty.call(scope, path)) return scope[path];
  }
  for (const scope of scopes) {
    if (Object.prototype.hasOwnProperty.call(scope, pathname)) return scope[pathname];
  }
  return undefined;
}

function unwrap(data, path) {
  if (data && data.__error) throw failure(data.__error.status, data.__error.detail);
  if (path.split('?')[0] === '/admin/health' && data) {
    return {
      ...structuredClone(data),
      环境: 'GitHub Pages 静态演示（只读快照，不连接数据库/Redis/RabbitMQ）',
    };
  }
  return structuredClone(data);
}

export async function mockApi(path, options = {}) {
  const method = (options.method || 'GET').toUpperCase();
  const pathname = path.split('?')[0];
  const body = parseBody(options.body);

  if (method === 'GET' || method === 'HEAD') {
    if (pathname === '/auth/me') {
      const user = currentUser();
      if (!user) throw failure(401, '请先登录');
      return structuredClone(user);
    }
    const account = readAccount();
    let data = resolveRead(account, path);
    if (data === undefined && pathname === '/auth/options') {
      data = { oauth: false, code: false, demoCodes: false };
    }
    if (data === undefined) throw failure(404, `演示快照中没有该接口：${path}`);
    return unwrap(data, path);
  }

  // ---- 登录 / 退出（演示环境不校验密码）----
  if (pathname === '/auth/login') {
    const username = String(body.username || '').trim();
    if (!demoAccounts.some((account) => account.username === username)) {
      throw failure(
        401,
        '演示环境仅支持账号：admin、user、consultant、content、auditor（任意密码可登录）',
      );
    }
    writeAccount(username);
    return structuredClone(fixtures.roles[username]['/auth/me']);
  }
  if (pathname === '/auth/logout') {
    writeAccount('');
    return { ok: true };
  }
  if (pathname === '/auth/register' || pathname.startsWith('/auth/code/')) {
    throw failure(403, 'GitHub Pages 静态演示不支持注册或短信验证码登录。');
  }

  // ---- 两个只读性质的“扫描”操作，返回采集到的快照 ----
  if (pathname === '/admin/monitor' && method === 'POST') {
    const account = readAccount();
    const data = fixtures.roles[account] && fixtures.roles[account]['POST /admin/monitor'];
    if (data) return unwrap(data, pathname);
  }
  if (pathname === '/admin/rules/preview' && method === 'POST') {
    const account = readAccount();
    const data = fixtures.roles[account] && fixtures.roles[account]['POST /admin/rules/preview'];
    if (data) return unwrap(data, pathname);
  }

  throw failure(403, READ_ONLY_MESSAGE);
}

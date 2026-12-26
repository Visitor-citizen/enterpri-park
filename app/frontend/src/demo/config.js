/**
 * GitHub Pages 静态演示开关与演示账号。
 *
 * 仅当构建时设置 VITE_DEMO_MODE=true 才会启用；本机部署与服务器部署均为默认关闭，
 * 前端仍然请求真实的 /api/ 后端。
 */
export const DEMO = import.meta.env.VITE_DEMO_MODE === 'true';

export const demoAccounts = [
  { username: 'admin', label: '平台管理员' },
  { username: 'user', label: '申报用户' },
  { username: 'consultant', label: '咨询师' },
  { username: 'content', label: '内容运营' },
  { username: 'auditor', label: '审计员' },
];

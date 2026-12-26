import { createRouter, createWebHistory } from 'vue-router';
import { ref } from 'vue';
import { api } from './api';
import Portal from './Portal.vue';
import Auth from './Auth.vue';
import Projects from './Projects.vue';
import Account from './Account.vue';
import Assist from './Assist.vue';
import Consult from './Consult.vue';
import Messages from './Messages.vue';
import Admin from './Admin.vue';
import Home from './Home.vue';

export const actor = ref(null);
export const homeFor = (u) =>
  ({
    user: '/user/home',
    consultant: u.profile?.verified ? '/consultant/home' : '/consultant/profile',
    content: '/admin/policies',
    auditor: '/admin/dashboard',
    admin: '/admin/dashboard',
  })[u.role] || '/portal';

const pages = [
  ['user/home', '工作台', Home],
  ['user/projects', '项目库', Projects],
  ['user/recommendations', '智能推荐', Projects],
  ['user/profile', '用户画像', Account],
  ['user/achievements', '成果库', Account],
  ['user/assist/:projectId', '申报辅助', Assist],
  ['user/agent', '智能问答', Messages],
  ['user/consult', '项目咨询', Consult],
  ['user/workspace/:id', '项目协作', Consult],
  ['user/chat', '聊天群聊', Messages],
  ['user/notifications', '消息中心', Home],
  ['consultant/home', '顾问工作台', Home],
  ['consultant/console', '项目承接台', Consult],
  ['consultant/assist', '材料辅导', Consult],
  ['consultant/agent', '顾问问答', Messages],
  ['consultant/chat', '聊天群聊', Messages],
  ['consultant/profile', '顾问资料', Account],
  ['consultant/workspace/:id', '项目协作', Consult],
  ['admin/dashboard', '数据看板', Admin, ['admin', 'auditor']],
  ['admin/users', '用户管理', Admin],
  ['admin/consultants', '咨询师管理', Admin],
  ['admin/projects', '项目数据', Admin],
  ['admin/policies', '政策公告', Admin, ['admin', 'content']],
  ['admin/recommend-rules', '推荐规则', Admin],
  ['admin/agent-config', '智能体配置', Admin, ['admin', 'content']],
  ['admin/monitor', '监测核验', Admin, ['admin', 'auditor']],
  ['admin/admins', '管理员管理', Admin],
  ['admin/system', '系统设置', Admin],
  ['admin/logs', '日志管理', Admin, ['admin', 'content', 'auditor']],
];
export const navFor = (role) =>
  pages.filter(
    ([path, , , roles]) => !path.includes(':') && (roles || [path.split('/')[0]]).includes(role),
  );
export const portalLinks = [
  ['首页', '/portal'],
  ['平台能力', '/portal/capabilities'],
  ['服务流程', '/portal/process'],
  ['政策资讯', '/portal/policies'],
  ['帮助中心', '/portal/help'],
];
const routes = [
  { path: '/', redirect: '/portal' },
  ...portalLinks.map(([title, path]) => ({ path, component: Portal, meta: { title } })),
  ...['/login', '/register', '/kimi-login'].map((path) => ({ path, component: Auth })),
  { path: '/auth/role-redirect', component: Home, meta: { redirectHome: true } },
  ...pages.map(([path, title, component, roles]) => ({
    path: '/' + path,
    component,
    meta: { title, roles: roles || [path.split('/')[0]] },
  })),
  { path: '/:pathMatch(.*)*', component: Portal, meta: { notFound: true, title: '页面不存在' } },
];
const router = createRouter({
  // 使用构建时的 base（GitHub Pages 部署在 /enterpri-park/ 下，本机部署为 /）
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
  scrollBehavior: () => ({ top: 0 }),
});
router.beforeEach(async (to) => {
  if (!actor.value || to.meta.roles || to.meta.redirectHome) {
    try {
      actor.value = await api('/auth/me');
    } catch (error) {
      if (error.status === 401) actor.value = null;
      else if (to.meta.roles || to.meta.redirectHome) throw error;
    }
  }
  if (to.meta.roles || to.meta.redirectHome) {
    if (!actor.value) return { path: '/login', query: { next: to.fullPath } };
    if (to.meta.redirectHome || !to.meta.roles?.includes(actor.value.role)) return homeFor(actor.value);
  }
  document.title = (to.meta.title || '账号服务') + ' · 校企服务平台';
});
export default router;

import { defineConfig } from 'vite';
import vue from '@vitejs/plugin-vue';

export default defineConfig({
  // 本机/服务器部署时 base 为 '/'；GitHub Pages 构建时由工作流注入 VITE_BASE=/enterpri-park/
  base: process.env.VITE_BASE || '/',
  plugins: [vue()],
});

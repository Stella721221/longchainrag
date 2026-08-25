import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: "http://localhost:8000",
        changeOrigin: true,
        // 防止长耗时请求（LLM 生成）被开发代理提前掐断
        timeout: 300000,
        proxyTimeout: 300000,
      },
    },
  },
  build: {
    rollupOptions: {
      output: {
        // vendor 拆包：稳定依赖单独缓存，业务代码变更不影响 vendor 缓存
        manualChunks: {
          react: ["react", "react-dom", "react-router-dom", "zustand"],
          antd: ["antd", "@ant-design/icons"],
          markdown: ["react-markdown", "remark-gfm"],
        },
      },
    },
  },
});

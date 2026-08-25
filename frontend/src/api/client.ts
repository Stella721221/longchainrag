import axios from "axios";
import { extractApiDetail } from "../shared/errorMessage";
import { useAuth } from "../stores/auth";

const client = axios.create({
  baseURL: "/api",
  // 网络不稳时后端有 60s 超时 + 重试，客户端放宽到 120s 避免提前中断
  timeout: 120000,
});

client.interceptors.request.use((config) => {
  const token = useAuth.getState().token;
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

client.interceptors.response.use(
  (resp) => resp,
  (error) => {
    if (error.response?.status === 401) {
      useAuth.getState().logout();
      if (!window.location.pathname.startsWith("/login")) {
        window.location.href = "/login";
      }
    }
    return Promise.reject(error);
  },
);

export function apiErrorMessage(error: unknown, fallback = "请求失败"): string {
  // 提取逻辑在 shared/errorMessage.ts（纯函数，可单测）
  return extractApiDetail(error, fallback);
}

export default client;

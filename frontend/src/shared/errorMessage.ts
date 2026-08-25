/**
 * 从任意错误对象中提取用户可读的错误文案（结构判断，不依赖 axios 类型）。
 * 从 api/client.ts 抽出，便于单元测试。
 */

interface ErrorLike {
  response?: { data?: { detail?: unknown } };
  code?: string;
  message?: string;
}

export function extractApiDetail(error: unknown, fallback = "请求失败"): string {
  if (error && typeof error === "object") {
    const e = error as ErrorLike;
    const detail = e.response?.data?.detail;
    if (typeof detail === "string" && detail) return detail;
    if (e.code === "ERR_NETWORK") return "网络异常，请确认后端服务已启动";
    if (typeof e.message === "string" && e.message) {
      if (/timed?\s*out|timeout/i.test(e.message)) {
        return "模型响应超时，请稍后重试";
      }
      return e.message;
    }
  }
  return fallback;
}

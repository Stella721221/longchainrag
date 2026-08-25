import { parseSSEBlock } from "../shared/sseParser";
import { useAuth } from "../stores/auth";
import type { SSEEventHandlers } from "../types";

/**
 * 手写 SSE 解析：EventSource 不支持 POST 请求体，
 * 这里用 fetch + ReadableStream 逐块解析 text/event-stream。
 */
export async function streamChat(
  body: { conversation_id: number | null; message: string },
  handlers: SSEEventHandlers,
  signal?: AbortSignal,
): Promise<void> {
  const token = useAuth.getState().token;
  const res = await fetch("/api/chat/stream", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify(body),
    signal,
  });

  if (!res.ok) {
    let detail = `请求失败 (${res.status})`;
    try {
      const data = await res.json();
      if (typeof data.detail === "string" && data.detail) detail = data.detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
  if (!res.body) throw new Error("当前浏览器不支持流式响应");

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    let idx: number;
    while ((idx = buffer.indexOf("\n\n")) >= 0) {
      const block = buffer.slice(0, idx);
      buffer = buffer.slice(idx + 2);

      const parsed = parseSSEBlock(block);
      if (!parsed) continue;
      const { event, data } = parsed;

      if (event === "meta") handlers.onMeta?.(data as never);
      else if (event === "delta") handlers.onDelta?.((data as { text: string }).text);
      else if (event === "citations") handlers.onCitations?.(data as never);
      else if (event === "done") handlers.onDone?.(data as never);
      else if (event === "error") handlers.onError?.((data as { detail: string }).detail);
    }
  }
}

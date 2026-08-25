/**
 * SSE（Server-Sent Events）单个事件块的纯解析函数。
 * 从 api/sse.ts 抽出，便于单元测试。
 */

export interface ParsedSSEEvent {
  event: string;
  data: unknown;
}

/** 解析一个以空行分隔的 SSE 块（event: 行 + 若干 data: 行），非法块返回 null */
export function parseSSEBlock(block: string): ParsedSSEEvent | null {
  let event = "message";
  const dataLines: string[] = [];
  for (const rawLine of block.split("\n")) {
    const line = rawLine.replace(/\r$/, "");
    if (line.startsWith("event:")) {
      const name = line.slice(6).trim();
      // 事件名为空视为未指定，回退默认 message
      event = name || "message";
    } else if (line.startsWith("data:")) {
      dataLines.push(line.slice(5).trim());
    }
  }
  if (dataLines.length === 0) return null;
  let data: unknown;
  try {
    data = JSON.parse(dataLines.join("\n"));
  } catch {
    return null;
  }
  return { event, data };
}

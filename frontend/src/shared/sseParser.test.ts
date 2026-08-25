import { describe, expect, it } from "vitest";
import { parseSSEBlock } from "./sseParser";

describe("parseSSEBlock：SSE 事件块解析", () => {
  it("正常块能解析出 event 与 data", () => {
    const parsed = parseSSEBlock('event: delta\ndata: {"text":"你好"}');
    expect(parsed).toEqual({ event: "delta", data: { text: "你好" } });
  });

  it("没有 event 行时默认事件名为 message", () => {
    const parsed = parseSSEBlock('data: {"text":"hi"}');
    expect(parsed?.event).toBe("message");
  });

  it("多行 data 按换行拼接后再解析 JSON", () => {
    const parsed = parseSSEBlock(
      'event: citations\ndata: [{"index":1},\ndata: {"index":2}]',
    );
    expect(parsed?.data).toEqual([{ index: 1 }, { index: 2 }]);
  });

  it("Windows 换行符 \\r\\n 也能正常解析", () => {
    const parsed = parseSSEBlock('event: delta\r\ndata: {"text":"ok"}\r\n');
    expect(parsed).toEqual({ event: "delta", data: { text: "ok" } });
  });

  it("没有 data 行的块返回 null", () => {
    expect(parseSSEBlock("event: done")).toBeNull();
    expect(parseSSEBlock("")).toBeNull();
  });

  it("data 不是合法 JSON 时返回 null（防脏数据导致崩溃）", () => {
    expect(parseSSEBlock("data: 这不是json")).toBeNull();
  });

  it("event 名称为空时回退为 message", () => {
    const parsed = parseSSEBlock('event:   \ndata: {"a":1}');
    expect(parsed?.event).toBe("message");
  });
});

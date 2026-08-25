import { describe, expect, it } from "vitest";
import { extractApiDetail } from "./errorMessage";

describe("extractApiDetail：错误文案提取", () => {
  it("axios 风格错误带 detail 时返回 detail", () => {
    const err = { response: { data: { detail: "用户名已存在" } } };
    expect(extractApiDetail(err)).toBe("用户名已存在");
  });

  it("detail 为空字符串或非字符串时继续走后续逻辑", () => {
    expect(extractApiDetail({ response: { data: { detail: "" } } })).toBe("请求失败");
    expect(
      extractApiDetail({ response: { data: { detail: 123 } }, message: "有message" }),
    ).toBe("有message");
  });

  it("网络错误码 ERR_NETWORK 返回网络提示", () => {
    expect(extractApiDetail({ code: "ERR_NETWORK" })).toBe(
      "网络异常，请确认后端服务已启动",
    );
  });

  it("模型请求超时返回友好提示而非英文报错", () => {
    expect(
      extractApiDetail({
        message: "HTTPSConnectionPool: Read timed out. (read timeout=300)",
      }),
    ).toBe("模型响应超时，请稍后重试");
    expect(extractApiDetail({ message: "timeout of 120000ms exceeded" })).toBe(
      "模型响应超时，请稍后重试",
    );
  });

  it("detail 文案优先于超时提示", () => {
    expect(
      extractApiDetail({
        message: "Read timed out",
        response: { data: { detail: "用户名或密码错误" } },
      }),
    ).toBe("用户名或密码错误");
  });

  it("普通 Error 实例返回其 message", () => {
    expect(extractApiDetail(new Error("超时了"))).toBe("超时了");
  });

  it("无任何可提取信息时回退默认文案（可用自定义 fallback）", () => {
    expect(extractApiDetail(null)).toBe("请求失败");
    expect(extractApiDetail(undefined)).toBe("请求失败");
    expect(extractApiDetail("字符串错误")).toBe("请求失败");
    expect(extractApiDetail({}, "自定义回退")).toBe("自定义回退");
  });
});

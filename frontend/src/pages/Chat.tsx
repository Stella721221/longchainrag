import { SendOutlined, StopOutlined } from "@ant-design/icons";
import { App as AntApp, Button, Empty, Input, Space, Spin, Tag } from "antd";
import { useCallback, useEffect, useRef, useState } from "react";
import client, { apiErrorMessage } from "../api/client";
import { streamChat } from "../api/sse";
import ChatMessage from "../components/ChatMessage";
import ConversationSidebar from "../components/ConversationSidebar";
import type { Conversation, Message } from "../types";

const WELCOME_EXAMPLES = [
  "这个商品的保修期是多久？",
  "商品支持哪些支付方式？",
  "商品如何退换货？",
];

export default function Chat() {
  const { message } = AntApp.useApp();
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [currentId, setCurrentId] = useState<number | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [loadingConv, setLoadingConv] = useState(false);
  const [suggestions, setSuggestions] = useState<string[]>([]);

  const scrollRef = useRef<HTMLDivElement>(null);
  const abortRef = useRef<AbortController | null>(null);
  const textRef = useRef("");
  const rafRef = useRef(0);
  const asstIdRef = useRef<number | null>(null);
  const convIdRef = useRef<number | null>(null);
  const tempIdRef = useRef(0);

  const refreshConversations = useCallback(async () => {
    try {
      const { data } = await client.get<Conversation[]>("/conversations");
      setConversations(data);
    } catch {
      /* 静默失败 */
    }
  }, []);

  useEffect(() => {
    refreshConversations();
  }, [refreshConversations]);

  // 新消息/流式更新时滚动到底部
  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight });
  }, [messages]);

  const openConversation = async (id: number) => {
    if (streaming) return;
    setCurrentId(id);
    setLoadingConv(true);
    setSuggestions([]);
    try {
      const { data } = await client.get(`/conversations/${id}`);
      setMessages(data.messages ?? []);
    } catch (e) {
      message.error(apiErrorMessage(e));
    } finally {
      setLoadingConv(false);
    }
  };

  const newConversation = () => {
    if (streaming) return;
    setCurrentId(null);
    setMessages([]);
    setSuggestions([]);
  };

  const renameConversation = async (id: number, title: string) => {
    try {
      await client.patch(`/conversations/${id}`, { title });
      refreshConversations();
    } catch (e) {
      message.error(apiErrorMessage(e));
    }
  };

  const deleteConversation = async (id: number) => {
    try {
      await client.delete(`/conversations/${id}`);
      if (currentId === id) newConversation();
      refreshConversations();
    } catch (e) {
      message.error(apiErrorMessage(e));
    }
  };

  const flushStreamText = () => {
    rafRef.current = 0;
    const text = textRef.current;
    setMessages((ms) =>
      ms.map((m) => (m.id === asstIdRef.current ? { ...m, content: text } : m)),
    );
  };

  const finalize = (status: "done" | "error", errorText?: string) => {
    setStreaming(false);
    const text = textRef.current;
    setMessages((ms) =>
      ms.map((m) =>
        m.id === asstIdRef.current
          ? { ...m, content: text, status, error: errorText ?? null }
          : m,
      ),
    );
    asstIdRef.current = null;
    textRef.current = "";
    refreshConversations();
  };

  const loadSuggestions = async (convId: number) => {
    try {
      const { data } = await client.post("/chat/suggestions", {
        conversation_id: convId,
      });
      setSuggestions(data.suggestions ?? []);
    } catch {
      /* 静默失败 */
    }
  };

  const send = async (raw?: string) => {
    const content = (raw ?? input).trim();
    if (!content || streaming) return;
    setInput("");
    setStreaming(true);
    setSuggestions([]);
    convIdRef.current = currentId;

    const tempUser = --tempIdRef.current;
    const tempAsst = --tempIdRef.current;
    asstIdRef.current = tempAsst;
    textRef.current = "";

    const userMsg: Message = {
      id: tempUser,
      conversation_id: currentId ?? 0,
      role: "user",
      content,
      citations: null,
      status: "done",
      feedback: null,
      error: null,
      created_at: "",
    };
    const asstMsg: Message = {
      id: tempAsst,
      conversation_id: currentId ?? 0,
      role: "assistant",
      content: "",
      citations: null,
      status: "streaming",
      feedback: null,
      error: null,
      created_at: "",
    };
    setMessages((ms) => [...ms, userMsg, asstMsg]);

    const ctrl = new AbortController();
    abortRef.current = ctrl;

    try {
      await streamChat(
        { conversation_id: currentId, message: content },
        {
          onMeta: (meta) => {
            convIdRef.current = meta.conversation_id;
            setCurrentId((prev) => prev ?? meta.conversation_id);
            asstIdRef.current = meta.assistant_message_id;
            setMessages((ms) =>
              ms.map((m) =>
                m.id === tempUser
                  ? { ...m, id: meta.user_message_id, conversation_id: meta.conversation_id }
                  : m.id === tempAsst
                    ? { ...m, id: meta.assistant_message_id, conversation_id: meta.conversation_id }
                    : m,
              ),
            );
          },
          onDelta: (t) => {
            textRef.current += t;
            if (!rafRef.current) {
              rafRef.current = requestAnimationFrame(flushStreamText);
            }
          },
          onCitations: (c) => {
            setMessages((ms) =>
              ms.map((m) =>
                m.id === asstIdRef.current ? { ...m, citations: c } : m,
              ),
            );
          },
          onDone: async () => {
            finalize("done");
            const convId = convIdRef.current;
            if (convId != null) await loadSuggestions(convId);
          },
          onError: (detail) => {
            message.error(detail);
            finalize("error", detail);
          },
        },
        ctrl.signal,
      );
    } catch (e) {
      if ((e as Error).name === "AbortError") {
        // 用户主动停止：服务端已保留部分回答
        finalize("done");
      } else {
        const detail = apiErrorMessage(e);
        message.error(detail);
        finalize("error", detail);
      }
    }
  };

  const stop = () => {
    abortRef.current?.abort();
  };

  const onFeedback = async (msgId: number, v: 1 | -1) => {
    try {
      await client.post(`/chat/messages/${msgId}/feedback`, { feedback: v });
      setMessages((ms) =>
        ms.map((m) =>
          m.id === msgId ? { ...m, feedback: m.feedback === v ? 0 : v } : m,
        ),
      );
    } catch (e) {
      message.error(apiErrorMessage(e));
    }
  };

  return (
    <div style={{ display: "flex", height: "100%" }}>
      <ConversationSidebar
        conversations={conversations}
        currentId={currentId}
        onSelect={openConversation}
        onNew={newConversation}
        onRename={renameConversation}
        onDelete={deleteConversation}
      />

      <div style={{ flex: 1, display: "flex", flexDirection: "column", minWidth: 0 }}>
        <div className="chat-scroll" ref={scrollRef}>
          {loadingConv ? (
            <div style={{ display: "flex", justifyContent: "center", marginTop: 80 }}>
              <Spin />
            </div>
          ) : messages.length === 0 ? (
            <Empty style={{ marginTop: 120 }} description="向知识库提问吧，回答将标注引用来源">
              {!streaming && (
                <Space direction="vertical" align="center">
                  <div style={{ color: "#999", fontSize: 13 }}>试试这些问题：</div>
                  {WELCOME_EXAMPLES.map((q) => (
                    <Tag
                      key={q}
                      color="blue"
                      style={{ cursor: "pointer", padding: "4px 10px" }}
                      onClick={() => send(q)}
                    >
                      {q}
                    </Tag>
                  ))}
                </Space>
              )}
            </Empty>
          ) : (
            messages.map((m) => (
              <ChatMessage key={m.id} message={m} onFeedback={onFeedback} />
            ))
          )}
        </div>

        {suggestions.length > 0 && !streaming && (
          <div style={{ padding: "0 24px 8px", display: "flex", flexWrap: "wrap", gap: 8, alignItems: "center" }}>
            <span style={{ color: "#999", fontSize: 13 }}>猜你想问：</span>
            {suggestions.map((q) => (
              <Tag
                key={q}
                color="blue"
                style={{ cursor: "pointer" }}
                onClick={() => send(q)}
              >
                {q}
              </Tag>
            ))}
          </div>
        )}

        <div style={{ padding: "12px 24px 16px", borderTop: "1px solid #f0f0f0" }}>
          <Space.Compact style={{ width: "100%" }}>
            <Input.TextArea
              value={input}
              onChange={(e) => setInput(e.target.value)}
              autoSize={{ minRows: 1, maxRows: 4 }}
              placeholder="输入关于商品的问题，Enter 发送，Shift+Enter 换行"
              onPressEnter={(e) => {
                if (!e.shiftKey) {
                  e.preventDefault();
                  send();
                }
              }}
              disabled={streaming}
            />
            {streaming ? (
              <Button icon={<StopOutlined />} onClick={stop} style={{ height: "auto" }}>
                停止
              </Button>
            ) : (
              <Button
                type="primary"
                icon={<SendOutlined />}
                onClick={() => send()}
                style={{ height: "auto" }}
              >
                发送
              </Button>
            )}
          </Space.Compact>
        </div>
      </div>
    </div>
  );
}

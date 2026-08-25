import {
  DislikeOutlined,
  LikeOutlined,
  RobotOutlined,
  UserOutlined,
} from "@ant-design/icons";
import { Button, Space } from "antd";
import { memo } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { Citation, Message } from "../types";
import CitationPopover from "./CitationPopover";

// 兼容 [1] 与 [来源1] 两种写法
const CITE_SPLIT_RE = /(\[(?:来源\s*)?\d{1,2}\])/;
const CITE_MATCH_RE = /^\[(?:来源\s*)?(\d{1,2})\]$/;

/** 将 [n] 标记从 Markdown 中拆出，渲染为可点击的上标引用 */
function MarkdownWithCitations({
  content,
  citations,
}: {
  content: string;
  citations: Citation[] | null;
}) {
  const parts = content.split(CITE_SPLIT_RE);
  return (
    <div className="markdown-body">
      {parts.map((part, i) => {
        const m = CITE_MATCH_RE.exec(part);
        if (m) {
          const n = parseInt(m[1], 10);
          const cite = citations?.find((c) => c.index === n);
          return (
            <CitationPopover key={i} citation={cite}>
              [{n}]
            </CitationPopover>
          );
        }
        return part ? (
          <ReactMarkdown key={i} remarkPlugins={[remarkGfm]}>
            {part}
          </ReactMarkdown>
        ) : null;
      })}
    </div>
  );
}

interface Props {
  message: Message;
  onFeedback?: (id: number, v: 1 | -1) => void;
}

function ChatMessage({ message, onFeedback }: Props) {
  const isUser = message.role === "user";
  return (
    <div className={`msg-row ${isUser ? "msg-user" : "msg-assistant"}`}>
      <div className="msg-avatar">
        {isUser ? <UserOutlined /> : <RobotOutlined />}
      </div>
      <div className="msg-body">
        <div className={`msg-bubble ${isUser ? "bubble-user" : "bubble-assistant"}`}>
          {isUser ? (
            <span style={{ whiteSpace: "pre-wrap" }}>{message.content}</span>
          ) : message.status === "streaming" && !message.content ? (
            <span className="typing">正在检索知识库并生成回答…</span>
          ) : (
            <MarkdownWithCitations
              content={message.content}
              citations={message.citations}
            />
          )}
          {!isUser && message.status === "error" && message.error && (
            <div style={{ color: "#ff4d4f", marginTop: 8 }}>
              生成失败：{message.error}
            </div>
          )}
        </div>

        {/* 引用卡片列表：回答依据的知识库片段 */}
        {!isUser &&
          message.status === "done" &&
          message.citations &&
          message.citations.length > 0 && (
            <div className="citation-cards">
              {message.citations.map((c) => (
                <div key={c.index} className="citation-card">
                  <div className="citation-title">
                    [{c.index}] 《{c.filename}》第 {c.page} 页
                  </div>
                  <div className="citation-snippet">{c.snippet}…</div>
                </div>
              ))}
            </div>
          )}

        {/* 回答反馈（点赞/点踩） */}
        {!isUser && message.status === "done" && onFeedback && message.id > 0 && (
          <Space size={4} style={{ marginTop: 6 }}>
            <Button
              size="small"
              type={message.feedback === 1 ? "primary" : "text"}
              icon={<LikeOutlined />}
              onClick={() => onFeedback(message.id, 1)}
            />
            <Button
              size="small"
              type={message.feedback === -1 ? "primary" : "text"}
              icon={<DislikeOutlined />}
              onClick={() => onFeedback(message.id, -1)}
            />
          </Space>
        )}
      </div>
    </div>
  );
}

export default memo(ChatMessage);

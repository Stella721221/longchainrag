import {
  DeleteOutlined,
  EditOutlined,
  MessageOutlined,
  PlusOutlined,
} from "@ant-design/icons";
import { Button, Empty, Input, List, Popconfirm, Tooltip } from "antd";
import dayjs from "dayjs";
import { useState } from "react";
import type { Conversation } from "../types";

interface Props {
  conversations: Conversation[];
  currentId: number | null;
  onSelect: (id: number) => void;
  onNew: () => void;
  onRename: (id: number, title: string) => Promise<void>;
  onDelete: (id: number) => Promise<void>;
}

export default function ConversationSidebar({
  conversations,
  currentId,
  onSelect,
  onNew,
  onRename,
  onDelete,
}: Props) {
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editTitle, setEditTitle] = useState("");

  const submitRename = async () => {
    if (editingId == null) return;
    const title = editTitle.trim();
    if (title) await onRename(editingId, title);
    setEditingId(null);
  };

  return (
    <div className="conversation-sidebar">
      <div className="sidebar-header">
        <span>会话列表</span>
        <Button type="primary" size="small" icon={<PlusOutlined />} onClick={onNew}>
          新对话
        </Button>
      </div>
      <div className="sidebar-list">
        {conversations.length === 0 ? (
          <Empty
            style={{ marginTop: 48 }}
            image={Empty.PRESENTED_IMAGE_SIMPLE}
            description="暂无会话"
          />
        ) : (
          <List
            dataSource={conversations}
            renderItem={(c) => (
              <div
                className={`conv-item ${c.id === currentId ? "conv-active" : ""}`}
                onClick={() => onSelect(c.id)}
              >
                <MessageOutlined className="conv-icon" />
                <div className="conv-content">
                  {editingId === c.id ? (
                    <Input
                      size="small"
                      value={editTitle}
                      autoFocus
                      onChange={(e) => setEditTitle(e.target.value)}
                      onPressEnter={submitRename}
                      onBlur={submitRename}
                      onClick={(e) => e.stopPropagation()}
                    />
                  ) : (
                    <>
                      <div className="conv-title">{c.title}</div>
                      <div className="conv-meta">
                        {c.last_message ?? "（无消息）"} ·{" "}
                        {dayjs(c.updated_at).format("MM-DD HH:mm")}
                      </div>
                    </>
                  )}
                </div>
                <div className="conv-actions" onClick={(e) => e.stopPropagation()}>
                  <Tooltip title="重命名">
                    <Button
                      type="text"
                      size="small"
                      icon={<EditOutlined />}
                      onClick={() => {
                        setEditingId(c.id);
                        setEditTitle(c.title);
                      }}
                    />
                  </Tooltip>
                  <Popconfirm
                    title="删除该会话？"
                    description="会话内消息将一并删除"
                    onConfirm={() => onDelete(c.id)}
                  >
                    <Button type="text" size="small" danger icon={<DeleteOutlined />} />
                  </Popconfirm>
                </div>
              </div>
            )}
          />
        )}
      </div>
    </div>
  );
}

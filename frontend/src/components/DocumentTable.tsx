import {
  DeleteOutlined,
  ReloadOutlined,
} from "@ant-design/icons";
import { Button, Popconfirm, Progress, Table, Tag, Tooltip } from "antd";
import dayjs from "dayjs";
import type { DocumentInfo } from "../types";

const STATUS_META: Record<string, { color: string; text: string }> = {
  pending: { color: "default", text: "等待处理" },
  processing: { color: "processing", text: "处理中" },
  indexed: { color: "success", text: "已索引" },
  failed: { color: "error", text: "失败" },
};

function formatSize(bytes: number): string {
  if (bytes >= 1024 * 1024) return `${(bytes / 1024 / 1024).toFixed(2)} MB`;
  return `${(bytes / 1024).toFixed(1)} KB`;
}

interface Props {
  rows: DocumentInfo[];
  onDelete: (id: number) => Promise<void>;
  onReindex: (id: number) => Promise<void>;
}

export default function DocumentTable({ rows, onDelete, onReindex }: Props) {
  const columns = [
    {
      title: "文件名",
      dataIndex: "original_name",
      ellipsis: true,
      render: (v: string, r: DocumentInfo) =>
        r.status === "failed" && r.error ? (
          <Tooltip title={r.error}>{v}</Tooltip>
        ) : (
          v
        ),
    },
    { title: "大小", dataIndex: "file_size", width: 110, render: formatSize },
    {
      title: "状态",
      dataIndex: "status",
      width: 110,
      render: (s: string) => {
        const m = STATUS_META[s];
        return <Tag color={m.color}>{m.text}</Tag>;
      },
    },
    {
      title: "处理进度",
      dataIndex: "progress",
      width: 170,
      render: (p: number, r: DocumentInfo) =>
        r.status === "processing" || r.status === "pending" ? (
          <Progress percent={Math.round(p * 100)} size="small" />
        ) : r.status === "indexed" ? (
          <Progress percent={100} size="small" status="success" />
        ) : (
          "-"
        ),
    },
    { title: "分块数", dataIndex: "chunk_count", width: 90 },
    { title: "页数", dataIndex: "total_pages", width: 80 },
    {
      title: "上传时间",
      dataIndex: "created_at",
      width: 160,
      render: (v: string) => dayjs(v).format("YYYY-MM-DD HH:mm"),
    },
    {
      title: "操作",
      width: 170,
      render: (_: unknown, r: DocumentInfo) => (
        <>
          <Button
            type="link"
            size="small"
            icon={<ReloadOutlined />}
            onClick={() => onReindex(r.id)}
          >
            重新索引
          </Button>
          <Popconfirm
            title="删除该文档？"
            description="将同时删除其知识库向量数据"
            onConfirm={() => onDelete(r.id)}
          >
            <Button type="link" size="small" danger icon={<DeleteOutlined />}>
              删除
            </Button>
          </Popconfirm>
        </>
      ),
    },
  ];

  return (
    <Table
      rowKey="id"
      dataSource={rows}
      columns={columns}
      size="middle"
      pagination={{ pageSize: 10, showTotal: (t) => `共 ${t} 个文档` }}
    />
  );
}

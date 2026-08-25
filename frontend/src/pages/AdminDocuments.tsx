import { InboxOutlined } from "@ant-design/icons";
import { App as AntApp, Card, Upload } from "antd";
import { useCallback, useEffect, useRef, useState } from "react";
import client, { apiErrorMessage } from "../api/client";
import DocumentTable from "../components/DocumentTable";
import StatsCards from "../components/StatsCards";
import type { DocumentInfo, Stats } from "../types";

const POLL_INTERVAL = 2500;

function hasBusy(rows: DocumentInfo[] | null): boolean {
  return !!rows?.some((r) => r.status === "pending" || r.status === "processing");
}

export default function AdminDocuments() {
  const { message } = AntApp.useApp();
  const [docs, setDocs] = useState<DocumentInfo[]>([]);
  const [stats, setStats] = useState<Stats | null>(null);
  const timerRef = useRef<number | null>(null);

  const load = useCallback(async (): Promise<DocumentInfo[] | null> => {
    try {
      const [d, s] = await Promise.all([
        client.get<DocumentInfo[]>("/admin/documents"),
        client.get<Stats>("/admin/stats"),
      ]);
      setDocs(d.data);
      setStats(s.data);
      return d.data;
    } catch (e) {
      message.error(apiErrorMessage(e));
      return null;
    }
  }, [message]);

  // 有 pending/processing 文档时轮询进度，全部结束自动停止
  const ensurePolling = useCallback(
    (rows: DocumentInfo[] | null) => {
      if (hasBusy(rows) && timerRef.current == null) {
        timerRef.current = window.setInterval(async () => {
          const fresh = await load();
          if (fresh && !hasBusy(fresh) && timerRef.current != null) {
            clearInterval(timerRef.current);
            timerRef.current = null;
            message.success("文档处理完成");
          }
        }, POLL_INTERVAL);
      } else if (!hasBusy(rows) && timerRef.current != null) {
        clearInterval(timerRef.current);
        timerRef.current = null;
      }
    },
    [load, message],
  );

  useEffect(() => {
    load().then(ensurePolling);
    return () => {
      if (timerRef.current != null) clearInterval(timerRef.current);
    };
  }, [load, ensurePolling]);

  const onDelete = async (id: number) => {
    try {
      await client.delete(`/admin/documents/${id}`);
      message.success("已删除文档及其知识库向量");
      await load();
    } catch (e) {
      message.error(apiErrorMessage(e));
    }
  };

  const onReindex = async (id: number) => {
    try {
      await client.post(`/admin/documents/${id}/reindex`);
      message.success("已提交重新索引");
      load().then(ensurePolling);
    } catch (e) {
      message.error(apiErrorMessage(e));
    }
  };

  return (
    <div className="admin-page">
      <StatsCards stats={stats} />

      <Card title="文档上传" size="small" style={{ marginBottom: 16 }}>
        <Upload.Dragger
          accept=".pdf,application/pdf"
          multiple={false}
          showUploadList={false}
          customRequest={async ({ file, onSuccess, onError }) => {
            const fd = new FormData();
            fd.append("file", file as File);
            try {
              await client.post("/admin/documents", fd);
              message.success("上传成功，后台处理中");
              onSuccess?.(null);
              load().then(ensurePolling);
            } catch (e) {
              const detail = apiErrorMessage(e);
              message.error(detail);
              onError?.(new Error(detail));
            }
          }}
        >
          <p className="ant-upload-drag-icon">
            <InboxOutlined />
          </p>
          <p className="ant-upload-text">点击或拖拽 PDF 文件到此处上传</p>
          <p className="ant-upload-hint">
            仅支持 PDF，单个文件不超过 20MB；相同内容自动去重
          </p>
        </Upload.Dragger>
      </Card>

      <Card title="文档列表" size="small">
        <DocumentTable rows={docs} onDelete={onDelete} onReindex={onReindex} />
      </Card>
    </div>
  );
}

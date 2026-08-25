import { Card, Col, Row, Statistic } from "antd";
import type { Stats } from "../types";

export default function StatsCards({ stats }: { stats: Stats | null }) {
  if (!stats) return null;
  const total = stats.embedding_cache_hits + stats.embedding_cache_misses;
  const hitRate = total > 0 ? `${Math.round((stats.embedding_cache_hits / total) * 100)}%` : "—";

  return (
    <Row gutter={12} style={{ marginBottom: 16 }}>
      <Col span={4}>
        <Card size="small">
          <Statistic title="文档总数" value={stats.documents_total} />
        </Card>
      </Col>
      <Col span={4}>
        <Card size="small">
          <Statistic
            title="已索引 / 失败"
            value={stats.documents_indexed}
            suffix={`/ ${stats.documents_failed}`}
          />
        </Card>
      </Col>
      <Col span={4}>
        <Card size="small">
          <Statistic title="分块总数" value={stats.chunks_total} />
        </Card>
      </Col>
      <Col span={4}>
        <Card size="small">
          <Statistic title="近7日问答" value={stats.questions_7d} />
        </Card>
      </Col>
      <Col span={4}>
        <Card size="small">
          <Statistic
            title="反馈 赞 / 踩"
            value={stats.feedback_like}
            suffix={`/ ${stats.feedback_dislike}`}
          />
        </Card>
      </Col>
      <Col span={4}>
        <Card size="small">
          <Statistic title="Embedding 缓存命中" value={hitRate} />
        </Card>
      </Col>
    </Row>
  );
}

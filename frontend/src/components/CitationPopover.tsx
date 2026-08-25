import { Popover } from "antd";
import type { ReactNode } from "react";
import type { Citation } from "../types";

interface Props {
  citation?: Citation;
  children: ReactNode;
}

/** 回答中的 [n] 上标：点击弹出引用来源（文件名/页码/原文片段） */
export default function CitationPopover({ citation, children }: Props) {
  if (!citation) {
    return <sup className="cite-mark cite-missing">{children}</sup>;
  }
  return (
    <Popover
      title={`《${citation.filename}》第 ${citation.page} 页`}
      content={<div className="cite-popover">{citation.snippet}…</div>}
    >
      <sup className="cite-mark">{children}</sup>
    </Popover>
  );
}

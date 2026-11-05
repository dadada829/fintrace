import { describe, expect, it } from "vitest";

import { SseParser, readSse, type SseRecord } from "@/lib/tasks/sse";

function events(records: SseRecord[]) {
  return records.filter((record): record is Extract<SseRecord, { kind: "event" }> => {
    return record.kind === "event";
  });
}

describe("SSE 增量解析", () => {
  it("跨分块切断 CRLF 与事件边界后仍能正确派发", () => {
    const parser = new SseParser();
    const out: SseRecord[] = [];
    out.push(...parser.push("id: 1\r"));
    out.push(...parser.push("\nevent: step_started\r\ndata: {\"a\":1}"));
    out.push(...parser.push("\r\n\r\n"));
    const parsed = events(out);
    expect(parsed).toHaveLength(1);
    expect(parsed[0]).toMatchObject({ id: "1", event: "step_started", data: '{"a":1}' });
  });

  it("多行 data 以换行连接，注释不派发事件", () => {
    const parser = new SseParser();
    const out = parser.push(
      ": heartbeat\n\nid: 7\nevent: workflow_progress\ndata: line1\ndata: line2\n\n",
    );
    expect(out[0]).toEqual({ kind: "comment", text: " heartbeat" });
    const parsed = events(out);
    expect(parsed).toHaveLength(1);
    expect(parsed[0]?.data).toBe("line1\nline2");
    expect(parsed[0]?.id).toBe("7");
  });

  it("空行派发后重置 id/event，缺 data 的记录不派发", () => {
    const parser = new SseParser();
    const out = parser.push("id: 9\nevent: ping\n\nid: 10\ndata: x\n\n");
    const parsed = events(out);
    expect(parsed).toHaveLength(1);
    expect(parsed[0]).toMatchObject({ id: "10", event: null, data: "x" });
  });

  it("流结束时派发没有空行结尾的最后一个事件", () => {
    const parser = new SseParser();
    expect(parser.push("id: 3\ndata: tail")).toEqual([]);
    const out = events(parser.end());
    expect(out).toHaveLength(1);
    expect(out[0]?.data).toBe("tail");
  });

  it("readSse 在 UTF-8 多字节字符被字节切断时正确解码", async () => {
    const text = 'id: 1\nevent: step_started\ndata: {"step":"主体识别"}\n\n';
    const bytes = new TextEncoder().encode(text);
    const split = text.indexOf("主");
    const parts = [bytes.slice(0, split + 1), bytes.slice(split + 1, split + 2), bytes.slice(split + 2)];
    const body = new ReadableStream<Uint8Array>({
      start(controller) {
        for (const part of parts) controller.enqueue(part);
        controller.close();
      },
    });
    const collected: SseRecord[] = [];
    for await (const record of readSse(body)) collected.push(record);
    const parsed = events(collected);
    expect(parsed).toHaveLength(1);
    expect(parsed[0]?.data).toBe('{"step":"主体识别"}');
  });
});

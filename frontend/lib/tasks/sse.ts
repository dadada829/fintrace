/**
 * Server-Sent Events 增量解析（F2 实时状态）。
 *
 * 只实现本项目实际使用的 SSE 子集，并按规范处理真正影响正确性的边界：
 * - 网络分块可能切断 CRLF、UTF-8 多字节字符、字段行或事件边界；
 * - 注释行（`: heartbeat` / `: terminal`）不是事件，但终态信号需要交给调用方；
 * - 多行 `data:` 以 `\n` 连接；空行才派发事件；
 * - 关闭/中止时释放 reader，不保留半消费的流。
 *
 * 解析器不做业务判断：`id` 仍是字符串，由状态机校验并推进游标。
 */

export type SseRecord =
  | { kind: "event"; id: string | null; event: string | null; data: string }
  | { kind: "comment"; text: string };

export class SseParser {
  #buffer = "";
  #data: string[] = [];
  #id: string | null = null;
  #event: string | null = null;

  /** 喂入一个已解码的文本分块，返回其中已经完整的事件/注释。 */
  push(chunk: string): SseRecord[] {
    this.#buffer += chunk;
    const records: SseRecord[] = [];
    let lineStart = 0;
    for (let index = 0; index < this.#buffer.length; index += 1) {
      const char = this.#buffer[index];
      if (char !== "\n" && char !== "\r") continue;
      // 末尾单独的 \r 可能是被切断的 \r\n：留到下一块再判断。
      if (char === "\r" && index === this.#buffer.length - 1) break;
      const line = this.#buffer.slice(lineStart, index);
      // \r\n 只消费一次换行。
      if (char === "\r" && this.#buffer[index + 1] === "\n") index += 1;
      this.#line(line, records);
      lineStart = index + 1;
    }
    this.#buffer = this.#buffer.slice(lineStart);
    return records;
  }

  /** 流结束：派发尚无空行结尾的最后一个事件（容忍代理丢弃末尾空行）。 */
  end(): SseRecord[] {
    const records: SseRecord[] = [];
    if (this.#buffer.length > 0) {
      const rest = this.#buffer;
      this.#buffer = "";
      this.#line(rest, records);
    }
    this.#dispatch(records);
    return records;
  }

  #line(line: string, records: SseRecord[]): void {
    if (line === "") {
      this.#dispatch(records);
      return;
    }
    if (line.startsWith(":")) {
      records.push({ kind: "comment", text: line.slice(1) });
      return;
    }
    const colon = line.indexOf(":");
    const field = colon === -1 ? line : line.slice(0, colon);
    let value = colon === -1 ? "" : line.slice(colon + 1);
    if (value.startsWith(" ")) value = value.slice(1);
    if (field === "data") this.#data.push(value);
    else if (field === "event") this.#event = value;
    else if (field === "id") this.#id = value;
    // retry 等其余字段按规范忽略；重连退避由状态机控制。
  }

  #dispatch(records: SseRecord[]): void {
    if (this.#data.length === 0) {
      this.#id = null;
      this.#event = null;
      return;
    }
    records.push({
      kind: "event",
      id: this.#id,
      event: this.#event,
      data: this.#data.join("\n"),
    });
    this.#data = [];
    this.#id = null;
    this.#event = null;
  }
}

/**
 * 逐块解码并解析 SSE 响应体。调用方在 finally 语义上依赖异步生成器的
 * `return()`：提前退出（切换任务/终态）会取消 reader，释放连接。
 */
export async function* readSse(
  body: ReadableStream<Uint8Array>,
  signal?: AbortSignal,
): AsyncGenerator<SseRecord> {
  const reader = body.getReader();
  const decoder = new TextDecoder("utf-8");
  const parser = new SseParser();
  let completed = false;
  try {
    while (true) {
      if (signal?.aborted) throw new DOMException("aborted", "AbortError");
      const { done, value } = await reader.read();
      if (done) break;
      for (const record of parser.push(decoder.decode(value, { stream: true }))) {
        yield record;
      }
    }
    for (const record of parser.push(decoder.decode())) yield record;
    for (const record of parser.end()) yield record;
    completed = true;
  } finally {
    if (!completed) {
      try {
        await reader.cancel();
      } catch {
        // 已中止/已关闭的流无法再取消；不掩盖原始错误。
      }
    }
    try {
      reader.releaseLock();
    } catch {
      // 存在未决读取时无法释放；浏览器会在流结束后回收。
    }
  }
}

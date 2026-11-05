/**
 * 展示格式化。只改变显示，不改变数值：金额/费用保持后端十进制字符串，
 * 格式化后的文本旁边始终保留原值入口（title / 详情）。
 */

const TIME_FORMAT = new Intl.DateTimeFormat("zh-CN", {
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
  hour12: false,
  timeZoneName: "short",
});

/** ISO-8601 → 本地时间文本；无法解析时原样返回，不猜测。 */
export function formatTimestamp(iso: string): string {
  const value = new Date(iso);
  return Number.isNaN(value.getTime()) ? iso : TIME_FORMAT.format(value);
}

const DATE_TIME_FORMAT = new Intl.DateTimeFormat("zh-CN", {
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  hour12: false,
});

/** 表格用短格式：省略时区名称，完整 ISO 由 title 提供。 */
export function formatDateTime(iso: string): string {
  const value = new Date(iso);
  return Number.isNaN(value.getTime()) ? iso : DATE_TIME_FORMAT.format(value);
}

const DECIMAL_RE = /^-?\d+(\.\d+)?$/;

/**
 * 十进制字符串的千分位分组，纯字符串处理，不经过 Number，避免精度损失。
 * 非法输入原样返回。
 */
export function groupDecimal(value: string): string {
  if (!DECIMAL_RE.test(value)) return value;
  const negative = value.startsWith("-");
  const body = negative ? value.slice(1) : value;
  const [integer = "", fraction] = body.split(".");
  const grouped = integer.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return `${negative ? "-" : ""}${grouped}${fraction !== undefined ? `.${fraction}` : ""}`;
}

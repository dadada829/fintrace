/**
 * PDF 坐标契约（F1c）。
 *
 * 后端 `pdf_points_top_left` 的 bbox 以**未旋转 CropBox 左上角**为原点：
 * x 向右、y 向下，单位 PDF point，与页面 `/Rotate` 和 MediaBox 原点无关。
 *
 * PDF.js 的 `page.view` 是 PDF 原生 CropBox（y 轴向上，原点在 MediaBox 左下）：
 *
 *   pdf_x = view[0] + local.x
 *   pdf_y = view[3] - local.y
 *
 * 再把该 PDF 原生点交给 `viewport.transform`。不能用 PyMuPDF `cropbox[3]`
 * 作为纵向基准：它是 top-left/y-down，只有 CropBox 上下边距对称时才偶然相等。
 */

export type PdfViewBox = readonly [number, number, number, number];
export type PdfTransform = readonly [number, number, number, number, number, number];
export type PdfLocalBox = readonly [number, number, number, number];

export interface ViewportRect {
  left: number;
  top: number;
  width: number;
  height: number;
}

function isFiniteBox(box: PdfLocalBox): boolean {
  return box.every((value) => Number.isFinite(value)) && box[0] < box[2] && box[1] < box[3];
}

export function localBoxToViewportRect(
  view: PdfViewBox,
  transform: PdfTransform,
  local: PdfLocalBox,
): ViewportRect {
  if (
    view.length !== 4 ||
    transform.length !== 6 ||
    !view.every((value) => Number.isFinite(value)) ||
    !transform.every((value) => Number.isFinite(value)) ||
    view[0] >= view[2] ||
    view[1] >= view[3] ||
    !isFiniteBox(local)
  ) {
    throw new Error("PDF 页面视图或目标坐标非法");
  }
  const [a, b, c, d, e, f] = transform;
  const pdfX0 = view[0] + local[0];
  const pdfX1 = view[0] + local[2];
  const pdfYTop = view[3] - local[1];
  const pdfYBottom = view[3] - local[3];
  const corners: Array<[number, number]> = [
    [pdfX0, pdfYTop],
    [pdfX1, pdfYTop],
    [pdfX0, pdfYBottom],
    [pdfX1, pdfYBottom],
  ];
  const points: Array<[number, number]> = corners.map(([x, y]) => [
    a * x + c * y + e,
    b * x + d * y + f,
  ]);
  const xs = points.map(([x]) => x);
  const ys = points.map(([, y]) => y);
  const left = Math.min(...xs);
  const top = Math.min(...ys);
  return {
    left,
    top,
    width: Math.max(...xs) - left,
    height: Math.max(...ys) - top,
  };
}

/** page.view 的宽高应与后端未旋转 CropBox 宽高一致（1pt 容差，仅防元数据错配）。 */
export function viewMatchesCropbox(
  view: PdfViewBox,
  width: number,
  height: number,
  tolerance = 1,
): boolean {
  return (
    Math.abs(view[2] - view[0] - width) <= tolerance &&
    Math.abs(view[3] - view[1] - height) <= tolerance
  );
}

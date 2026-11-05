import { describe, expect, it } from "vitest";

import {
  localBoxToViewportRect,
  viewMatchesCropbox,
  type PdfTransform,
  type PdfViewBox,
} from "@/lib/reports/pdf-geometry";

// 与 backend/tests/test_p7_source_html.py 的媒体框/裁剪框一致：
// MediaBox [0,0,300,200]，PyMuPDF CropBox [20,30,280,180]，
// PDF.js page.view = [20,20,280,170]。目标文字局部框取自 PyMuPDF。
const VIEW: PdfViewBox = [20, 20, 280, 170];
const LOCAL: [number, number, number, number] = [30, 54.95, 86.78, 74.18];

const TRANSFORMS: Record<number, PdfTransform> = {
  0: [1, 0, 0, -1, -20, 170],
  90: [0, 1, 1, 0, -20, -20],
  180: [-1, 0, 0, 1, 280, -20],
  270: [0, -1, -1, 0, 170, 280],
};

describe("PDF 局部 bbox → PDF.js viewport", () => {
  it("0° 使用 page.view[3] 而不是 PyMuPDF cropbox[3] 作为纵向基准", () => {
    const rect = localBoxToViewportRect(VIEW, TRANSFORMS[0]!, LOCAL);
    expect(rect.left).toBeCloseTo(30, 5);
    expect(rect.top).toBeCloseTo(54.95, 5);
    expect(rect.width).toBeCloseTo(56.78, 5);
    expect(rect.height).toBeCloseTo(19.23, 5);
  });

  it.each([
    [90, { left: 75.82, top: 30, width: 19.23, height: 56.78 }],
    [180, { left: 173.22, top: 75.82, width: 56.78, height: 19.23 }],
    [270, { left: 54.95, top: 173.22, width: 19.23, height: 56.78 }],
  ])("%i° 旋转后仍覆盖同一文字框", (rotation, expected) => {
    const rect = localBoxToViewportRect(VIEW, TRANSFORMS[rotation]!, LOCAL);
    expect(rect.left).toBeCloseTo(expected.left, 2);
    expect(rect.top).toBeCloseTo(expected.top, 2);
    expect(rect.width).toBeCloseTo(expected.width, 2);
    expect(rect.height).toBeCloseTo(expected.height, 2);
  });

  it("缩放只按 viewport.transform 等比变化，不改变坐标契约", () => {
    const scale = 2.4;
    const transform = TRANSFORMS[90]!.map((value) => value * scale) as unknown as PdfTransform;
    // transform 的平移项也随 scale；这里只比较宽高比例与左上角相对变化。
    const rect = localBoxToViewportRect(VIEW, transform, LOCAL);
    expect(rect.width).toBeCloseTo(19.23 * scale, 2);
    expect(rect.height).toBeCloseTo(56.78 * scale, 2);
  });

  it("非法坐标显式失败，不返回零矩形", () => {
    expect(() => localBoxToViewportRect(VIEW, TRANSFORMS[0]!, [10, 10, 10, 20])).toThrow();
    expect(() => localBoxToViewportRect(VIEW, TRANSFORMS[0]!, [0, 0, 10, Number.NaN])).toThrow();
  });

  it("页面 view 宽高与后端未旋转 CropBox 一致性检查", () => {
    expect(viewMatchesCropbox(VIEW, 260, 150)).toBe(true);
    expect(viewMatchesCropbox(VIEW, 260, 160)).toBe(false);
  });
});

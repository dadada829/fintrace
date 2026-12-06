"use client";

import { useCallback, useEffect, useState, type FormEvent, type ReactNode } from "react";

import { ProductError, productApi } from "@/features/ask/product-api";

export type ProductMaterial = { doc_id: string; filename: string | null; source_sha256?: string; source_version?: number };
type MaterialList = { documents: ProductMaterial[] };

export function ProductAccess({
  children,
}: {
  children: (materials: ProductMaterial[], onExpired: () => void) => ReactNode;
}) {
  const [materials, setMaterials] = useState<ProductMaterial[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const expire = useCallback(() => {
    setMaterials(null);
    setError("产品会话已失效，请重新登录。");
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    const channel = new BroadcastChannel("fintrace-product-identity");
    channel.onmessage = () => {
      controller.abort();
      setMaterials(null);
      setLoading(false);
      setError("浏览器中的产品身份已变化，请重新登录。");
    };
    productApi<MaterialList>("/product-documents", "GET", undefined, controller.signal)
      .then(({ documents }) => setMaterials(documents))
      .catch((cause: unknown) => {
        if (!controller.signal.aborted && !(cause instanceof ProductError && cause.status === 401)) {
          setError(cause instanceof Error ? cause.message : "材料清单暂不可读。");
        }
      })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => { controller.abort(); channel.close(); };
  }, []);

  async function signIn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const token = new FormData(form).get("token");
    form.reset();
    setLoading(true);
    setError("");
    try {
      await productApi("/product-session", "POST", { token });
      const channel = new BroadcastChannel("fintrace-product-identity");
      channel.postMessage("changed");
      channel.close();
      const { documents } = await productApi<MaterialList>("/product-documents");
      setMaterials(documents);
      setError("");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "登录失败。");
    } finally {
      setLoading(false);
    }
  }

  if (materials) return (
    <>
      <div className="product-identity">
        <button type="button" className="button button--small" onClick={() => { setMaterials(null); setError(""); }}>
          切换产品身份
        </button>
      </div>
      {children(materials, expire)}
    </>
  );

  return (
    <section className="signin product-sign-in" aria-label="产品身份">
      <h2>登录财报工作台</h2>
      <form onSubmit={signIn}>
        <label>产品访问令牌
          <input name="token" type="password" autoComplete="off" required disabled={loading} />
        </label>
        <button type="submit" className="button button--primary" disabled={loading}>
          {loading ? "正在连接…" : "登录"}
        </button>
        {error ? <p role="alert">{error}</p> : null}
      </form>
    </section>
  );
}

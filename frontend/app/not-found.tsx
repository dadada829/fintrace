import Link from "next/link";

export default function NotFound() {
  return (
    <div className="status status--warning" role="alert">
      <p className="status__title">页面不存在</p>
      <p className="status__description">
        该页面尚未提供或地址有误。<Link href="/tasks">返回任务</Link>
      </p>
    </div>
  );
}

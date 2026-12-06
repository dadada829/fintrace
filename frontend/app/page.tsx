import Link from "next/link";
import Image from "next/image";

const entries = [
  { href: "/ask", title: "选择财报提问", description: "从已授权的年报取数、追问同比，按需打开原文核对。" },
  { href: "/acquisitions", title: "准备材料", description: "导入已有财报，或按公司和财年获取官方年报。" },
  { href: "/tasks/new", title: "创建尽调", description: "确认分析材料和预算，跟踪执行并阅读已发布的报告。" },
];

export default function HomePage() {
  return (
    <section aria-labelledby="research-title" className="research-home">
      <header className="research-intro">
        <div>
          <p className="page-kicker">FINTRACE RESEARCH STUDIO</p>
          <h1 id="research-title">让财报结论<br />有据可查<span className="research-period">。</span></h1>
          <p>面向 A 股非金融公司的年报研究工作台。先选财报，再提问，或创建可追溯的财务尽调任务。</p>
          <div className="actions">
            <Link href="/ask" className="button button--primary">开始研究</Link>
            <Link href="/tasks" className="button">查看任务与报告</Link>
          </div>
        </div>
        <Image src="/fintrace-research.svg" width={340} height={230} alt="" unoptimized priority />
      </header>
      <div className="research-entries">
        {entries.map((entry) => (
          <Link key={entry.href} href={entry.href} className="research-entry">
            <h2>{entry.title}</h2>
            <p>{entry.description}</p>
          </Link>
        ))}
      </div>
    </section>
  );
}

"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
export default function Nav() {
  const path = usePathname() || "/";
  if (path.startsWith("/overview")) return <nav aria-label="Page"><span className="ov-navlabel">Track record</span></nav>;
  const lg = path.startsWith("/nba") ? "nba" : path.startsWith("/ncaa") ? "ncaa" : path.startsWith("/domestic") ? "domestic" : "el";
  const b = lg === "el" ? "" : `/${lg}`;
  const here = (href) => (path === href || (href !== b && href !== "/" && path.startsWith(href)) ? "on" : undefined);
  return (<>
    <div className="league" role="tablist" aria-label="League">
      <Link href="/" className={lg === "el" ? "on" : undefined} aria-current={lg === "el" ? "page" : undefined}>EuroLeague</Link>
      <Link href="/nba" className={lg === "nba" ? "on" : undefined} aria-current={lg === "nba" ? "page" : undefined}>NBA</Link>
      <Link href="/ncaa" className={lg === "ncaa" ? "on" : undefined} aria-current={lg === "ncaa" ? "page" : undefined}>NCAA</Link>
      <Link href="/domestic" className={lg === "domestic" ? "on" : undefined} aria-current={lg === "domestic" ? "page" : undefined}>Domestic</Link>
    </div>
    <nav>
      <Link href={b || "/"} className={path === (b || "/") ? "on" : undefined}>Today</Link>
      <Link href={`${b}/results`} className={here(`${b}/results`)}>Results</Link>
      <Link href={`${b}/backtest`} className={here(`${b}/backtest`)}>Backtest</Link>
      <Link href="/about" className={here("/about")}>How it works</Link>
      <Link href="/overview">Track record</Link>
    </nav>
  </>);
}

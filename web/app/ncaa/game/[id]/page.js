import GameView from "@/components/GameView";
import { LEAGUES } from "@/lib";
export function generateStaticParams() { const g = (LEAGUES.ncaa.slate.games || []).map((g) => ({ id: g.id })); return g.length ? g : [{ id: "none" }]; }
export default async function Page({ params }) { const { id } = await params; return <GameView lg={LEAGUES.ncaa} id={id} />; }

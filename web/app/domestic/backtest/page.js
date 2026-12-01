import NbaBacktest from "@/components/NbaBacktest";
import { domBacktest } from "@/lib";
export default function Page() { return <NbaBacktest b={domBacktest} league="Greek, Spanish and Italian league" />; }

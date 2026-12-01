import NbaBacktest from "@/components/NbaBacktest";
import { ncaaBacktest } from "@/lib";
export default function Page() { return <NbaBacktest b={ncaaBacktest} league="NCAA" />; }

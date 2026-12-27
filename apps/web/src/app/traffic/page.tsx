import type { Metadata } from "next";
import { TrafficView } from "./view";

export const metadata: Metadata = { title: "Network Traffic" };

export default function Page() {
  return <TrafficView />;
}

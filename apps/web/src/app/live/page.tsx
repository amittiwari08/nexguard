import type { Metadata } from "next";
import { LiveView } from "./view";

export const metadata: Metadata = { title: "Threat Monitor" };

export default function Page() {
  return <LiveView />;
}

import type { Metadata } from "next";
import { HistoryView } from "./view";

export const metadata: Metadata = { title: "Detection History" };

export default function Page() {
  return <HistoryView />;
}

import type { Metadata } from "next";
import { AnomaliesView } from "./view";

export const metadata: Metadata = { title: "Anomaly Detection" };

export default function Page() {
  return <AnomaliesView />;
}

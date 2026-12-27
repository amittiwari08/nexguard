import type { Metadata } from "next";
import { ExplainView } from "./view";

export const metadata: Metadata = { title: "Explainable AI" };

export default function Page() {
  return <ExplainView />;
}

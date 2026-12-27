import type { Metadata } from "next";
import { ModelsView } from "./view";

export const metadata: Metadata = { title: "Model Comparison" };

export default function Page() {
  return <ModelsView />;
}

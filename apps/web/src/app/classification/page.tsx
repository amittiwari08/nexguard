import type { Metadata } from "next";
import { ClassificationView } from "./view";

export const metadata: Metadata = { title: "Attack Classification" };

export default function Page() {
  return <ClassificationView />;
}

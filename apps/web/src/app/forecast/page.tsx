import type { Metadata } from "next";
import { ForecastView } from "./view";

export const metadata: Metadata = { title: "Threat Forecast" };

export default function Page() {
  return <ForecastView />;
}

"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState, type ReactNode } from "react";
import {
  Activity,
  BrainCircuit,
  FileSpreadsheet,
  Gauge,
  History,
  LayoutDashboard,
  Lightbulb,
  Menu,
  Radar,
  Server,
  ShieldCheck,
  TrendingUp,
  X,
} from "lucide-react";
import { useApi } from "@/lib/api";

const NAVIGATION = [
  { href: "/", name: "Overview", icon: LayoutDashboard },
  { href: "/live", name: "Threat Monitor", icon: Activity },
  { href: "/traffic", name: "Network Traffic", icon: FileSpreadsheet },
  { href: "/classification", name: "Attack Classification", icon: Gauge },
  { href: "/anomalies", name: "Anomaly Detection", icon: Radar },
  { href: "/models", name: "Model Comparison", icon: BrainCircuit },
  { href: "/forecast", name: "Threat Forecast", icon: TrendingUp },
  { href: "/explain", name: "Explainable AI", icon: Lightbulb },
  { href: "/history", name: "Detection History", icon: History },
  { href: "/system", name: "System", icon: Server },
];

function ApiStatus() {
  const { data, error } = useApi<{ version: string }>("/health");
  const [colour, text] = error
    ? ["bg-[#dc3c3d]", "API offline"]
    : data
      ? ["bg-[#0aac23]", `API online, v${data.version}`]
      : ["bg-muted", "Checking the API"];
  return (
    <p role="status" className="flex items-center gap-2 text-xs text-muted">
      <span aria-hidden className={`h-2 w-2 rounded-full ${colour}`} />
      {text}
    </p>
  );
}

export function Shell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const current = NAVIGATION.find((item) => item.href === pathname);

  return (
    <div className="min-h-screen">
      {open && (
        <button
          type="button"
          aria-label="Close menu"
          onClick={() => setOpen(false)}
          className="fixed inset-0 z-40 bg-black/60 lg:hidden"
        />
      )}
      <aside
        className={`fixed inset-y-0 left-0 z-50 flex w-64 flex-col overflow-y-auto border-r border-line bg-panel lg:visible lg:translate-x-0 ${
          open ? "translate-x-0" : "invisible -translate-x-full"
        }`}
      >
        <div className="flex h-19 shrink-0 items-center justify-between border-b border-line px-5">
          <div className="flex items-center gap-3">
            <span className="rounded-xl bg-brand p-2">
              <ShieldCheck size={22} aria-hidden />
            </span>
            <div>
              <p className="text-lg font-bold">NexGuard</p>
              <p className="text-xs text-muted">Network intrusion detection</p>
            </div>
          </div>
          <button
            type="button"
            aria-label="Close menu"
            onClick={() => setOpen(false)}
            className="text-muted lg:hidden"
          >
            <X size={20} />
          </button>
        </div>
        <nav aria-label="Main" className="space-y-1 p-4">
          {NAVIGATION.map(({ href, name, icon: Icon }) => {
            const active = href === pathname;
            return (
              <Link
                key={href}
                href={href}
                aria-current={active ? "page" : undefined}
                onClick={() => setOpen(false)}
                className={`flex items-center gap-3 rounded-lg border-l-2 px-3 py-2.5 text-sm transition ${
                  active
                    ? "border-brand-light bg-brand/25"
                    : "border-transparent text-muted hover:bg-white/5 hover:text-ink"
                }`}
              >
                <Icon size={18} aria-hidden className={active ? "text-accent" : ""} />
                {name}
              </Link>
            );
          })}
        </nav>
        <p className="mt-auto border-t border-line p-5 text-xs leading-5 text-muted">
          Results come from UNSW-NB15, a public lab dataset. No live network is
          connected.
        </p>
      </aside>

      <div className="lg:ml-64">
        <header className="sticky top-0 z-30 flex h-19 items-center justify-between border-b border-line bg-page/95 px-5 backdrop-blur lg:px-8">
          <div className="flex items-center gap-3">
            <button
              type="button"
              aria-label="Open menu"
              onClick={() => setOpen(true)}
              className="text-muted lg:hidden"
            >
              <Menu size={22} />
            </button>
            <p className="text-sm font-medium">{current?.name ?? "Page not found"}</p>
          </div>
          <ApiStatus />
        </header>
        <main className="mx-auto max-w-[1500px] space-y-6 p-5 lg:p-8">{children}</main>
      </div>
    </div>
  );
}

import type { ButtonHTMLAttributes, ReactNode } from "react";
import { AlertTriangle, CheckCircle2, Info, ShieldAlert } from "lucide-react";

export function PageTitle({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div>
      <h1 className="text-2xl font-bold tracking-tight md:text-3xl">{title}</h1>
      <p className="mt-2 max-w-3xl text-sm leading-6 text-muted">{children}</p>
    </div>
  );
}

export function Card({
  title,
  subtitle,
  action,
  loading,
  children,
}: {
  title: string;
  subtitle?: string;
  action?: ReactNode;
  loading?: boolean;
  children: ReactNode;
}) {
  return (
    <section
      aria-busy={loading}
      className="min-w-0 rounded-xl border border-line bg-card p-5"
    >
      <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="font-semibold">{title}</h2>
          {subtitle && <p className="mt-1 text-xs leading-5 text-muted">{subtitle}</p>}
        </div>
        {action}
      </div>
      <div className={loading ? "opacity-60 transition-opacity" : ""}>{children}</div>
    </section>
  );
}

export function Stats({ children }: { children: ReactNode }) {
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {children}
    </div>
  );
}

export function Stat({
  label,
  value,
  note,
}: {
  label: string;
  value: ReactNode;
  note?: ReactNode;
}) {
  return (
    <div className="rounded-xl border border-line bg-card p-5">
      <p className="text-sm text-muted">{label}</p>
      <p className="mt-3 text-3xl font-semibold tracking-tight">{value}</p>
      {note && <p className="mt-2 text-xs leading-5 text-muted">{note}</p>}
    </div>
  );
}

export function Notice({
  kind = "info",
  children,
}: {
  kind?: "info" | "warning" | "error";
  children: ReactNode;
}) {
  const Icon = kind === "info" ? Info : AlertTriangle;
  const tone = {
    info: "border-line bg-panel",
    warning: "border-[#fbb315]/40 bg-[#fbb315]/10",
    error: "border-brand-light bg-brand/25",
  }[kind];
  return (
    <div
      role={kind === "error" ? "alert" : undefined}
      className={`flex gap-3 rounded-lg border p-3 text-sm leading-6 ${tone}`}
    >
      <Icon size={18} aria-hidden className="mt-0.5 shrink-0" />
      <div>{children}</div>
    </div>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="py-8 text-center text-sm text-muted">{children}</p>;
}

export function Button({
  primary,
  className = "",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { primary?: boolean }) {
  return (
    <button
      type="button"
      className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-medium transition disabled:cursor-not-allowed disabled:opacity-50 ${
        primary
          ? "bg-brand hover:bg-brand-light"
          : "border border-line bg-panel hover:border-brand-light"
      } ${className}`}
      {...props}
    />
  );
}

export function Select<T extends string>({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: T;
  options: { value: T; label: string }[];
  onChange: (value: T) => void;
}) {
  return (
    <label className="flex items-center gap-2 text-sm text-muted">
      {label}
      <select
        value={value}
        onChange={(event) => onChange(event.target.value as T)}
        className="rounded-lg border border-line bg-panel px-3 py-2 text-ink"
      >
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </label>
  );
}

export function Verdict({ type }: { type: string | null }) {
  return type ? (
    <span className="inline-flex items-center gap-1.5 rounded-full bg-brand px-2.5 py-0.5 text-xs font-medium">
      <ShieldAlert size={13} aria-hidden /> {type}
    </span>
  ) : (
    <span className="inline-flex items-center gap-1.5 rounded-full border border-line px-2.5 py-0.5 text-xs text-muted">
      <CheckCircle2 size={13} aria-hidden /> Normal
    </span>
  );
}

export function Table({
  caption,
  head,
  children,
}: {
  caption: string;
  head: { label: string; numeric?: boolean }[];
  children: ReactNode;
}) {
  return (
    // Focusable, so that keyboard users can scroll wide tables.
    <div
      className="overflow-x-auto"
      role="region"
      aria-label={caption}
      tabIndex={0}
    >
      <table className="w-full text-left text-sm tabular-nums">
        <caption className="sr-only">{caption}</caption>
        <thead>
          <tr className="border-b border-line text-xs text-muted">
            {head.map(({ label, numeric }) => (
              <th
                key={label}
                scope="col"
                className={`whitespace-nowrap px-3 py-2 font-medium ${numeric ? "text-right" : ""}`}
              >
                {label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="[&_td]:px-3 [&_td]:py-2.5 [&_tr]:border-b [&_tr]:border-line/50">
          {children}
        </tbody>
      </table>
    </div>
  );
}

/** Horizontal bars with the value beside each one, so no tooltip is needed. */
export function BarList({
  items,
  format = (value) => value.toLocaleString("en-US"),
}: {
  items: { label: string; hint?: string; value: number }[];
  format?: (value: number) => string;
}) {
  const largest = Math.max(...items.map((item) => item.value), Number.EPSILON);
  return (
    <ul className="space-y-3">
      {items.map((item) => (
        <li
          key={item.label}
          className="grid grid-cols-[min(42%,11rem)_1fr_3.5rem] items-center gap-3 text-sm"
        >
          <span>
            {item.label}
            {item.hint && <span className="block text-xs text-muted">{item.hint}</span>}
          </span>
          <span aria-hidden className="h-3">
            <span
              className="block h-full rounded-r bg-series-1"
              style={{ width: `${(item.value / largest) * 100}%` }}
            />
          </span>
          <span className="text-right tabular-nums">{format(item.value)}</span>
        </li>
      ))}
    </ul>
  );
}

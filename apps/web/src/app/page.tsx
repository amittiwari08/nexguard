
"use client";

import { useRef, useState, type ChangeEvent } from "react";
import {
  Activity,
  AlertTriangle,
  ArrowDownRight,
  ArrowUpRight,
  Bell,
  CheckCircle2,
  ChevronDown,
  Clock3,
  Database,
  FileText,
  LayoutDashboard,
  Menu,
  Search,
  Server,
  ShieldAlert,
  ShieldCheck,
  Upload,
  Wifi,
  X,
  Zap,
  RefreshCw,
  FileSpreadsheet,
} from "lucide-react";

// ======================================================
// CONFIGURATION
// ======================================================

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

const MAX_UPLOAD_SIZE = 25 * 1024 * 1024;

// ======================================================
// TYPES
// ======================================================

interface UploadResult {
  status: string;
  filename: string;
  row_count: number;
  column_count: number;
  columns: string[];
  storage: string;
  message: string;
}

type UploadState = "idle" | "selected" | "uploading" | "success" | "error";

// ======================================================
// NAVIGATION
// ======================================================

const navigation = [
  { name: "Overview", icon: LayoutDashboard },
  { name: "Network Traffic", icon: Activity },
  { name: "Attack Forecast", icon: ShieldAlert },
  { name: "Incidents", icon: AlertTriangle },
  { name: "Devices", icon: Server },
  { name: "Data Sources", icon: Database },
  { name: "Reports", icon: FileText },
];

// ======================================================
// DASHBOARD SAMPLE DATA
// All values below are illustrative, not live results.
// ======================================================

const stats = [
  {
    title: "Network Events",
    value: "24,891",
    change: "+12.4%",
    note: "Sample event volume",
    icon: Activity,
    direction: "up",
  },
  {
    title: "Threats Detected",
    value: "18",
    change: "Demo data",
    note: "Sample threat count",
    icon: ShieldAlert,
    direction: "down",
  },
  {
    title: "High Risk Alerts",
    value: "04",
    change: "Demo data",
    note: "Sample alerts",
    icon: AlertTriangle,
    direction: "up",
  },
  {
    title: "Forecast Engine",
    value: "Offline",
    change: "Not connected",
    note: "AI integration pending",
    icon: Zap,
    direction: "none",
  },
];

const events = [
  {
    id: "EVT-1042",
    source: "192.168.1.104",
    activity: "Unusual connection pattern",
    severity: "High",
    time: "2 min ago",
  },
  {
    id: "EVT-1039",
    source: "10.0.0.28",
    activity: "Repeated authentication failures",
    severity: "Medium",
    time: "8 min ago",
  },
  {
    id: "EVT-1035",
    source: "192.168.1.56",
    activity: "Abnormal outbound traffic",
    severity: "High",
    time: "14 min ago",
  },
  {
    id: "EVT-1028",
    source: "10.0.0.91",
    activity: "Unusual port activity",
    severity: "Low",
    time: "21 min ago",
  },
];

const bars = [
  32, 45, 37, 57, 48, 66, 55, 72,
  49, 62, 77, 60, 68, 83, 58, 70,
  88, 66, 75, 91, 68, 80, 72, 96,
];

// ======================================================
// MAIN COMPONENT
// ======================================================

export default function Home() {
  const [activePage, setActivePage] = useState("Overview");
  const [range, setRange] = useState("24H");
  const [mobileMenu, setMobileMenu] = useState(false);

  // File upload states
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [uploadState, setUploadState] = useState<UploadState>("idle");
  const [uploadMessage, setUploadMessage] = useState("");
  const [uploadResult, setUploadResult] = useState<UploadResult | null>(null);

  const fileRef = useRef<HTMLInputElement>(null);

  // ====================================================
  // FILE SELECTION
  // ====================================================

  function handleFileChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];

    if (!file) return;

    setUploadResult(null);
    setUploadMessage("");

    if (!file.name.toLowerCase().endsWith(".csv")) {
      setSelectedFile(null);
      setUploadState("error");
      setUploadMessage("Invalid file. Please select a CSV file.");
      event.target.value = "";
      return;
    }

    if (file.size === 0) {
      setSelectedFile(null);
      setUploadState("error");
      setUploadMessage("The selected file is empty.");
      event.target.value = "";
      return;
    }

    if (file.size > MAX_UPLOAD_SIZE) {
      setSelectedFile(null);
      setUploadState("error");
      setUploadMessage("File size exceeds the 25 MB limit.");
      event.target.value = "";
      return;
    }

    setSelectedFile(file);
    setUploadState("selected");
    setUploadMessage("File selected successfully. Ready to upload.");
  }

  // ====================================================
  // CSV UPLOAD - CONNECTED TO FASTAPI
  // ====================================================

  async function handleUpload() {
    if (!selectedFile) {
      setUploadState("error");
      setUploadMessage("Please select a CSV file first.");
      return;
    }

    setUploadState("uploading");
    setUploadMessage("Uploading CSV to NexGuard backend...");
    setUploadResult(null);

    try {
      const formData = new FormData();
      formData.append("file", selectedFile);

      const response = await fetch(
        `${API_BASE_URL}/api/v1/ingest/csv`,
        {
          method: "POST",
          body: formData,
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          typeof data?.detail === "string"
            ? data.detail
            : "CSV upload failed."
        );
      }

      setUploadResult(data as UploadResult);
      setUploadState("success");
      setUploadMessage("CSV successfully validated by NexGuard API.");

    } catch (error) {
      setUploadState("error");

      if (error instanceof TypeError) {
        setUploadMessage(
          "Cannot connect to NexGuard backend. Check whether FastAPI is running."
        );
      } else {
        setUploadMessage(
          error instanceof Error
            ? error.message
            : "Something went wrong during upload."
        );
      }
    }
  }

  // ====================================================
  // RESET UPLOAD
  // ====================================================

  function resetUpload() {
    setSelectedFile(null);
    setUploadResult(null);
    setUploadMessage("");
    setUploadState("idle");

    if (fileRef.current) {
      fileRef.current.value = "";
    }
  }

  // ====================================================
  // RENDER
  // ====================================================

  return (
    <main className="min-h-screen bg-[#071426] text-[#F5F1E8]">

      {/* ==================================================
          SIDEBAR
      ================================================== */}

      <aside
        className={`fixed inset-y-0 left-0 z-50 flex w-[250px]
        flex-col border-r border-white/[0.07] bg-[#0A1B33]
        transition-transform duration-200
        ${mobileMenu ? "translate-x-0" : "-translate-x-full"}
        lg:translate-x-0`}
      >

        {/* BRAND */}

        <div className="flex h-[76px] items-center justify-between
          border-b border-white/[0.07] px-6">

          <div className="flex items-center gap-3">

            <div className="flex h-10 w-10 items-center justify-center
              rounded-xl bg-[#8F1D2D] text-[#F5F1E8]">

              <ShieldCheck size={23} />

            </div>

            <div>
              <h1 className="text-lg font-bold tracking-wide">
                NexGuard
              </h1>

              <p className="text-[10px] tracking-[2px] text-[#A9B5C6]">
                INTELLIGENCE PLATFORM
              </p>
            </div>

          </div>

          <button
            className="text-[#A9B5C6] lg:hidden"
            onClick={() => setMobileMenu(false)}
            aria-label="Close menu"
          >
            <X size={20} />
          </button>

        </div>

        {/* NAVIGATION */}

        <div className="px-4 pt-7">

          <p className="mb-3 px-3 text-[10px] font-semibold
            tracking-[2px] text-[#8494AA]">
            WORKSPACE
          </p>

          <nav className="space-y-1">

            {navigation.map((item) => {
              const Icon = item.icon;
              const active = activePage === item.name;

              return (
                <button
                  key={item.name}
                  onClick={() => {
                    setActivePage(item.name);
                    setMobileMenu(false);
                  }}
                  className={`flex w-full items-center gap-3 rounded-lg
                    border-l-2 px-3 py-3 text-left text-sm transition
                    ${
                      active
                        ? "border-[#B52B3D] bg-[#8F1D2D]/25 text-[#F5F1E8]"
                        : "border-transparent text-[#A9B5C6] hover:bg-white/[0.04] hover:text-[#F5F1E8]"
                    }`}
                >

                  <Icon
                    size={18}
                    className={active ? "text-[#D34A59]" : ""}
                  />

                  {item.name}

                  {item.name === "Incidents" && (
                    <span className="ml-auto rounded-full
                      bg-[#8F1D2D] px-2 py-0.5 text-[10px] text-white">
                      4
                    </span>
                  )}

                </button>
              );
            })}

          </nav>
        </div>

        {/* SYSTEM STATUS */}

        <div className="mt-auto p-4">

          <div className="rounded-xl border border-[#8F1D2D]/30
            bg-[#143252] p-4">

            <div className="flex items-center gap-2 text-[#D34A59]">
              <Wifi size={16} />

              <span className="text-xs font-semibold">
                DEVELOPMENT ENVIRONMENT
              </span>
            </div>

            <p className="mt-3 text-xs leading-5 text-[#A9B5C6]">
              Sample security data is displayed. Live telemetry
              integration is not connected yet.
            </p>

            <div className="mt-4 flex items-center gap-2">
              <span className="h-2 w-2 rounded-full bg-[#B52B3D]" />

              <span className="text-[11px] text-[#A9B5C6]">
                Frontend operational
              </span>
            </div>

          </div>
        </div>

      </aside>

      {/* MOBILE OVERLAY */}

      {mobileMenu && (
        <button
          className="fixed inset-0 z-40 bg-black/60 lg:hidden"
          onClick={() => setMobileMenu(false)}
          aria-label="Close navigation overlay"
        />
      )}

      {/* ==================================================
          MAIN CONTENT
      ================================================== */}

      <div className="min-h-screen lg:ml-[250px]">

        {/* HEADER */}

        <header
          className="sticky top-0 z-30 flex h-[76px]
          items-center justify-between border-b border-white/[0.07]
          bg-[#09172B]/95 px-5 backdrop-blur-xl lg:px-8"
        >

          <div className="flex items-center gap-3">

            <button
              onClick={() => setMobileMenu(true)}
              className="text-[#A9B5C6] lg:hidden"
              aria-label="Open navigation"
            >
              <Menu size={22} />
            </button>

            <div>
              <p className="text-sm font-medium">{activePage}</p>

              <p className="text-[11px] text-[#8494AA]">
                Security Intelligence / {activePage}
              </p>
            </div>

          </div>

          <div className="flex items-center gap-3">

            <div className="hidden items-center gap-2 rounded-lg
              border border-white/[0.08] bg-[#102744] px-3 py-2
              text-xs text-[#8494AA] md:flex">

              <Search size={15} />
              Search...

              <span className="ml-5 rounded border border-white/10 px-1.5 py-0.5">
                Ctrl K
              </span>

            </div>

            <button
              className="relative rounded-lg border border-white/[0.08]
                p-2.5 text-[#A9B5C6] hover:bg-white/[0.05]"
              aria-label="Notifications"
            >
              <Bell size={18} />

              <span className="absolute right-2 top-2 h-1.5 w-1.5
                rounded-full bg-[#B52B3D]" />
            </button>

            <div className="flex items-center gap-2 border-l
              border-white/[0.08] pl-3">

              <div className="flex h-9 w-9 items-center justify-center
                rounded-full bg-[#8F1D2D] text-sm font-semibold text-white">
                A
              </div>

              <div className="hidden sm:block">
                <p className="text-xs font-medium">Administrator</p>

                <p className="text-[10px] text-[#8494AA]">
                  Demo workspace
                </p>
              </div>

              <ChevronDown size={15} className="text-[#8494AA]" />

            </div>

          </div>

        </header>

        {/* ==================================================
            DASHBOARD
        ================================================== */}

        <div className="mx-auto max-w-[1600px] space-y-7 p-5 lg:p-8">

          {/* PAGE TITLE */}

          <section className="flex flex-col justify-between gap-4
            md:flex-row md:items-center">

            <div>

              <div className="flex items-center gap-2 text-[#D34A59]">

                <span className="h-1.5 w-1.5 rounded-full bg-[#B52B3D]" />

                <span className="text-[10px] font-semibold tracking-[2px]">
                  CYBERSECURITY COMMAND CENTRE
                </span>

              </div>

              <h2 className="mt-3 text-2xl font-bold tracking-tight
                md:text-3xl">
                Security Overview
              </h2>

              <p className="mt-2 text-sm text-[#A9B5C6]">
                Monitor network behaviour and potential security threats.
              </p>

            </div>

            <div className="flex flex-wrap gap-3">

              {/* HIDDEN FILE INPUT */}

              <input
                ref={fileRef}
                type="file"
                accept=".csv,text/csv"
                className="hidden"
                onChange={handleFileChange}
              />

              {/* UPLOAD SELECT BUTTON */}

              <button
                onClick={() => fileRef.current?.click()}
                disabled={uploadState === "uploading"}
                className="flex items-center gap-2 rounded-lg
                  border border-white/10 bg-[#102744] px-4 py-2.5
                  text-xs font-medium text-[#F5F1E8] transition
                  hover:border-[#B52B3D] hover:bg-[#143252]
                  disabled:cursor-not-allowed disabled:opacity-50"
              >

                <Upload size={15} />
                Upload Network Data

              </button>

              {/* FORECAST BUTTON */}

              <button
                disabled
                title="AI forecast integration is not available yet."
                className="flex cursor-not-allowed items-center gap-2
                  rounded-lg bg-[#8F1D2D] px-4 py-2.5
                  text-xs font-bold text-[#F5F1E8] opacity-70"
              >

                <Zap size={15} />
                AI Forecast · Coming Soon

              </button>

            </div>

          </section>

          {/* DEMO NOTICE */}

          <div className="flex items-center gap-3 rounded-lg
            border border-[#B52B3D]/20 bg-[#8F1D2D]/10 p-3">

            <CheckCircle2 size={17} className="shrink-0 text-[#D34A59]" />

            <p className="text-xs text-[#A9B5C6]">
              Development environment: sample dashboard metrics only.
              No live company network is connected.
            </p>

          </div>

          {/* ==================================================
              CSV UPLOAD AND BACKEND RESPONSE
          ================================================== */}

          {(selectedFile || uploadMessage || uploadResult) && (

            <section className="space-y-4 rounded-xl border
              border-[#8F1D2D]/30 bg-[#8F1D2D]/10 p-5">

              <div className="flex flex-wrap items-center justify-between gap-3">

                <div>
                  <h3 className="text-sm font-semibold text-[#F5F1E8]">
                    Network Data Upload
                  </h3>

                  <p className="mt-1 text-xs text-[#A9B5C6]">
                    CSV validation through NexGuard API
                  </p>
                </div>

                {uploadState === "success" && (
                  <span className="flex items-center gap-1.5
                    rounded-full bg-[#8F1D2D] px-3 py-1.5
                    text-[10px] font-semibold text-white">
                    <CheckCircle2 size={13} />
                    VALIDATED
                  </span>
                )}

              </div>

              {/* FILE INFORMATION */}

              {selectedFile && (

                <div className="flex flex-col justify-between gap-4
                  rounded-lg border border-white/[0.07] bg-[#102744]
                  p-4 sm:flex-row sm:items-center">

                  <div className="flex items-center gap-3">

                    <div className="rounded-lg bg-[#8F1D2D]/30 p-3
                      text-[#D34A59]">
                      <FileSpreadsheet size={22} />
                    </div>

                    <div>
                      <p className="break-all text-sm font-medium">
                        {selectedFile.name}
                      </p>

                      <p className="mt-1 text-xs text-[#8494AA]">
                        {(selectedFile.size / 1024).toFixed(2)} KB
                        {" · "}CSV file
                      </p>
                    </div>

                  </div>

                  <div className="flex flex-wrap gap-2">

                    <button
                      onClick={resetUpload}
                      disabled={uploadState === "uploading"}
                      className="rounded-lg border border-white/10
                        px-3 py-2 text-xs text-[#A9B5C6]
                        hover:bg-white/[0.05] disabled:opacity-50"
                    >
                      Remove
                    </button>

                    <button
                      onClick={handleUpload}
                      disabled={
                        uploadState === "uploading" ||
                        uploadState === "success"
                      }
                      className="flex items-center gap-2 rounded-lg
                        bg-[#8F1D2D] px-5 py-2.5 text-xs
                        font-semibold text-white transition
                        hover:bg-[#B52B3D] disabled:cursor-not-allowed
                        disabled:opacity-50"
                    >

                      {uploadState === "uploading" ? (
                        <>
                          <RefreshCw size={14} className="animate-spin" />
                          Uploading...
                        </>
                      ) : uploadState === "success" ? (
                        <>
                          <CheckCircle2 size={14} />
                          Validated
                        </>
                      ) : (
                        <>
                          <Upload size={14} />
                          Upload to NexGuard
                        </>
                      )}

                    </button>

                  </div>

                </div>

              )}

              {/* UPLOAD MESSAGE */}

              {uploadMessage && (

                <div
                  role="status"
                  aria-live="polite"
                  className={`rounded-lg border p-3 text-xs ${
                    uploadState === "error"
                      ? "border-red-500/30 bg-red-500/10 text-red-300"
                      : uploadState === "success"
                        ? "border-[#B52B3D]/30 bg-[#8F1D2D]/20 text-[#F5F1E8]"
                        : "border-white/10 bg-[#102744] text-[#A9B5C6]"
                  }`}
                >
                  {uploadMessage}
                </div>

              )}

              {/* BACKEND RESULT */}

              {uploadResult && (

                <div className="space-y-4 rounded-lg
                  border border-white/[0.07] bg-[#102744] p-5">

                  <div className="flex items-center gap-2">
                    <CheckCircle2 size={18} className="text-[#D34A59]" />

                    <h3 className="text-sm font-semibold">
                      Backend Validation Successful
                    </h3>
                  </div>

                  {/* RESULT STATISTICS */}

                  <div className="grid grid-cols-2 gap-4">

                    <div className="rounded-lg bg-[#071426] p-4">
                      <p className="text-xs text-[#A9B5C6]">
                        Total Records
                      </p>

                      <p className="mt-2 text-2xl font-bold">
                        {uploadResult.row_count.toLocaleString()}
                      </p>
                    </div>

                    <div className="rounded-lg bg-[#071426] p-4">
                      <p className="text-xs text-[#A9B5C6]">
                        Total Columns
                      </p>

                      <p className="mt-2 text-2xl font-bold">
                        {uploadResult.column_count}
                      </p>
                    </div>

                  </div>

                  {/* COLUMN INFORMATION */}

                  <div>
                    <p className="mb-3 text-xs font-medium text-[#A9B5C6]">
                      DETECTED CSV COLUMNS
                    </p>

                    <div className="flex flex-wrap gap-2">

                      {uploadResult.columns.map((column) => (

                        <span
                          key={column}
                          className="rounded-md border border-white/[0.07]
                            bg-[#071426] px-3 py-1.5 text-xs text-[#F5F1E8]"
                        >
                          {column}
                        </span>

                      ))}

                    </div>
                  </div>

                  {/* STORAGE STATUS */}

                  <div className="border-t border-white/[0.07] pt-3">
                    <p className="text-xs text-[#A9B5C6]">
                      Storage status:
                      <span className="ml-2 text-[#D34A59]">
                        {uploadResult.storage}
                      </span>
                    </p>

                    <p className="mt-2 text-[11px] text-[#8494AA]">
                      {uploadResult.message}
                    </p>
                  </div>

                </div>

              )}

            </section>

          )}

          {/* ==================================================
              STATISTICS
          ================================================== */}

          <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">

            {stats.map((stat) => {
              const Icon = stat.icon;

              return (

                <div
                  key={stat.title}
                  className="rounded-xl border border-white/[0.07]
                    bg-[#102744] p-5 transition
                    hover:border-[#8F1D2D]/60"
                >

                  <div className="flex items-center justify-between">

                    <p className="text-xs text-[#A9B5C6]">
                      {stat.title}
                    </p>

                    <div className="rounded-lg bg-[#8F1D2D]/30
                      p-2 text-[#D34A59]">
                      <Icon size={18} />
                    </div>

                  </div>

                  <h3 className="mt-5 text-3xl font-bold tracking-tight">
                    {stat.value}
                  </h3>

                  <div className="mt-3 flex flex-wrap items-center gap-2">

                    {stat.direction === "up" && (
                      <ArrowUpRight size={13} className="text-[#D34A59]" />
                    )}

                    {stat.direction === "down" && (
                      <ArrowDownRight size={13} className="text-[#A9B5C6]" />
                    )}

                    <span className="text-[11px] text-[#D34A59]">
                      {stat.change}
                    </span>

                    <span className="text-[10px] text-[#8494AA]">
                      {stat.note}
                    </span>

                  </div>

                </div>

              );
            })}

          </section>

          {/* ==================================================
              NETWORK ACTIVITY AND THREAT INTELLIGENCE
          ================================================== */}

          <section className="grid grid-cols-1 gap-5 xl:grid-cols-3">

            {/* NETWORK ACTIVITY */}

            <div className="rounded-xl border border-white/[0.07]
              bg-[#102744] p-5 xl:col-span-2">

              <div className="flex flex-wrap items-center justify-between gap-3">

                <div>
                  <h3 className="text-sm font-semibold">
                    Network Activity
                  </h3>

                  <p className="mt-1 text-xs text-[#8494AA]">
                    Network events · Sample data
                  </p>
                </div>

                <div className="flex gap-1 rounded-lg bg-[#071426] p-1">

                  {["1H", "24H", "7D"].map((item) => (

                    <button
                      key={item}
                      onClick={() => setRange(item)}
                      className={`rounded-md px-3 py-1.5 text-[10px]
                        font-semibold transition ${
                          range === item
                            ? "bg-[#8F1D2D] text-white"
                            : "text-[#A9B5C6] hover:text-white"
                        }`}
                    >
                      {item}
                    </button>

                  ))}

                </div>

              </div>

              <div className="mt-7 flex items-end justify-between">

                <div>
                  <p className="text-3xl font-bold">24,891</p>

                  <p className="mt-1 text-[11px] text-[#8494AA]">
                    Illustrative events in selected period
                  </p>
                </div>

                <div className="flex items-center gap-2 text-xs text-[#D34A59]">
                  <Activity size={15} />
                  Sample activity
                </div>

              </div>

              <div className="mt-7 flex h-[185px] items-end gap-1.5
                border-b border-white/[0.07] pb-1 sm:gap-2">

                {bars.map((height, index) => (

                  <div
                    key={index}
                    className="group relative flex-1 rounded-t-sm
                      transition hover:brightness-125"
                    style={{
                      height: `${height}%`,
                      background: "linear-gradient(to top, #681421, #B52B3D)",
                    }}
                    title={`Sample activity ${height}`}
                  />

                ))}

              </div>

              <div className="mt-3 flex justify-between
                text-[10px] text-[#8494AA]">
                <span>00:00</span>
                <span>06:00</span>
                <span>12:00</span>
                <span>18:00</span>
                <span>23:59</span>
              </div>

            </div>

            {/* AI THREAT INTELLIGENCE */}

            <div className="rounded-xl border border-white/[0.07]
              bg-[#102744] p-5">

              <div className="flex items-center gap-2">

                <div className="rounded-lg bg-[#8F1D2D]/30
                  p-2 text-[#D34A59]">
                  <ShieldCheck size={18} />
                </div>

                <h3 className="text-sm font-semibold">
                  AI Threat Intelligence
                </h3>

              </div>

              <div className="mt-6 rounded-xl border
                border-[#B52B3D]/30 bg-[#8F1D2D]/15 p-4">

                <div className="flex items-center justify-between">
                  <span className="text-[11px] text-[#A9B5C6]">
                    Highest demo risk
                  </span>

                  <span className="rounded-full bg-[#8F1D2D]
                    px-2.5 py-1 text-[10px] font-semibold text-white">
                    ELEVATED
                  </span>
                </div>

                <p className="mt-4 text-2xl font-bold text-[#D34A59]">
                  72/100
                </p>

                <p className="mt-2 text-xs leading-5 text-[#A9B5C6]">
                  Illustrative risk score for a suspicious network
                  behaviour scenario.
                </p>

              </div>

              <div className="mt-5 space-y-4">

                {[
                  { label: "Reconnaissance", value: 80, status: "Observed" },
                  { label: "Access anomalies", value: 55, status: "Under review" },
                  { label: "Attack progression", value: 20, status: "Not confirmed" },
                ].map((item) => (

                  <div key={item.label}>

                    <div className="mb-2 flex justify-between gap-2 text-xs">

                      <span className="text-[#A9B5C6]">
                        {item.label}
                      </span>

                      <span className="text-[#F5F1E8]">
                        {item.status}
                      </span>

                    </div>

                    <div className="h-1.5 rounded-full bg-[#071426]">

                      <div
                        className="h-full rounded-full bg-[#B52B3D]"
                        style={{ width: `${item.value}%` }}
                      />

                    </div>

                  </div>

                ))}

              </div>

              <p className="mt-5 border-t border-white/[0.07]
                pt-4 text-[10px] leading-5 text-[#8494AA]">
                Forecast engine is not connected yet. These are demonstration
                values, not actual model predictions.
              </p>

            </div>

          </section>

          {/* ==================================================
              RECENT SECURITY EVENTS
          ================================================== */}

          <section className="overflow-hidden rounded-xl
            border border-white/[0.07] bg-[#102744]">

            <div className="flex flex-wrap items-center justify-between
              gap-3 border-b border-white/[0.07] p-5">

              <div>
                <h3 className="text-sm font-semibold">
                  Recent Security Events
                </h3>

                <p className="mt-1 text-xs text-[#8494AA]">
                  Sample security event records
                </p>
              </div>

              <button
                onClick={() => setActivePage("Incidents")}
                className="text-xs text-[#D34A59] hover:text-[#F06469]"
              >
                View all events →
              </button>

            </div>

            <div className="overflow-x-auto">

              <table className="w-full min-w-[650px] text-left">

                <thead>
                  <tr className="border-b border-white/[0.07]
                    text-[10px] tracking-wide text-[#8494AA]">

                    <th className="px-5 py-4">EVENT ID</th>
                    <th className="px-5 py-4">SOURCE IP</th>
                    <th className="px-5 py-4">ACTIVITY</th>
                    <th className="px-5 py-4">SEVERITY</th>
                    <th className="px-5 py-4">TIME</th>

                  </tr>
                </thead>

                <tbody>

                  {events.map((event) => (

                    <tr
                      key={event.id}
                      className="border-b border-white/[0.04]
                        text-xs transition hover:bg-white/[0.025]"
                    >

                      <td className="px-5 py-4 font-mono text-[#A9B5C6]">
                        {event.id}
                      </td>

                      <td className="px-5 py-4 font-mono text-[#F5F1E8]">
                        {event.source}
                      </td>

                      <td className="px-5 py-4 text-[#A9B5C6]">
                        {event.activity}
                      </td>

                      <td className="px-5 py-4">

                        <span
                          className={`rounded-full px-2.5 py-1
                            text-[10px] font-semibold ${
                              event.severity === "High"
                                ? "bg-[#8F1D2D]/40 text-[#F06469]"
                                : event.severity === "Medium"
                                  ? "bg-[#B52B3D]/20 text-[#E4A0A6]"
                                  : "bg-[#143252] text-[#A9B5C6]"
                            }`}
                        >
                          {event.severity}
                        </span>

                      </td>

                      <td className="px-5 py-4 text-[#8494AA]">
                        {event.time}
                      </td>

                    </tr>

                  ))}

                </tbody>

              </table>

            </div>

          </section>

          {/* FOOTER */}

          <footer className="flex flex-col justify-between gap-2
            border-t border-white/[0.07] py-5 text-[10px]
            text-[#8494AA] sm:flex-row">

            <span>
              © 2026 NexGuard. AI-powered security intelligence.
            </span>

            <span className="flex items-center gap-2">
              <Clock3 size={12} />
              Development preview · Demo data
            </span>

          </footer>

        </div>

      </div>

    </main>
  );
}

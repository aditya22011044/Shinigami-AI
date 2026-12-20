import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  AlertCircle,
  ArrowUpRight,
  Check,
  Cpu,
  History,
  Image as ImageIcon,
  Microscope,
  Play,
  Radio,
  ScanSearch,
  SlidersHorizontal,
  Sparkles,
  Upload,
  Video as VideoIcon,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import shiniEyeImg from "@images/shini_eye.png";
import { api, resolveApiAssetUrl } from "@/services/api";
import { videoApi } from "@/services/videoApi";
import type { VideoAssessmentLabel } from "@/types/video";
import {
  CheckBadge,
  EmptyState,
  ErrorState,
  GlassCard,
  GradientButton,
  LoadingSkeleton,
  SectionHeader,
  StatusPill,
} from "@/components/shared/UIPrimitives";
import { formatLocalDateTime, formatPercent, getAssessmentMeta } from "@/utils/format";

export const DashboardPage: React.FC = () => {
  const navigate = useNavigate();
  const [range, setRange] = useState<"7d" | "30d" | "all">("30d");
  const [mediaFilter, setMediaFilter] = useState<"all" | "images" | "videos">("all");

  const { data: dashboard, isLoading, isError, refetch } = useQuery({
    queryKey: ["dashboard", range],
    queryFn: () => api.getDashboard(range),
    refetchInterval: 15000,
  });

  const { data: videoDashboard, isLoading: videoLoading } = useQuery({
    queryKey: ["video-dashboard"],
    queryFn: () => videoApi.getDashboard(),
    refetchInterval: 20000,
  });

  const { data: health } = useQuery({
    queryKey: ["health"],
    queryFn: api.getHealth,
    staleTime: 20000,
  });

  const distributionData = dashboard
    ? [
        { name: "AI-Generated", value: dashboard.likely_ai_generated, color: "#EF4444" },
        { name: "Authentic", value: dashboard.likely_authentic, color: "#8E95A2" },
        { name: "Inconclusive", value: dashboard.inconclusive, color: "#F5B81C" },
      ].filter((d) => d.value > 0)
    : [];

  const videoDistributionData = videoDashboard
    ? [
        { name: "Likely Authentic", value: videoDashboard.likely_authentic, color: "#34D399" },
        { name: "Likely Deepfake", value: videoDashboard.likely_deepfake, color: "#EF4444" },
        { name: "Likely AI-Generated", value: videoDashboard.likely_ai_generated, color: "#F43F5E" },
        { name: "Inconclusive", value: videoDashboard.inconclusive, color: "#F5B81C" },
      ].filter((d) => d.value > 0)
    : [];

  const totalImages = dashboard?.total_completed ?? 0;
  const totalVideos = videoDashboard?.total_videos_analyzed ?? 0;
  const flaggedPct = dashboard?.percentages?.likely_ai_generated ?? 0;

  const videoAssessmentLabel = (assessment?: string | null): VideoAssessmentLabel => {
    if (
      assessment === "likely_authentic" ||
      assessment === "likely_deepfake" ||
      assessment === "likely_ai_generated" ||
      assessment === "likely_facially_manipulated" ||
      assessment === "inconclusive"
    ) {
      return assessment;
    }
    if (assessment === "inconclusive_review_recommended") return "inconclusive";
    return "inconclusive";
  };

  return (
    <div className="space-y-6">
      {/* Shinigami Eye Overview Hero Banner */}
      <section className="relative overflow-hidden rounded-[22px] border border-[#23252F] bg-[#0D0E12] shadow-[0_18px_50px_rgba(0,0,0,0.55)]">
        {/* Right-side Shinigami Eye Artwork */}
        <div className="pointer-events-none absolute inset-y-0 right-0 w-full md:w-[62%] lg:w-[54%] overflow-hidden">
          <img
            src={shiniEyeImg}
            alt=""
            aria-hidden="true"
            className="w-full h-full object-cover object-center opacity-80 contrast-110 scale-105"
          />
          <div
            className="absolute inset-0"
            style={{
              background:
                "linear-gradient(90deg, #0D0E12 4%, rgba(13,14,18,0.88) 32%, rgba(13,14,18,0.35) 68%, rgba(13,14,18,0.18) 100%)",
            }}
          />
          <div
            className="absolute inset-0"
            style={{
              background:
                "linear-gradient(180deg, rgba(13,14,18,0.35) 0%, rgba(13,14,18,0) 40%, rgba(13,14,18,0.85) 100%)",
            }}
          />
        </div>

        {/* Hero Foreground Content */}
        <div className="relative z-10 p-6 sm:p-8 lg:p-9 max-w-2xl space-y-5">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-[#1C1114]/85 border border-rose-500/30 backdrop-blur-sm">
            <span className="w-2 h-2 rounded-full bg-rose-500 shadow-[0_0_8px_#EF4444]" />
            <span className="text-[10px] font-semibold tracking-[0.14em] uppercase text-rose-300 font-mono">
              {totalImages > 0
                ? `${flaggedPct}% OF IMAGES FLAGGED AI-GENERATED`
                : "FORENSIC SURVEILLANCE ACTIVE"}
            </span>
          </div>

          <div className="space-y-2">
            <div className="flex items-center gap-2.5">
              <span className="h-[1.5px] w-7 bg-rose-500/80 rounded-full" />
              <span className="text-[11px] font-semibold uppercase tracking-[0.26em] text-amber-400">
                Forensic Intelligence
              </span>
            </div>
            <h1 className="font-display font-bold text-4xl sm:text-[46px] tracking-[0.06em] gradient-text-theme leading-none uppercase drop-shadow-[0_2px_18px_rgba(245,184,28,0.18)]">
              Overview
            </h1>
            <p className="text-sm sm:text-[15px] text-[#A1A6B3] leading-relaxed max-w-xl pt-1">
              Monitor image and video authenticity investigations and forensic analysis activity.
              Nothing escapes the eye.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3 pt-1">
            <GradientButton
              icon={<ScanSearch className="w-4 h-4" />}
              onClick={() => navigate("/analysis")}
              className="px-5 py-2.5 rounded-xl"
            >
              Start New Analysis
            </GradientButton>
            <GradientButton
              variant="secondary"
              icon={<Upload className="w-4 h-4" />}
              onClick={() => navigate("/analysis")}
              className="px-4 py-2.5 rounded-xl bg-[#121317]/90 border-[#2C2F3C]"
            >
              Upload Image
            </GradientButton>
            <GradientButton
              variant="secondary"
              icon={<VideoIcon className="w-4 h-4" />}
              onClick={() => navigate("/video-analysis")}
              className="px-4 py-2.5 rounded-xl bg-[#121317]/90 border-[#2C2F3C]"
            >
              Quick Analyze Video
            </GradientButton>
          </div>
        </div>
      </section>

      {/* Filter Pills */}
      <div className="flex flex-wrap items-center gap-3">
        <div className="inline-flex items-center rounded-xl bg-[#121317] border border-[#23252F] p-1">
          {(["all", "images", "videos"] as const).map((f) => (
            <button
              key={f}
              onClick={() => setMediaFilter(f)}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-medium transition-all ${
                mediaFilter === f
                  ? "bg-[#F4F4F6] text-[#09090B] font-semibold shadow-sm"
                  : "text-[#8E93A1] hover:text-[#F4F4F6]"
              }`}
            >
              {f === "all" ? "All Media" : f === "images" ? "Images" : "Videos"}
            </button>
          ))}
        </div>
        <div className="inline-flex items-center rounded-xl bg-[#121317] border border-[#23252F] p-1">
          {(["7d", "30d", "all"] as const).map((r) => (
            <button
              key={r}
              onClick={() => setRange(r)}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-medium transition-all ${
                range === r
                  ? "bg-[#F4F4F6] text-[#09090B] font-semibold shadow-sm"
                  : "text-[#8E93A1] hover:text-[#F4F4F6]"
              }`}
            >
              {r === "7d" ? "7 Days" : r === "30d" ? "30 Days" : "All Time"}
            </button>
          ))}
        </div>
      </div>

      {isError && (
        <ErrorState
          title="Unable to reach Shinigami Backend"
          message="Verify the FastAPI server is running on http://127.0.0.1:8000."
          onRetry={() => refetch()}
        />
      )}

      {/* KPI Cards — Images */}
      {mediaFilter !== "videos" && (
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
          {isLoading ? (
            Array.from({ length: 4 }).map((_, i) => <LoadingSkeleton key={i} className="h-32" />)
          ) : (
            <>
              <GlassCard>
                <div className="flex items-start justify-between">
                  <div>
                    <span className="text-xs font-medium text-[#A1A6B3]">
                      Total Images Analyzed
                    </span>
                    <div className="text-3xl sm:text-[34px] font-bold font-mono mt-2.5 text-[#F4F4F6] leading-none">
                      {dashboard?.total_completed ?? 0}
                    </div>
                    {dashboard?.period_comparison && (
                      <span className="text-[11px] text-[#8E93A1] mt-2 inline-block font-mono">
                        {dashboard.period_comparison.change_percent >= 0 ? "+" : ""}
                        {dashboard.period_comparison.change_percent}% vs prior period
                      </span>
                    )}
                  </div>
                  <div className="w-10 h-10 rounded-xl bg-[#1A1C23] border border-[#2C2F3C] flex items-center justify-center text-[#9CA3AF]">
                    <ImageIcon className="w-4 h-4" />
                  </div>
                </div>
              </GlassCard>

              <GlassCard className="border-rose-500/25 hover:border-rose-500/45">
                <div className="flex items-start justify-between">
                  <div>
                    <span className="text-xs font-medium text-[#A1A6B3]">Likely AI-Generated</span>
                    <div className="text-3xl sm:text-[34px] font-bold font-mono mt-2.5 text-[#F4F4F6] leading-none">
                      {dashboard?.likely_ai_generated ?? 0}
                    </div>
                    <span className="text-[11px] text-rose-400 mt-2 inline-block font-mono">
                      {dashboard?.percentages?.likely_ai_generated ?? 0}% of completed
                    </span>
                  </div>
                  <div className="w-10 h-10 rounded-xl bg-rose-500/12 border border-rose-500/35 flex items-center justify-center text-rose-400">
                    <Sparkles className="w-4 h-4" />
                  </div>
                </div>
              </GlassCard>

              <GlassCard className="border-emerald-500/20 hover:border-emerald-500/40">
                <div className="flex items-start justify-between">
                  <div>
                    <span className="text-xs font-medium text-[#A1A6B3]">Likely Authentic</span>
                    <div className="text-3xl sm:text-[34px] font-bold font-mono mt-2.5 text-[#F4F4F6] leading-none">
                      {dashboard?.likely_authentic ?? 0}
                    </div>
                    <span className="text-[11px] text-[#8E93A1] mt-2 inline-block font-mono">
                      {dashboard?.percentages?.likely_authentic ?? 0}% of completed
                    </span>
                  </div>
                  <div className="w-10 h-10 rounded-xl bg-emerald-500/12 border border-emerald-500/35 flex items-center justify-center text-emerald-400">
                    <Check className="w-4 h-4" />
                  </div>
                </div>
              </GlassCard>

              <GlassCard className="border-amber-500/20 hover:border-amber-500/40">
                <div className="flex items-start justify-between">
                  <div>
                    <span className="text-xs font-medium text-[#A1A6B3]">Inconclusive</span>
                    <div className="text-3xl sm:text-[34px] font-bold font-mono mt-2.5 text-[#F4F4F6] leading-none">
                      {dashboard?.inconclusive ?? 0}
                    </div>
                    <span className="text-[11px] text-amber-400 mt-2 inline-block font-mono">
                      {dashboard?.percentages?.inconclusive ?? 0}% of completed
                    </span>
                  </div>
                  <div className="w-10 h-10 rounded-xl bg-amber-500/12 border border-amber-500/35 flex items-center justify-center text-amber-400">
                    <AlertCircle className="w-4 h-4" />
                  </div>
                </div>
              </GlassCard>
            </>
          )}
        </div>
      )}

      {/* KPI Cards — Video */}
      {mediaFilter !== "images" && (
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-5 gap-4">
          {videoLoading ? (
            Array.from({ length: 5 }).map((_, i) => <LoadingSkeleton key={i} className="h-32" />)
          ) : (
            <>
              <GlassCard>
                <div className="flex items-start justify-between">
                  <div>
                    <span className="text-xs font-medium text-[#A1A6B3]">
                      Total Videos Analyzed
                    </span>
                    <div className="text-3xl sm:text-[34px] font-bold font-mono mt-2.5 text-[#F4F4F6] leading-none">
                      {totalVideos}
                    </div>
                    <span className="text-[11px] text-[#8E93A1] mt-2 inline-block font-mono">
                      {videoDashboard?.videos_analyzed ?? 0} in active window
                    </span>
                  </div>
                  <div className="w-10 h-10 rounded-xl bg-[#1A1C23] border border-[#2C2F3C] flex items-center justify-center text-[#9CA3AF]">
                    <Play className="w-4 h-4" />
                  </div>
                </div>
              </GlassCard>

              <GlassCard className="border-emerald-500/20 hover:border-emerald-500/40">
                <div className="flex items-start justify-between">
                  <div>
                    <span className="text-xs font-medium text-[#A1A6B3]">
                      Likely Authentic Videos
                    </span>
                    <div className="text-3xl sm:text-[34px] font-bold font-mono mt-2.5 text-[#F4F4F6] leading-none">
                      {videoDashboard?.likely_authentic ?? 0}
                    </div>
                    <span className="text-[11px] text-[#8E93A1] mt-2 inline-block font-mono">
                      Videos
                    </span>
                  </div>
                  <div className="w-10 h-10 rounded-xl bg-emerald-500/12 border border-emerald-500/35 flex items-center justify-center text-emerald-400">
                    <Check className="w-4 h-4" />
                  </div>
                </div>
              </GlassCard>

              <GlassCard className="border-rose-500/25 hover:border-rose-500/45">
                <div className="flex items-start justify-between">
                  <div>
                    <span className="text-xs font-medium text-[#A1A6B3]">
                      Likely Deepfake Videos
                    </span>
                    <div className="text-3xl sm:text-[34px] font-bold font-mono mt-2.5 text-[#F4F4F6] leading-none">
                      {videoDashboard?.likely_deepfake ?? 0}
                    </div>
                    <span className="text-[11px] text-rose-400 mt-2 inline-block font-mono">
                      Videos
                    </span>
                  </div>
                  <div className="w-10 h-10 rounded-xl bg-rose-500/12 border border-rose-500/35 flex items-center justify-center text-rose-400">
                    <Radio className="w-4 h-4" />
                  </div>
                </div>
              </GlassCard>

              <GlassCard className="border-rose-500/25 hover:border-rose-500/45">
                <div className="flex items-start justify-between">
                  <div>
                    <span className="text-xs font-medium text-[#A1A6B3]">
                      Likely AI-Generated Videos
                    </span>
                    <div className="text-3xl sm:text-[34px] font-bold font-mono mt-2.5 text-[#F4F4F6] leading-none">
                      {videoDashboard?.likely_ai_generated ?? 0}
                    </div>
                    <span className="text-[11px] text-rose-400 mt-2 inline-block font-mono">
                      Videos
                    </span>
                  </div>
                  <div className="w-10 h-10 rounded-xl bg-rose-500/12 border border-rose-500/35 flex items-center justify-center text-rose-400">
                    <Sparkles className="w-4 h-4" />
                  </div>
                </div>
              </GlassCard>

              <GlassCard className="border-amber-500/20 hover:border-amber-500/40">
                <div className="flex items-start justify-between">
                  <div>
                    <span className="text-xs font-medium text-[#A1A6B3]">
                      Inconclusive Videos
                    </span>
                    <div className="text-3xl sm:text-[34px] font-bold font-mono mt-2.5 text-[#F4F4F6] leading-none">
                      {videoDashboard?.inconclusive ?? 0}
                    </div>
                    <span className="text-[11px] text-amber-400 mt-2 inline-block font-mono">
                      Videos
                    </span>
                  </div>
                  <div className="w-10 h-10 rounded-xl bg-amber-500/12 border border-amber-500/35 flex items-center justify-center text-amber-400">
                    <AlertCircle className="w-4 h-4" />
                  </div>
                </div>
              </GlassCard>
            </>
          )}
        </div>
      )}

      {/* Charts + System Status */}
      {mediaFilter !== "videos" && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <GlassCard className="lg:col-span-4 flex flex-col">
            <SectionHeader title="Analysis Distribution" dotColor="#EF4444" />
            {!dashboard || dashboard.total_completed === 0 ? (
              <EmptyState
                icon={<Activity className="w-5 h-5" />}
                title="No completed analyses"
                description="Run an image investigation to populate classification distribution."
                className="flex-1"
              />
            ) : (
              <div className="flex-1 flex flex-col items-center justify-center">
                <div className="relative w-full h-56">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={distributionData}
                        dataKey="value"
                        nameKey="name"
                        innerRadius={60}
                        outerRadius={84}
                        paddingAngle={3}
                      >
                        {distributionData.map((entry, idx) => (
                          <Cell key={idx} fill={entry.color} stroke="none" />
                        ))}
                      </Pie>
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#121317",
                          borderColor: "#23252F",
                          borderRadius: "12px",
                          fontSize: "12px",
                          color: "#F4F4F6",
                        }}
                      />
                    </PieChart>
                  </ResponsiveContainer>
                  <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none">
                    <span className="text-3xl font-bold font-mono text-[#F4F4F6]">
                      {dashboard.total_completed}
                    </span>
                    <span className="text-[11px] text-[#8E93A1]">Total</span>
                  </div>
                </div>
                <div className="flex flex-wrap justify-center gap-4 text-xs mt-2">
                  {distributionData.map((d) => (
                    <div key={d.name} className="flex items-center gap-1.5">
                      <span
                        className="w-2.5 h-2.5 rounded-full"
                        style={{ backgroundColor: d.color }}
                      />
                      <span className="text-[#A1A6B3]">{d.name}:</span>
                      <span className="font-mono text-[#F4F4F6]">{d.value}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </GlassCard>

          <GlassCard className="lg:col-span-5 flex flex-col">
            <SectionHeader title="Analysis Activity" dotColor="#F5B81C" />
            {!dashboard || dashboard.activity_series.length === 0 ? (
              <EmptyState
                icon={<Activity className="w-5 h-5" />}
                title="No activity in selected window"
                description="Daily investigation counts will appear here once analyses complete."
                className="flex-1"
              />
            ) : (
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={dashboard.activity_series}>
                    <defs>
                      <linearGradient id="activityFill" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#F5B81C" stopOpacity={0.38} />
                        <stop offset="95%" stopColor="#F5B81C" stopOpacity={0.0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="#23252F" vertical={false} />
                    <XAxis dataKey="date" stroke="#686D7A" fontSize={11} tickLine={false} />
                    <YAxis
                      allowDecimals={false}
                      stroke="#686D7A"
                      fontSize={11}
                      tickLine={false}
                      axisLine={false}
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "#121317",
                        borderColor: "#23252F",
                        borderRadius: "12px",
                        fontSize: "12px",
                        color: "#F4F4F6",
                      }}
                    />
                    <Area
                      type="monotone"
                      dataKey="total"
                      name="Investigations"
                      stroke="#F5B81C"
                      strokeWidth={2.5}
                      fillOpacity={1}
                      fill="url(#activityFill)"
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            )}
          </GlassCard>

          <GlassCard className="lg:col-span-3 flex flex-col">
            <SectionHeader title="System Status" dotColor="#34D399" />
            <div className="space-y-3 text-xs flex-1">
              <div className="flex items-center justify-between py-1.5 border-b border-[#23252F]/80">
                <span className="text-[#A1A6B3]">Backend API</span>
                <CheckBadge ok={Boolean(health)} text={health ? "Connected" : "Offline"} />
              </div>
              <div className="flex items-center justify-between py-1.5 border-b border-[#23252F]/80">
                <span className="text-[#A1A6B3]">Active Model</span>
                <span className="font-mono text-[#F4F4F6]">
                  {health?.active_default_model || "—"}
                </span>
              </div>
              <div className="flex items-center justify-between py-1.5 border-b border-[#23252F]/80">
                <span className="text-[#A1A6B3]">Checkpoints</span>
                <CheckBadge
                  ok={(health?.configured_models_count ?? 0) > 0}
                  text={`${health?.configured_models_count ?? 0}/3 Ready`}
                />
              </div>
              <div className="flex items-center justify-between py-1.5 border-b border-[#23252F]/80">
                <span className="text-[#A1A6B3]">Inference Device</span>
                <span className="font-mono uppercase text-amber-400 flex items-center gap-1 font-semibold">
                  <Cpu className="w-3.5 h-3.5" /> {health?.available_device || "cpu"}
                </span>
              </div>
              <div className="flex items-center justify-between py-1.5 border-b border-[#23252F]/80">
                <span className="text-[#A1A6B3]">LLM Provider</span>
                <span className="font-mono text-[#F4F4F6]">{health?.llm_provider || "disabled"}</span>
              </div>
              <div className="flex items-center justify-between py-1.5 border-b border-[#23252F]/80">
                <span className="text-[#A1A6B3]">ExifTool</span>
                <CheckBadge
                  ok={Boolean(health?.exiftool_available)}
                  text={
                    health?.exiftool_available
                      ? `v${health.exiftool_version}`
                      : "Fallback (Pillow)"
                  }
                />
              </div>
              <div className="flex items-center justify-between py-1.5">
                <span className="text-[#A1A6B3]">C2PA Verifier</span>
                <CheckBadge
                  ok={Boolean(health?.c2pa_available)}
                  text={health?.c2pa_available ? health.c2pa_verifier || "Available" : "Unavailable"}
                />
              </div>
            </div>
          </GlassCard>
        </div>
      )}

      {/* Video Analytics */}
      {mediaFilter !== "images" && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <GlassCard className="lg:col-span-3 flex flex-col">
            <SectionHeader title="Media Type Distribution" dotColor="#F5B81C" />
            {totalImages === 0 && totalVideos === 0 ? (
              <EmptyState
                icon={<Activity className="w-5 h-5" />}
                title="No media analyzed"
                description="Analyze an image or video to populate media type distribution."
                className="flex-1"
              />
            ) : (
              <div className="flex-1 flex flex-col items-center justify-center">
                <div className="relative w-full h-56">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={[
                          { name: "Images", value: totalImages, color: "#F5B81C" },
                          { name: "Videos", value: totalVideos, color: "#8E95A2" },
                        ].filter((d) => d.value > 0)}
                        dataKey="value"
                        nameKey="name"
                        innerRadius={58}
                        outerRadius={82}
                        paddingAngle={3}
                      >
                        {[
                          { name: "Images", value: totalImages, color: "#F5B81C" },
                          { name: "Videos", value: totalVideos, color: "#8E95A2" },
                        ]
                          .filter((d) => d.value > 0)
                          .map((entry, idx) => (
                            <Cell key={idx} fill={entry.color} stroke="none" />
                          ))}
                      </Pie>
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#121317",
                          borderColor: "#23252F",
                          borderRadius: "12px",
                          fontSize: "12px",
                          color: "#F4F4F6",
                        }}
                      />
                    </PieChart>
                  </ResponsiveContainer>
                  <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none">
                    <span className="text-2xl font-bold font-mono text-[#F4F4F6]">
                      {totalImages + totalVideos}
                    </span>
                    <span className="text-[11px] text-[#8E93A1]">Total Media</span>
                  </div>
                </div>
                <div className="flex flex-wrap justify-center gap-4 text-xs mt-2">
                  <div className="flex items-center gap-1.5">
                    <span
                      className="w-2.5 h-2.5 rounded-full"
                      style={{ backgroundColor: "#F5B81C" }}
                    />
                    <span className="text-[#A1A6B3]">Images:</span>
                    <span className="font-mono text-[#F4F4F6]">{totalImages}</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <span
                      className="w-2.5 h-2.5 rounded-full"
                      style={{ backgroundColor: "#8E95A2" }}
                    />
                    <span className="text-[#A1A6B3]">Videos:</span>
                    <span className="font-mono text-[#F4F4F6]">{totalVideos}</span>
                  </div>
                </div>
              </div>
            )}
          </GlassCard>

          <GlassCard className="lg:col-span-5 flex flex-col">
            <SectionHeader title="Video Classification Distribution" dotColor="#EF4444" />
            {totalVideos === 0 ? (
              <EmptyState
                icon={<VideoIcon className="w-5 h-5" />}
                title="No completed video analyses"
                description="Run a video investigation to populate the classification distribution."
                className="flex-1"
              />
            ) : (
              <div className="flex-1 flex flex-col items-center justify-center">
                <div className="relative w-full h-56">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={videoDistributionData}
                        dataKey="value"
                        nameKey="name"
                        innerRadius={58}
                        outerRadius={82}
                        paddingAngle={3}
                      >
                        {videoDistributionData.map((entry, idx) => (
                          <Cell key={idx} fill={entry.color} stroke="none" />
                        ))}
                      </Pie>
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#121317",
                          borderColor: "#23252F",
                          borderRadius: "12px",
                          fontSize: "12px",
                          color: "#F4F4F6",
                        }}
                      />
                    </PieChart>
                  </ResponsiveContainer>
                  <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none">
                    <span className="text-2xl font-bold font-mono text-[#F4F4F6]">
                      {totalVideos}
                    </span>
                    <span className="text-[11px] text-[#8E93A1]">Videos</span>
                  </div>
                </div>
                <div className="flex flex-wrap justify-center gap-4 text-xs mt-2">
                  {videoDistributionData.map((d) => (
                    <div key={d.name} className="flex items-center gap-1.5">
                      <span
                        className="w-2.5 h-2.5 rounded-full"
                        style={{ backgroundColor: d.color }}
                      />
                      <span className="text-[#A1A6B3]">{d.name}:</span>
                      <span className="font-mono text-[#F4F4F6]">{d.value}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </GlassCard>

          <GlassCard className="lg:col-span-4 flex flex-col">
            <SectionHeader title="Video Model Status" dotColor="#34D399" />
            {!videoDashboard ||
            videoDashboard.model_status.filter((m) => m.checkpoint_available).length === 0 ? (
              <EmptyState
                icon={<Cpu className="w-5 h-5" />}
                title="No video models registered"
                description="Configure a video checkpoint to enable deepfake detection."
                className="flex-1"
              />
            ) : (
              <div className="space-y-3 text-xs flex-1">
                {videoDashboard.model_status
                  .filter((m) => m.checkpoint_available)
                  .map((m) => (
                    <div
                      key={m.model_id}
                      className="flex items-center justify-between py-1.5 border-b border-[#23252F]/80"
                    >
                      <div className="min-w-0 pr-2">
                        <div className="font-mono text-[#F4F4F6] truncate">{m.display_name}</div>
                        <div className="text-[10px] text-[#686D7A] font-mono uppercase">
                          {m.architecture}
                        </div>
                      </div>
                      <StatusPill
                        label={m.status === "ready" ? "Ready" : m.status.replace(/_/g, " ")}
                        status={m.status === "ready" ? "completed" : "inconclusive"}
                      />
                    </div>
                  ))}
              </div>
            )}
          </GlassCard>
        </div>
      )}

      {/* Quick Actions */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        {[
          {
            title: "Analyze a Video",
            desc: "Detect deepfakes & AI-generated video with temporal analysis",
            icon: VideoIcon,
            color: "#EF4444",
            to: "/video-analysis",
          },
          {
            title: "Analyze an Image",
            desc: "Run multi-agent detection, Grad-CAM & assessment",
            icon: ScanSearch,
            color: "#F5B81C",
            to: "/analysis",
          },
          {
            title: "Enhance an Image",
            desc: "Sharpen, denoise & compare without altering originals",
            icon: SlidersHorizontal,
            color: "#34D399",
            to: "/enhancement",
          },
          {
            title: "Inspect Metadata",
            desc: "Examine EXIF, IPTC, XMP, C2PA & 2D FFT spectrum",
            icon: Microscope,
            color: "#FACC15",
            to: "/forensics",
          },
          {
            title: "Investigation History",
            desc: "Review archived reports and export PDF/JSON",
            icon: History,
            color: "#FB923C",
            to: "/history",
          },
        ].map((q) => {
          const Icon = q.icon;
          return (
            <button
              key={q.title}
              onClick={() => navigate(q.to)}
              className="aiguard-card p-4 text-left group hover:border-amber-400/40 transition-all"
            >
              <div className="flex items-center justify-between mb-2">
                <div
                  className="w-9 h-9 rounded-xl flex items-center justify-center"
                  style={{ backgroundColor: `${q.color}18`, color: q.color }}
                >
                  <Icon className="w-4 h-4" />
                </div>
                <ArrowUpRight className="w-4 h-4 text-[#686D7A] group-hover:text-amber-400 transition-colors" />
              </div>
              <div className="text-sm font-semibold text-[#F4F4F6]">{q.title}</div>
              <div className="text-xs text-[#686D7A] mt-0.5">{q.desc}</div>
            </button>
          );
        })}
      </div>

      {/* Recent Investigations Table — Images */}
      {mediaFilter !== "videos" && (
        <GlassCard>
          <SectionHeader
            title="Recent Image Investigations"
            dotColor="#F5B81C"
            right={
              <button
                onClick={() => navigate("/history")}
                className="text-xs text-amber-400 hover:text-amber-300 font-medium"
              >
                View All History →
              </button>
            }
          />

          {!dashboard || dashboard.recent_investigations.length === 0 ? (
            <EmptyState
              icon={<ScanSearch className="w-6 h-6" />}
              title="No investigations recorded yet"
              description="Upload an image on the Image Analysis page to execute your first forensic investigation."
              action={
                <GradientButton
                  onClick={() => navigate("/analysis")}
                  icon={<Upload className="w-4 h-4" />}
                >
                  Upload First Image
                </GradientButton>
              }
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-[#23252F] text-[#686D7A] uppercase tracking-wider text-[11px]">
                    <th className="pb-3 pr-4">Image</th>
                    <th className="pb-3 pr-4">Assessment</th>
                    <th className="pb-3 pr-4">AI Probability</th>
                    <th className="pb-3 pr-4">Model</th>
                    <th className="pb-3 pr-4">Date</th>
                    <th className="pb-3 pr-4">Status</th>
                    <th className="pb-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#23252F]/70">
                  {dashboard.recent_investigations.map((row) => {
                    const meta = getAssessmentMeta(row.final_assessment);
                    return (
                      <tr
                        key={row.analysis_id}
                        onClick={() => navigate(`/analysis?analysisId=${row.analysis_id}`)}
                        className="hover:bg-[#17181E] cursor-pointer transition-colors"
                      >
                        <td className="py-3 pr-4">
                          <div className="flex items-center gap-3">
                            {row.thumbnail_url ? (
                              <img
                                src={resolveApiAssetUrl(row.thumbnail_url)}
                                alt={row.filename}
                                className="w-9 h-9 rounded-lg object-cover border border-[#23252F]"
                              />
                            ) : (
                              <div className="w-9 h-9 rounded-lg bg-[#1E2028]" />
                            )}
                            <div>
                              <div className="font-medium text-[#F4F4F6] max-w-[180px] truncate">
                                {row.filename}
                              </div>
                              <div className="text-[10px] font-mono text-[#686D7A]">
                                {row.image_variant}
                              </div>
                            </div>
                          </div>
                        </td>
                        <td className="py-3 pr-4">
                          <StatusPill
                            label={meta.label}
                            status={row.final_assessment || "inconclusive"}
                          />
                        </td>
                        <td className="py-3 pr-4 font-mono text-[#F4F4F6]">
                          {formatPercent(row.ai_probability)}
                        </td>
                        <td className="py-3 pr-4 font-mono text-[#A1A6B3]">{row.model_id}</td>
                        <td className="py-3 pr-4 text-[#A1A6B3]">
                          {formatLocalDateTime(row.started_at)}
                        </td>
                        <td className="py-3 pr-4">
                          <StatusPill label={row.status} status={row.status} />
                        </td>
                        <td className="py-3 text-right">
                          <span className="text-amber-400 font-medium">View Report →</span>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </GlassCard>
      )}

      {/* Recent Investigations Table — Videos */}
      {mediaFilter !== "images" && (
        <GlassCard>
          <SectionHeader
            title="Recent Video Investigations"
            dotColor="#EF4444"
            right={
              <button
                onClick={() => navigate("/history")}
                className="text-xs text-amber-400 hover:text-amber-300 font-medium"
              >
                View All History →
              </button>
            }
          />

          {!videoDashboard || videoDashboard.recent_investigations.length === 0 ? (
            <EmptyState
              icon={<VideoIcon className="w-6 h-6" />}
              title="No video investigations recorded yet"
              description="Upload a video on the Video Analysis page to execute your first deepfake investigation."
              action={
                <GradientButton
                  onClick={() => navigate("/video-analysis")}
                  icon={<Upload className="w-4 h-4" />}
                >
                  Upload First Video
                </GradientButton>
              }
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-[#23252F] text-[#686D7A] uppercase tracking-wider text-[11px]">
                    <th className="pb-3 pr-4">Video</th>
                    <th className="pb-3 pr-4">Media Type</th>
                    <th className="pb-3 pr-4">Assessment</th>
                    <th className="pb-3 pr-4">Predicted Class</th>
                    <th className="pb-3 pr-4">Model</th>
                    <th className="pb-3 pr-4">Date</th>
                    <th className="pb-3 pr-4">Status</th>
                    <th className="pb-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#23252F]/70">
                  {videoDashboard.recent_investigations.map((row) => {
                    const meta = getAssessmentMeta(videoAssessmentLabel(row.final_assessment));
                    return (
                      <tr
                        key={row.investigation_id}
                        onClick={() =>
                          navigate(`/video-analysis?investigationId=${row.investigation_id}`)
                        }
                        className="hover:bg-[#17181E] cursor-pointer transition-colors"
                      >
                        <td className="py-3 pr-4">
                          <div className="flex items-center gap-3">
                            {row.thumbnail_filename ? (
                              <img
                                src={resolveApiAssetUrl(
                                  `/api/video/videos/${row.video_id}/thumbnail`
                                )}
                                alt={row.original_filename}
                                className="w-9 h-9 rounded-lg object-cover border border-[#23252F]"
                              />
                            ) : (
                              <div className="w-9 h-9 rounded-lg bg-[#1E2028] flex items-center justify-center text-[#686D7A]">
                                <VideoIcon className="w-4 h-4" />
                              </div>
                            )}
                            <div>
                              <div className="font-medium text-[#F4F4F6] max-w-[180px] truncate">
                                {row.original_filename}
                              </div>
                              <div className="text-[10px] font-mono text-[#686D7A]">
                                {row.duration != null ? `${row.duration.toFixed(1)}s` : "—"}
                                {row.width && row.height ? ` · ${row.width}×${row.height}` : ""}
                              </div>
                            </div>
                          </div>
                        </td>
                        <td className="py-3 pr-4">
                          <span className="text-[10px] font-mono uppercase px-2 py-0.5 rounded-md bg-amber-500/15 text-amber-300 border border-amber-500/30">
                            Video
                          </span>
                        </td>
                        <td className="py-3 pr-4">
                          <StatusPill
                            label={meta.label}
                            status={videoAssessmentLabel(row.final_assessment)}
                          />
                        </td>
                        <td className="py-3 pr-4 font-mono text-[#A1A6B3]">
                          {row.predicted_class ? row.predicted_class.replace(/_/g, " ") : "—"}
                        </td>
                        <td className="py-3 pr-4 font-mono text-[#A1A6B3]">{row.model_id}</td>
                        <td className="py-3 pr-4 text-[#A1A6B3]">
                          {formatLocalDateTime(row.created_at)}
                        </td>
                        <td className="py-3 pr-4">
                          <StatusPill label={row.status} status={row.status} />
                        </td>
                        <td className="py-3 text-right">
                          <span className="text-amber-400 font-medium">View Report →</span>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </GlassCard>
      )}
    </div>
  );
};

import React from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Activity } from "lucide-react";
import { EmptyState, GlassCard, SectionHeader } from "@/components/shared/UIPrimitives";
import type { VideoTimeline } from "@/types/video";

interface TemporalTimelineProps {
  timeline?: VideoTimeline | null;
  duration?: number | null;
  isRunning?: boolean;
}

const COLORS = {
  authentic: "#34D399",
  deepfake: "#F472B6",
  ai_generated: "#A78BFA",
};

export const TemporalTimeline: React.FC<TemporalTimelineProps> = ({ timeline, isRunning }) => {
  const points = timeline?.points || [];
  const chartData = points.map((p) => ({
    time: `${p.timestamp.toFixed(1)}s`,
    authentic: +(p.probabilities.authentic ?? 0),
    deepfake: +(p.probabilities.deepfake ?? 0),
    ai_generated: +(p.probabilities.ai_generated ?? 0),
  }));

  return (
    <GlassCard className="h-full flex flex-col">
      <SectionHeader
        title="3 · Temporal Timeline"
        dotColor="#8B5CF6"
        subtitle="Per-clip class probabilities across the video timeline"
      />
      {chartData.length === 0 ? (
        <EmptyState
          icon={<Activity className="w-5 h-5" />}
          title={isRunning ? "Building timeline…" : "No timeline available"}
          description={
            isRunning
              ? "Clip-level predictions will appear here once detection completes."
              : "This model does not expose clip-level predictions, or the video has not been analyzed yet."
          }
        />
      ) : (
        <div className="flex-1 min-h-[260px]">
          <ResponsiveContainer width="100%" height={260}>
            <AreaChart data={chartData} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
              <defs>
                <linearGradient id="vt-authentic" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor={COLORS.authentic} stopOpacity={0.5} />
                  <stop offset="95%" stopColor={COLORS.authentic} stopOpacity={0} />
                </linearGradient>
                <linearGradient id="vt-deepfake" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor={COLORS.deepfake} stopOpacity={0.5} />
                  <stop offset="95%" stopColor={COLORS.deepfake} stopOpacity={0} />
                </linearGradient>
                <linearGradient id="vt-ai" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor={COLORS.ai_generated} stopOpacity={0.5} />
                  <stop offset="95%" stopColor={COLORS.ai_generated} stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#28334466" />
              <XAxis dataKey="time" tick={{ fill: "#64748B", fontSize: 10 }} />
              <YAxis
                domain={[0, 1]}
                tickFormatter={(v) => `${Math.round(v * 100)}%`}
                tick={{ fill: "#64748B", fontSize: 10 }}
                width={44}
              />
              <Tooltip
                contentStyle={{
                  background: "#111827",
                  border: "1px solid #283344",
                  borderRadius: 12,
                  fontSize: 11,
                }}
                formatter={(value: number, name: string) => [`${(value * 100).toFixed(1)}%`, name]}
              />
              <Legend wrapperStyle={{ fontSize: 11, color: "#A7B3C8" }} />
              <Area
                type="monotone"
                dataKey="authentic"
                stroke={COLORS.authentic}
                fill="url(#vt-authentic)"
                strokeWidth={2}
              />
              <Area
                type="monotone"
                dataKey="deepfake"
                stroke={COLORS.deepfake}
                fill="url(#vt-deepfake)"
                strokeWidth={2}
              />
              <Area
                type="monotone"
                dataKey="ai_generated"
                stroke={COLORS.ai_generated}
                fill="url(#vt-ai)"
                strokeWidth={2}
              />
            </AreaChart>
          </ResponsiveContainer>
          {timeline?.notes && timeline.notes.length > 0 && (
            <ul className="mt-2 list-disc list-inside text-[11px] text-[#64748B] space-y-0.5">
              {timeline.notes.map((n, i) => (
                <li key={i}>{n}</li>
              ))}
            </ul>
          )}
        </div>
      )}
    </GlassCard>
  );
};

import React from "react";
import { AlertCircle, CheckCircle2, Info, Loader2, X } from "lucide-react";
import { cn } from "@/utils/format";

interface GlassCardProps extends React.HTMLAttributes<HTMLDivElement> {
  children: React.ReactNode;
  padding?: "none" | "sm" | "md" | "lg";
}

export const GlassCard: React.FC<GlassCardProps> = ({
  children,
  className,
  padding = "md",
  ...props
}) => {
  const padMap = {
    none: "",
    sm: "p-4",
    md: "p-5",
    lg: "p-6",
  };
  return (
    <div className={cn("aiguard-card", padMap[padding], className)} {...props}>
      {children}
    </div>
  );
};

interface SectionHeaderProps {
  title: string;
  dotColor?: string;
  right?: React.ReactNode;
  subtitle?: string;
  className?: string;
}

export const SectionHeader: React.FC<SectionHeaderProps> = ({
  title,
  dotColor = "#F5B81C",
  right,
  subtitle,
  className,
}) => (
  <div className={cn("flex flex-wrap items-center justify-between gap-3 mb-4", className)}>
    <div>
      <div className="flex items-center gap-2.5">
        <span
          className="inline-block w-2.5 h-2.5 rounded-full shrink-0"
          style={{ backgroundColor: dotColor, boxShadow: `0 0 10px ${dotColor}` }}
          aria-hidden="true"
        />
        <h2 className="text-[11px] font-semibold uppercase tracking-[0.14em] text-[#A1A6B3]">
          {title}
        </h2>
      </div>
      {subtitle && <p className="text-xs text-[#686D7A] mt-1">{subtitle}</p>}
    </div>
    {right && <div className="flex items-center gap-2">{right}</div>}
  </div>
);

interface GradientButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  loading?: boolean;
  icon?: React.ReactNode;
  variant?: "primary" | "secondary" | "danger";
  tooltip?: string;
}

export const GradientButton: React.FC<GradientButtonProps> = ({
  children,
  loading,
  icon,
  variant = "primary",
  disabled,
  tooltip,
  className,
  ...props
}) => {
  const isDisabled = disabled || loading;
  const variantStyles = {
    primary:
      "gradient-bg-theme font-semibold shadow-[0_0_22px_var(--theme-glow)] hover:brightness-110",
    secondary:
      "bg-[#17181E] border border-[#2A2D38] text-[#F4F4F6] hover:border-[#3F4354] hover:bg-[#1E2028]",
    danger:
      "bg-rose-500/15 border border-rose-500/40 text-rose-300 hover:bg-rose-500/25",
  };

  return (
    <button
      disabled={isDisabled}
      title={isDisabled && tooltip ? tooltip : props.title}
      className={cn(
        "inline-flex items-center justify-center gap-2 px-4 py-2 rounded-xl text-sm font-medium transition-all duration-150 focus:outline-none focus:ring-2 focus:ring-amber-400/50",
        variantStyles[variant],
        isDisabled && "opacity-50 cursor-not-allowed pointer-events-auto",
        className
      )}
      {...props}
    >
      {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : icon}
      <span>{children}</span>
    </button>
  );
};

interface StatusPillProps {
  label: string;
  status: string;
  className?: string;
}

export const StatusPill: React.FC<StatusPillProps> = ({ label, status, className }) => {
  const s = status.toLowerCase();
  let style = "bg-zinc-500/15 text-zinc-300 border-zinc-500/30";
  if (["verified", "ready", "completed", "valid_trusted", "authentic", "likely_authentic"].includes(s)) {
    style = "bg-emerald-500/15 text-emerald-300 border-emerald-500/35";
  } else if (["available", "running", "info"].includes(s)) {
    style = "bg-amber-500/15 text-amber-300 border-amber-500/35";
  } else if (["unverified", "valid_unestablished_trust", "partial", "inconclusive", "requires_review", "fallback", "skipped"].includes(s)) {
    style = "bg-amber-500/15 text-amber-300 border-amber-500/35";
  } else if (["invalid", "failed", "error", "invalid_checkpoint", "invalid_credentials", "likely_ai_generated", "likely_deepfake"].includes(s)) {
    style = "bg-rose-500/15 text-rose-300 border-rose-500/35";
  }

  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium border",
        style,
        className
      )}
    >
      {label}
    </span>
  );
};

export const EmptyState: React.FC<{
  icon: React.ReactNode;
  title: string;
  description: string;
  action?: React.ReactNode;
  className?: string;
}> = ({ icon, title, description, action, className }) => (
  <div
    className={cn(
      "flex flex-col items-center justify-center text-center py-10 px-6 rounded-2xl border border-dashed border-[#262934] bg-[#0D0E12]/70",
      className
    )}
  >
    <div className="w-12 h-12 rounded-2xl bg-[#17181E] border border-[#262934] flex items-center justify-center text-[#A1A6B3] mb-3">
      {icon}
    </div>
    <h3 className="text-sm font-semibold text-[#F4F4F6]">{title}</h3>
    <p className="text-xs text-[#A1A6B3] max-w-md mt-1.5 leading-relaxed">{description}</p>
    {action && <div className="mt-4">{action}</div>}
  </div>
);

export const ErrorState: React.FC<{
  title?: string;
  message: string;
  onRetry?: () => void;
}> = ({ title = "Operation Error", message, onRetry }) => (
  <div className="rounded-2xl border border-rose-500/30 bg-rose-500/10 p-4 flex items-start gap-3">
    <AlertCircle className="w-5 h-5 text-rose-400 shrink-0 mt-0.5" />
    <div className="flex-1 min-w-0">
      <p className="text-sm font-semibold text-rose-200">{title}</p>
      <p className="text-xs text-rose-300/90 mt-1">{message}</p>
    </div>
    {onRetry && (
      <GradientButton variant="secondary" onClick={onRetry} className="py-1.5 px-3 text-xs">
        Retry
      </GradientButton>
    )}
  </div>
);

export const LoadingSkeleton: React.FC<{ className?: string }> = ({ className }) => (
  <div className={cn("animate-pulse rounded-xl bg-[#17181E]/90", className)} />
);

export const ConfirmDialog: React.FC<{
  open: boolean;
  title: string;
  description: string;
  confirmLabel?: string;
  danger?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}> = ({ open, title, description, confirmLabel = "Confirm", danger = false, onConfirm, onCancel }) => {
  if (!open) return null;
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 backdrop-blur-sm p-4"
      role="dialog"
      aria-modal="true"
    >
      <div className="aiguard-card max-w-md w-full p-6 shadow-2xl">
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-2.5">
            {danger ? (
              <AlertCircle className="w-5 h-5 text-rose-400 shrink-0" />
            ) : (
              <Info className="w-5 h-5 text-amber-400 shrink-0" />
            )}
            <h3 className="text-base font-semibold text-[#F4F4F6]">{title}</h3>
          </div>
          <button
            onClick={onCancel}
            className="text-[#686D7A] hover:text-[#F4F4F6] p-1 rounded-lg"
            aria-label="Close dialog"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        <p className="text-sm text-[#A1A6B3] mt-3 leading-relaxed">{description}</p>
        <div className="flex justify-end gap-2.5 mt-6">
          <GradientButton variant="secondary" onClick={onCancel}>
            Cancel
          </GradientButton>
          <GradientButton variant={danger ? "danger" : "primary"} onClick={onConfirm}>
            {confirmLabel}
          </GradientButton>
        </div>
      </div>
    </div>
  );
};

export const PageHeader: React.FC<{
  title: string;
  subtitle: string;
  actions?: React.ReactNode;
  eyebrow?: string;
}> = ({ title, subtitle, actions, eyebrow }) => (
  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-6">
    <div>
      {eyebrow && (
        <div className="flex items-center gap-2 mb-1.5">
          <span className="h-[1.5px] w-5 bg-amber-400/80 rounded-full" />
          <span className="text-[10px] font-semibold uppercase tracking-[0.22em] text-amber-400/90">
            {eyebrow}
          </span>
        </div>
      )}
      <h1 className="font-display text-[28px] sm:text-[34px] font-bold tracking-wide gradient-text-theme leading-tight uppercase">
        {title}
      </h1>
      <p className="text-sm text-[#A1A6B3] mt-1">{subtitle}</p>
    </div>
    {actions && <div className="flex flex-wrap items-center gap-2.5">{actions}</div>}
  </div>
);

export const CheckBadge: React.FC<{ ok: boolean; text: string }> = ({ ok, text }) => (
  <span className="inline-flex items-center gap-1.5 text-xs font-medium">
    <span
      className={cn(
        "w-2 h-2 rounded-full shrink-0",
        ok
          ? "bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.7)]"
          : "bg-amber-400 shadow-[0_0_8px_rgba(250,204,21,0.7)]"
      )}
    />
    {ok ? (
      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 hidden" />
    ) : (
      <AlertCircle className="w-3.5 h-3.5 text-amber-400 hidden" />
    )}
    <span className={ok ? "text-emerald-400" : "text-amber-300"}>{text}</span>
  </span>
);

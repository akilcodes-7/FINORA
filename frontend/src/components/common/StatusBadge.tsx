import React from "react";
import { cn } from "@/lib/utils";

interface StatusBadgeProps {
  status: string;
  variant?: "success" | "warning" | "danger" | "neutral" | "info" | "emerald" | "amber" | "rose" | "slate" | "indigo";
  className?: string;
}

export const StatusBadge: React.FC<StatusBadgeProps> = ({
  status,
  variant,
  className,
}) => {
  let resolvedVariant = variant;
  if (!resolvedVariant) {
    const s = status.toLowerCase();
    if (s.includes("active") || s.includes("excellent") || s.includes("completed") || s.includes("positive") || s.includes("on track")) {
      resolvedVariant = "success";
    } else if (s.includes("pending") || s.includes("fair") || s.includes("flagged") || s.includes("attention") || s.includes("approaching") || s.includes("warning")) {
      resolvedVariant = "warning";
    } else if (s.includes("idle") || s.includes("cancelled") || s.includes("high_risk") || s.includes("over") || s.includes("alert") || s.includes("exceeded")) {
      resolvedVariant = "danger";
    } else if (s.includes("info")) {
      resolvedVariant = "info";
    } else {
      resolvedVariant = "neutral";
    }
  }

  // Normalize legacy variant names
  if (resolvedVariant === "emerald") resolvedVariant = "success";
  if (resolvedVariant === "amber") resolvedVariant = "warning";
  if (resolvedVariant === "rose") resolvedVariant = "danger";
  if (resolvedVariant === "slate") resolvedVariant = "neutral";
  if (resolvedVariant === "indigo") resolvedVariant = "info";

  const styles: Record<string, string> = {
    success: "bg-[var(--success-light)] text-[var(--success-text)] border border-[var(--success)]/20",
    warning: "bg-[var(--warning-light)] text-[var(--warning-text)] border border-[var(--warning)]/20",
    danger: "bg-[var(--danger-light)] text-[var(--danger-text)] border border-[var(--danger)]/20",
    info: "bg-[var(--blue-light)] text-[var(--blue-primary)] border border-[var(--blue-primary)]/20",
    neutral: "bg-[var(--surface-2)] text-[var(--text-secondary)] border border-[var(--border)]",
  };

  const dotColors: Record<string, string> = {
    success: "bg-[var(--success)]",
    warning: "bg-[var(--warning)]",
    danger: "bg-[var(--danger)]",
    info: "bg-[var(--blue-primary)]",
    neutral: "bg-[var(--text-muted)]",
  };

  const currentVariant = resolvedVariant || "neutral";

  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium transition-colors select-none",
        styles[currentVariant] || styles.neutral,
        className
      )}
    >
      <span
        className={cn(
          "w-1.5 h-1.5 rounded-full shrink-0",
          dotColors[currentVariant] || dotColors.neutral
        )}
      />
      <span className="capitalize">{status.replace(/_/g, " ")}</span>
    </span>
  );
};

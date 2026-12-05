"use client";

import React from "react";
import { motion } from "framer-motion";
import { TrendingUp, TrendingDown, Minus } from "lucide-react";
import { cn } from "@/lib/utils";
import { AnimatedCounter } from "./AnimatedCounter";

interface MetricCardProps {
  label: string;
  value: number;
  format?: "currency" | "compactCurrency" | "percent" | "number";
  changePct?: number;
  changeLabel?: string;
  subtext?: string;
  icon?: React.ReactNode;
  badge?: React.ReactNode;
  className?: string;
  prefix?: string;
}

export const MetricCard: React.FC<MetricCardProps> = ({
  label,
  value,
  format = "currency",
  changePct,
  changeLabel,
  subtext,
  icon,
  badge,
  className,
  prefix,
}) => {
  const isPositive = changePct !== undefined && changePct > 0;
  const isNegative = changePct !== undefined && changePct < 0;

  return (
    <motion.div
      whileHover={{ y: -2, transition: { duration: 0.15 } }}
      className={cn(
        "relative p-5 rounded-xl bg-[#0D1018] border border-[#1A2232] hover:border-[#28354D] transition-colors shadow-sm",
        className
      )}
    >
      <div className="flex items-center justify-between gap-3 mb-2">
        <div className="flex items-center gap-2">
          {icon && <div className="text-slate-400 p-1.5 rounded-lg bg-[#141A26] border border-[#212B3E]">{icon}</div>}
          <span className="text-xs font-medium uppercase tracking-wider text-slate-400">{label}</span>
        </div>
        {badge}
      </div>

      <div className="flex items-baseline gap-1.5 mt-2">
        {prefix && <span className="text-xl font-light text-slate-400">{prefix}</span>}
        <div className="text-2xl sm:text-3xl font-semibold tracking-tight text-slate-100">
          <AnimatedCounter value={value} format={format} />
        </div>
      </div>

      {(changePct !== undefined || subtext) && (
        <div className="flex items-center justify-between gap-2 mt-3 pt-3 border-t border-[#161C28] text-xs">
          {changePct !== undefined ? (
            <div
              className={cn(
                "inline-flex items-center gap-1 font-medium",
                isPositive && "text-emerald-400",
                isNegative && "text-rose-400",
                !isPositive && !isNegative && "text-slate-400"
              )}
            >
              {isPositive && <TrendingUp className="w-3.5 h-3.5" />}
              {isNegative && <TrendingDown className="w-3.5 h-3.5" />}
              {!isPositive && !isNegative && <Minus className="w-3.5 h-3.5" />}
              <span>{Math.abs(changePct)}%</span>
              {changeLabel && <span className="text-slate-500 font-normal ml-0.5">{changeLabel}</span>}
            </div>
          ) : (
            <span className="text-slate-400">{subtext}</span>
          )}

          {subtext && changePct !== undefined && <span className="text-slate-500 truncate">{subtext}</span>}
        </div>
      )}
    </motion.div>
  );
};

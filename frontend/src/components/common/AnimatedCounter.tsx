"use client";

import React, { useEffect, useState } from "react";
import { formatCurrency, formatCompactCurrency } from "@/lib/utils";

interface AnimatedCounterProps {
  value: number;
  format?: "currency" | "compactCurrency" | "percent" | "number";
  decimals?: boolean;
  className?: string;
  duration?: number;
}

export const AnimatedCounter: React.FC<AnimatedCounterProps> = ({
  value,
  format = "currency",
  decimals = true,
  className = "",
  duration = 800,
}) => {
  const [displayValue, setDisplayValue] = useState(value);

  useEffect(() => {
    let startTimestamp: number | null = null;
    const startValue = displayValue;
    const targetValue = value;
    const diff = targetValue - startValue;

    if (Math.abs(diff) < 0.001) {
      setDisplayValue(targetValue);
      return;
    }

    const step = (timestamp: number) => {
      if (!startTimestamp) startTimestamp = timestamp;
      const progress = Math.min((timestamp - startTimestamp) / duration, 1);
      // easeOutCubic
      const ease = 1 - Math.pow(1 - progress, 3);
      const current = startValue + diff * ease;
      setDisplayValue(current);

      if (progress < 1) {
        window.requestAnimationFrame(step);
      } else {
        setDisplayValue(targetValue);
      }
    };

    const reqId = window.requestAnimationFrame(step);
    return () => window.cancelAnimationFrame(reqId);
  }, [value, duration]);

  let formatted = "";
  if (format === "currency") {
    formatted = formatCurrency(displayValue, decimals);
  } else if (format === "compactCurrency") {
    formatted = formatCompactCurrency(displayValue);
  } else if (format === "percent") {
    formatted = `${displayValue.toFixed(1)}%`;
  } else {
    formatted = displayValue.toLocaleString(undefined, {
      minimumFractionDigits: decimals ? 2 : 0,
      maximumFractionDigits: decimals ? 2 : 0,
    });
  }

  return <span className={`tabular-nums transition-colors duration-150 ${className}`}>{formatted}</span>;
};

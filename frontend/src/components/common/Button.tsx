"use client";

import React from "react";
import { motion, HTMLMotionProps } from "framer-motion";
import { cn } from "@/lib/utils";

interface ButtonProps extends HTMLMotionProps<"button"> {
  variant?: "primary" | "secondary" | "outline" | "ghost" | "danger" | "subtle";
  size?: "xs" | "sm" | "md" | "lg";
  icon?: React.ReactNode;
  children: React.ReactNode;
}

export const Button: React.FC<ButtonProps> = ({
  variant = "secondary",
  size = "md",
  icon,
  children,
  className,
  disabled,
  ...props
}) => {
  const sizeStyles = {
    xs: "px-2.5 py-1 text-xs rounded-lg gap-1.5",
    sm: "px-3 py-1.5 text-xs rounded-lg gap-1.5 font-medium",
    md: "px-4 py-2 text-sm rounded-xl gap-2 font-medium",
    lg: "px-5 py-2.5 text-base rounded-xl gap-2.5 font-semibold",
  };

  const variantStyles = {
    primary:
      "bg-[var(--blue-primary)] hover:bg-[var(--blue-hover)] text-white font-semibold shadow-sm hover:shadow-[var(--shadow-blue)] border border-transparent",
    secondary:
      "bg-[var(--surface)] hover:bg-[var(--surface-hover)] text-[var(--text-primary)] border border-[var(--border)] hover:border-[var(--border-strong)] font-medium shadow-xs",
    outline:
      "bg-transparent hover:bg-[var(--surface-2)] text-[var(--text-primary)] border border-[var(--border)] font-medium",
    ghost:
      "bg-transparent hover:bg-[var(--surface-hover)] text-[var(--text-secondary)] hover:text-[var(--text-primary)] border border-transparent font-medium",
    subtle:
      "bg-[var(--blue-light)] hover:bg-[var(--blue-muted)] text-[var(--blue-primary)] border border-transparent font-medium",
    danger:
      "bg-[var(--danger-light)] hover:bg-rose-500/20 text-[var(--danger)] border border-[var(--danger)]/30 font-medium",
  };

  return (
    <motion.button
      whileTap={{ scale: disabled ? 1 : 0.98 }}
      whileHover={{ scale: disabled ? 1 : 1.01 }}
      className={cn(
        "inline-flex items-center justify-center transition-all duration-150 cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed select-none",
        sizeStyles[size],
        variantStyles[variant],
        className
      )}
      disabled={disabled}
      {...props}
    >
      {icon && <span className="shrink-0">{icon}</span>}
      <span>{children}</span>
    </motion.button>
  );
};

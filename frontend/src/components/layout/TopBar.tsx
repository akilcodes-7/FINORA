"use client";

import React from "react";
import { motion } from "framer-motion";
import { Search, Bell, Menu, Sun, Moon, Sparkles, Sliders, LogOut } from "lucide-react";
import type { NavTab } from "@/types/finance";
import type { AuthUser } from "@/lib/api";
import { useTheme } from "@/lib/theme";

const PAGE_METADATA: Partial<Record<NavTab, { title: string; subtitle: string }>> = {
  overview: {
    title: "Dashboard",
    subtitle: "Your financial picture, clearly understood.",
  },
  cashflow: {
    title: "Cash Flow & Analytics",
    subtitle: "Income vs expenses, trends, and category comparisons",
  },
  transactions: {
    title: "Ledger & Transactions",
    subtitle: "Verified chronological transaction stream and categorizations",
  },
  budgets: {
    title: "Budgets & Pacing",
    subtitle: "Monthly spend limits, category health, and runway pacing",
  },
  safetospend: {
    title: "Safe to Spend",
    subtitle: "Daily discretionary headroom accounting for pre-committed bills",
  },
  insights: {
    title: "Financial Intelligence",
    subtitle: "Proactive trend detections, anomalies, and cost trims",
  },
  goals: {
    title: "Savings Goals",
    subtitle: "Target milestones, completion timelines, and automated contributions",
  },
  simulator: {
    title: "Scenario Simulator",
    subtitle: "Dynamic lifestyle trims and multi-year wealth compounding",
  },
  aria: {
    title: "ORION",
    subtitle: "FINORA Intelligence Engine · Your intelligent financial companion.",
  },
  settings: {
    title: "Platform Settings",
    subtitle: "System preferences, appearance, currencies, and data export",
  },
};

interface Props {
  activeTab: NavTab;
  onOpenMobileMenu: () => void;
  onOpenSearch?: () => void;
  onOpenNotifications?: () => void;
  onOpenAriaChat?: () => void;
  hasUnreadNotifications?: boolean;
  user?: AuthUser | null;
  onLogout?: () => void | Promise<void>;
}

function getInitials(user?: AuthUser | null): string {
  const source = (user?.full_name || user?.email || "U").trim();
  const parts = source.split(/[\s@._-]+/).filter(Boolean);
  if (parts.length >= 2) {
    return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
  }
  return source.slice(0, 2).toUpperCase();
}

export const TopBar: React.FC<Props> = ({
  activeTab,
  onOpenMobileMenu,
  onOpenSearch,
  onOpenNotifications,
  onOpenAriaChat,
  hasUnreadNotifications = true,
  user,
  onLogout,
}) => {
  const { resolvedTheme, toggleTheme } = useTheme();
  const isDark = resolvedTheme === "dark";
  const displayName = user?.full_name?.trim() || user?.email || "FINORA Member";
  const initials = getInitials(user);
  const meta = PAGE_METADATA[activeTab] ?? {
    title: "FINORA",
    subtitle: "Financial Intelligence Platform",
  };

  return (
    <header
      className="flex items-center justify-between px-6 h-16 shrink-0 border-b z-20"
      style={{
        background: "var(--surface)",
        borderColor: "var(--border)",
      }}
    >
      {/* Left: Mobile menu toggle + Title + Context Subtitle */}
      <div className="flex items-center gap-4 min-w-0">
        <button
          onClick={onOpenMobileMenu}
          className="md:hidden p-2 rounded-xl hover:bg-[var(--surface-hover)] text-[var(--text-secondary)] hover:text-[var(--text-primary)] transition-colors cursor-pointer"
          aria-label="Open navigation menu"
        >
          <Menu className="w-5 h-5" />
        </button>

        <div className="min-w-0">
          <motion.h1
            key={activeTab + "-title"}
            initial={{ opacity: 0, y: 3 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.18, ease: "easeOut" }}
            className="font-bold text-sm sm:text-base tracking-tight text-[var(--text-primary)] truncate"
          >
            {meta.title}
          </motion.h1>
          <motion.p
            key={activeTab + "-subtitle"}
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: 0.22, delay: 0.05 }}
            className="hidden sm:block text-[11px] text-[var(--text-secondary)] truncate"
          >
            {meta.subtitle}
          </motion.p>
        </div>
      </div>

      {/* Right: Quick actions, Search (Cmd+K), Theme toggle, Notifications, Avatar */}
      <div className="flex items-center gap-2 shrink-0">
        {/* Search trigger button */}
        <button
          onClick={onOpenSearch}
          className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-[var(--surface-2)] hover:bg-[var(--surface-hover)] border border-[var(--border)] text-[var(--text-secondary)] hover:text-[var(--text-primary)] transition-all cursor-pointer text-xs"
          title="Search transactions & navigation (Ctrl+K)"
        >
          <Search className="w-3.5 h-3.5 text-[var(--text-muted)]" />
          <span className="hidden md:inline font-medium text-[var(--text-secondary)]">Search</span>
          <kbd className="hidden md:inline-flex items-center px-1.5 py-0.5 rounded text-[10px] bg-[var(--surface)] border border-[var(--border)] font-mono text-[var(--text-muted)]">
            ⌘K
          </kbd>
        </button>

        {/* Quick ORION trigger */}
        {onOpenAriaChat && (
          <button
            onClick={onOpenAriaChat}
            className="p-2 rounded-xl bg-[var(--blue-light)] hover:bg-[var(--blue-muted)] text-[var(--blue-primary)] transition-colors cursor-pointer"
            title="Ask ORION"
          >
            <Sparkles className="w-4 h-4" />
          </button>
        )}

        {/* Theme quick toggle */}
        <button
          onClick={toggleTheme}
          className="p-2 rounded-xl text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:bg-[var(--surface-hover)] transition-colors cursor-pointer"
          title={isDark ? "Switch to Light Mode" : "Switch to Dark Mode"}
          aria-label="Toggle theme"
        >
          {isDark ? (
            <Sun className="w-4 h-4 text-amber-400" />
          ) : (
            <Moon className="w-4 h-4 text-slate-600" />
          )}
        </button>

        {/* Notifications trigger */}
        <button
          onClick={onOpenNotifications}
          className="relative p-2 rounded-xl text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:bg-[var(--surface-hover)] transition-colors cursor-pointer"
          title="Notifications & Alerts"
          aria-label="Notifications"
        >
          <Bell className="w-4 h-4" />
          {hasUnreadNotifications && (
            <span className="absolute top-2 right-2 w-2 h-2 rounded-full bg-[var(--blue-primary)] ring-2 ring-[var(--surface)]" />
          )}
        </button>

        {/* Profile Avatar & Sign Out */}
        <div className="flex items-center gap-2 pl-2 border-l border-[var(--border)]">
          <div
            className="w-8 h-8 rounded-xl flex items-center justify-center text-xs font-bold text-white shadow-xs select-none"
            style={{ background: "var(--blue-primary)" }}
            title={`${displayName}${user?.email ? ` · ${user.email}` : ""}`}
          >
            {initials}
          </div>
          {onLogout && (
            <button
              type="button"
              onClick={() => void onLogout()}
              aria-label="Sign out"
              title="Sign out"
              className="p-2 rounded-xl border transition-colors text-[var(--text-secondary)] hover:bg-[var(--danger-light)] hover:text-[var(--danger-text)] cursor-pointer"
              style={{
                background: "var(--surface-2)",
                borderColor: "var(--border)",
              }}
            >
              <LogOut className="w-4 h-4" />
            </button>
          )}
        </div>
      </div>
    </header>
  );
};

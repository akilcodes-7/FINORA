"use client";

import React from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  LayoutDashboard,
  TrendingUp,
  ArrowLeftRight,
  PieChart,
  ShieldCheck,
  Lightbulb,
  Target,
  Sliders,
  Sparkles,
  Settings,
  Layers,
  Store,
  AlertCircle,
  ChevronLeft,
  ChevronRight,
  Sun,
  Moon,
  LogOut,
} from "lucide-react";
import type { NavTab } from "@/types/finance";
import type { AuthUser } from "@/lib/api";
import { useTheme } from "@/lib/theme";

interface NavItem {
  id: NavTab;
  label: string;
  icon: React.ReactNode;
  badge?: string;
  dividerAfter?: boolean;
}

const NAV_ITEMS: NavItem[] = [
  { id: "overview", label: "Dashboard", icon: <LayoutDashboard className="w-4 h-4" /> },
  { id: "cashflow", label: "Cash Flow", icon: <TrendingUp className="w-4 h-4" /> },
  { id: "transactions", label: "Transactions", icon: <ArrowLeftRight className="w-4 h-4" /> },
  { id: "spending", label: "Spending Analysis", icon: <Layers className="w-4 h-4" /> },
  { id: "merchants", label: "Merchants", icon: <Store className="w-4 h-4" /> },
  { id: "review", label: "Review Center", icon: <AlertCircle className="w-4 h-4" /> },
  { id: "budgets", label: "Budgets", icon: <PieChart className="w-4 h-4" /> },
  { id: "safetospend", label: "Safe to Spend", icon: <ShieldCheck className="w-4 h-4" />, dividerAfter: true },
  { id: "insights", label: "Insights", icon: <Lightbulb className="w-4 h-4" />, badge: "3" },
  { id: "goals", label: "Savings Goals", icon: <Target className="w-4 h-4" /> },
  { id: "simulator", label: "Simulator", icon: <Sliders className="w-4 h-4" />, dividerAfter: true },
  { id: "aria", label: "ORION Copilot", icon: <Sparkles className="w-4 h-4" /> },
  { id: "settings", label: "Settings", icon: <Settings className="w-4 h-4" /> },
];

interface Props {
  activeTab: NavTab;
  onTabChange: (tab: NavTab) => void;
  collapsed: boolean;
  onToggleCollapse: () => void;
  user?: AuthUser | null;
  onLogout?: () => void | Promise<void>;
}

function getUserInitials(user?: AuthUser | null): string {
  const source = (user?.full_name || user?.email || "U").trim();
  const parts = source.split(/[\s@._-]+/).filter(Boolean);
  if (parts.length >= 2) {
    return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
  }
  return source.slice(0, 2).toUpperCase();
}

export const PremiumSidebar: React.FC<Props> = ({
  activeTab,
  onTabChange,
  collapsed,
  onToggleCollapse,
  user,
  onLogout,
}) => {
  const { resolvedTheme, toggleTheme } = useTheme();
  const isDark = resolvedTheme === "dark";
  const displayName = user?.full_name?.trim() || user?.email || "FINORA Member";
  const displaySubtitle = user?.email || "Authenticated session";
  const initials = getUserInitials(user);

  return (
    <motion.aside
      animate={{ width: collapsed ? 68 : 230 }}
      transition={{ duration: 0.25, ease: "easeInOut" }}
      className="relative flex flex-col h-full overflow-hidden shrink-0 select-none z-30"
      style={{
        background: "var(--surface)",
        borderRight: "1px solid var(--border)",
      }}
    >
      {/* Brand Header */}
      <div
        className="flex items-center gap-3 px-4 h-16 border-b shrink-0"
        style={{ borderColor: "var(--border)" }}
      >
        <div
          className="w-8 h-8 rounded-xl flex items-center justify-center shrink-0 text-white font-extrabold text-sm tracking-wider cursor-pointer"
          style={{ background: "var(--blue-primary)", boxShadow: "var(--shadow-blue)" }}
          onClick={() => onTabChange("overview")}
        >
          F
        </div>
        <AnimatePresence>
          {!collapsed && (
            <motion.div
              initial={{ opacity: 0, x: -8 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -8 }}
              transition={{ duration: 0.18 }}
              className="flex items-center gap-2 overflow-hidden"
            >
              <span
                className="font-extrabold tracking-wide text-sm whitespace-nowrap text-[var(--text-primary)]"
              >
                FINORA
              </span>
              <span className="text-[10px] font-semibold px-1.5 py-0.5 rounded bg-[var(--blue-light)] text-[var(--blue-primary)] uppercase tracking-wider">
                PRO
              </span>
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      {/* Navigation Links */}
      <nav className="flex-1 overflow-y-auto py-3 px-2 space-y-0.5">
        {NAV_ITEMS.map((item) => {
          const isActive = activeTab === item.id;
          return (
            <React.Fragment key={item.id}>
              <motion.button
                onClick={() => onTabChange(item.id)}
                whileTap={{ scale: 0.98 }}
                className={`relative w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-xs sm:text-sm font-medium transition-colors duration-150 cursor-pointer ${
                  isActive
                    ? "text-[var(--blue-primary)] font-semibold"
                    : "text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:bg-[var(--surface-hover)]"
                }`}
                title={collapsed ? item.label : undefined}
              >
                {isActive && (
                  <motion.div
                    layoutId="sidebar-active"
                    className="absolute inset-0 rounded-xl border-l-2 border-[var(--blue-primary)]"
                    style={{ background: "var(--blue-light)", zIndex: 0 }}
                    transition={{ duration: 0.22, ease: "easeInOut" }}
                  />
                )}
                <span
                  className="relative z-10 shrink-0"
                  style={{ color: isActive ? "var(--blue-primary)" : "inherit" }}
                >
                  {item.icon}
                </span>

                <AnimatePresence>
                  {!collapsed && (
                    <motion.div
                      initial={{ opacity: 0, x: -6 }}
                      animate={{ opacity: 1, x: 0 }}
                      exit={{ opacity: 0, x: -6 }}
                      transition={{ duration: 0.16 }}
                      className="relative z-10 flex items-center justify-between flex-1 min-w-0"
                    >
                      <span className="truncate text-left">{item.label}</span>
                      {item.badge && (
                        <span className="ml-auto text-[10px] font-bold px-1.5 py-0.5 rounded-full bg-[var(--warning-light)] text-[var(--warning)]">
                          {item.badge}
                        </span>
                      )}
                    </motion.div>
                  )}
                </AnimatePresence>
              </motion.button>

              {item.dividerAfter && (
                <div className="my-2 mx-3 h-px" style={{ background: "var(--border)" }} />
              )}
            </React.Fragment>
          );
        })}
      </nav>

      {/* Footer Area: User Card + Theme Toggle + Collapse */}
      <div
        className="px-2 py-3 border-t space-y-1 shrink-0"
        style={{ borderColor: "var(--border)" }}
      >
        {/* User Card when expanded */}
        <AnimatePresence>
          {!collapsed && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="p-2.5 mb-1 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] flex items-center gap-2.5"
            >
              <div
                className="w-7 h-7 rounded-lg flex items-center justify-center text-xs font-bold text-white shrink-0"
                style={{ background: "var(--blue-primary)" }}
              >
                {initials}
              </div>
              <div className="min-w-0 flex-1">
                <div className="text-xs font-semibold text-[var(--text-primary)] truncate">
                  {displayName}
                </div>
                <div className="text-[10px] text-[var(--text-muted)] truncate flex items-center gap-1">
                  <span className="w-1.5 h-1.5 rounded-full bg-[var(--success)] shrink-0" />
                  <span className="truncate">{displaySubtitle}</span>
                </div>
              </div>
            </motion.div>
          )}
        </AnimatePresence>

        {onLogout && (
          <button
            type="button"
            onClick={() => void onLogout()}
            className="w-full flex items-center gap-3 px-2.5 py-2 rounded-xl text-xs font-medium transition-colors text-[var(--text-secondary)] hover:bg-[var(--danger-light)] hover:text-[var(--danger-text)] cursor-pointer"
            title="Sign out"
          >
            <LogOut className="w-4 h-4 shrink-0" />
            {!collapsed && <span>Sign out</span>}
          </button>
        )}

        {/* Theme Toggle Button */}
        <button
          onClick={toggleTheme}
          className="w-full flex items-center gap-3 px-3 py-2 rounded-xl text-xs font-medium text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:bg-[var(--surface-hover)] transition-colors cursor-pointer"
          title={collapsed ? (isDark ? "Light mode" : "Dark mode") : undefined}
        >
          {isDark ? (
            <Sun className="w-4 h-4 shrink-0 text-amber-400" />
          ) : (
            <Moon className="w-4 h-4 shrink-0 text-slate-600" />
          )}
          <AnimatePresence>
            {!collapsed && (
              <motion.span
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                className="truncate"
              >
                {isDark ? "Light Appearance" : "Dark Appearance"}
              </motion.span>
            )}
          </AnimatePresence>
        </button>

        {/* Collapse Toggle Button */}
        <button
          onClick={onToggleCollapse}
          className="w-full flex items-center gap-3 px-3 py-2 rounded-xl text-xs font-medium text-[var(--text-muted)] hover:text-[var(--text-primary)] hover:bg-[var(--surface-hover)] transition-colors cursor-pointer"
          title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
        >
          {collapsed ? (
            <ChevronRight className="w-4 h-4 shrink-0" />
          ) : (
            <ChevronLeft className="w-4 h-4 shrink-0" />
          )}
          <AnimatePresence>
            {!collapsed && (
              <motion.span
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                className="truncate"
              >
                Collapse Sidebar
              </motion.span>
            )}
          </AnimatePresence>
        </button>
      </div>
    </motion.aside>
  );
};

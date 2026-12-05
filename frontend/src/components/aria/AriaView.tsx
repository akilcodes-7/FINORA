"use client";

import React, { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Sparkles,
  Send,
  Bot,
  User,
  ShieldCheck,
  Database,
} from "lucide-react";
import { containerVariants, cardVariants } from "@/lib/motion";
import { formatCurrency } from "@/lib/utils";
import { finoraApi, AnalyticsOverview, SafeToSpendData } from "@/lib/api";
import type { Account } from "@/types/finance";

interface Message {
  id: string;
  role: "aria" | "user";
  text: string;
  time: string;
  contextPill?: string;
}

interface AriaViewProps {
  overview?: AnalyticsOverview | null;
  safeToSpend?: SafeToSpendData | null;
  accounts?: Account[];
}

export const AriaView: React.FC<AriaViewProps> = ({
  overview = null,
  safeToSpend = null,
  accounts = [],
}) => {
  const [messages, setMessages] = useState<Message[]>([
    {
      id: "msg-1",
      role: "aria",
      text: "ORION is connected to your authenticated FINORA ledger. Your intelligent financial companion—ask about your runway, cash flow, recurring subscriptions, or spending scenarios.",
      time: "Ready",
      contextPill: "FINORA Intelligence Engine",
    },
  ]);

  const [input, setInput] = useState("");
  const [isTyping, setIsTyping] = useState(false);

  const curatedQuestions = [
    {
      q: "What is my true runway based on current burn?",
      tag: "Runway & Liquidity",
    },
    {
      q: "Can I safely afford a $1,800 travel expense?",
      tag: "Scenario Affordability",
    },
    {
      q: "Identify recurring subscriptions that can be trimmed",
      tag: "Cost Optimization",
    },
    {
      q: "How will saving $250 more monthly compound in 5 years?",
      tag: "Wealth Simulation",
    },
  ];

  const handleSend = async (queryText?: string) => {
    const textToSend = queryText || input;
    if (!textToSend.trim()) return;

    const userMessage: Message = {
      id: `usr-${Date.now()}`,
      role: "user",
      text: textToSend.trim(),
      time: "Just now",
    };

    setMessages((prev) => [...prev, userMessage]);
    setInput("");
    setIsTyping(true);

    try {
      const apiReply = await finoraApi.chatWithAria(textToSend);

      let reply = "";
      if (apiReply) {
        reply = apiReply;
      } else {
        reply =
          "ORION could not reach the FINORA Intelligence Engine right now. Please verify your session and try again.";
      }

      setMessages((prev) => [
        ...prev,
        {
          id: `orion-${Date.now()}`,
          role: "aria",
          text: reply,
          time: "Just now",
          contextPill: "FINORA Intelligence Engine",
        },
      ]);
    } catch {
      setMessages((prev) => [
        ...prev,
        {
          id: `orion-${Date.now()}`,
          role: "aria",
          text: "ORION could not reach the FINORA Intelligence Engine right now. Please try again.",
          time: "Just now",
          contextPill: "Connection Unavailable",
        },
      ]);
    } finally {
      setIsTyping(false);
    }
  };

  return (
    <motion.div
      variants={containerVariants}
      initial="hidden"
      animate="visible"
      className="p-6 lg:p-8 max-w-6xl mx-auto space-y-6"
    >
      {/* Header */}
      <motion.div variants={cardVariants} className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3.5">
          <div className="w-11 h-11 rounded-2xl bg-[var(--blue-light)] text-[var(--blue-primary)] flex items-center justify-center shrink-0 shadow-xs">
            <Sparkles className="w-5 h-5 animate-pulse" />
          </div>
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-[var(--text-primary)]">
              ORION
            </h1>
            <p className="text-xs text-[var(--text-secondary)] mt-0.5 flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-[var(--success)]" />
              FINORA Intelligence Engine · Your intelligent financial companion.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <span className="px-3 py-1.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs font-semibold text-[var(--text-secondary)] flex items-center gap-1.5">
            <ShieldCheck className="w-3.5 h-3.5 text-[var(--success)]" />
            Zero-Hallucination Guardrails Active
          </span>
        </div>
      </motion.div>

      {/* Main Workspace: Left is Chat, Right is Live Financial Context */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 items-start">
        {/* Chat Stream (2 Cols) */}
        <motion.div variants={cardVariants} className="lg:col-span-2 card p-6 flex flex-col h-[650px] justify-between">
          {/* Messages Stream */}
          <div className="flex-1 overflow-y-auto space-y-4 pr-2">
            <AnimatePresence initial={false}>
              {messages.map((m) => (
                <motion.div
                  key={m.id}
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ duration: 0.22 }}
                  className={`flex gap-3 text-xs sm:text-sm ${
                    m.role === "user" ? "justify-end" : "justify-start"
                  }`}
                >
                  {m.role === "aria" && (
                    <div className="w-8 h-8 rounded-xl bg-[var(--blue-light)] text-[var(--blue-primary)] flex items-center justify-center shrink-0 mt-0.5">
                      <Bot className="w-4 h-4" />
                    </div>
                  )}

                  <div
                    className={`p-4 rounded-2xl max-w-[85%] leading-relaxed ${
                      m.role === "user"
                        ? "bg-[var(--blue-primary)] text-white shadow-sm"
                        : "bg-[var(--surface-2)] text-[var(--text-primary)] border border-[var(--border)]"
                    }`}
                  >
                    {m.contextPill && (
                      <div className="text-[10px] font-semibold tracking-wider text-[var(--blue-primary)] uppercase mb-1.5">
                        {m.contextPill}
                      </div>
                    )}
                    <div className="whitespace-pre-line text-xs sm:text-sm">{m.text}</div>
                    <div
                      className={`text-[10px] mt-2 text-right ${
                        m.role === "user" ? "text-blue-100" : "text-[var(--text-muted)]"
                      }`}
                    >
                      {m.time}
                    </div>
                  </div>

                  {m.role === "user" && (
                    <div className="w-8 h-8 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-[var(--text-secondary)] flex items-center justify-center shrink-0 mt-0.5">
                      <User className="w-4 h-4" />
                    </div>
                  )}
                </motion.div>
              ))}
            </AnimatePresence>

            {isTyping && (
              <div className="flex items-center gap-2.5 text-xs text-[var(--blue-primary)] p-3 rounded-xl bg-[var(--surface-2)] w-fit">
                <span className="w-2 h-2 rounded-full bg-[var(--blue-primary)] animate-ping" />
                <span>ORION is synthesizing verified financial context...</span>
              </div>
            )}
          </div>

          {/* Quick Prompts & Input Area */}
          <div className="pt-4 border-t border-[var(--border)] space-y-3 mt-3">
            <div className="flex gap-2 overflow-x-auto pb-1">
              {curatedQuestions.map((item) => (
                <button
                  key={item.q}
                  onClick={() => handleSend(item.q)}
                  className="px-3 py-1.5 rounded-full text-xs font-medium whitespace-nowrap bg-[var(--surface-2)] hover:bg-[var(--surface-hover)] text-[var(--text-secondary)] hover:text-[var(--text-primary)] border border-[var(--border)] transition-colors cursor-pointer shrink-0"
                >
                  {item.q}
                </button>
              ))}
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                handleSend();
              }}
              className="flex items-center gap-2"
            >
              <input
                type="text"
                placeholder="Ask ORION about affordability, runways, savings, or spending patterns..."
                value={input}
                onChange={(e) => setInput(e.target.value)}
                className="flex-1 px-4 py-3 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] focus:border-[var(--blue-primary)] focus:outline-none text-[var(--text-primary)] text-xs sm:text-sm placeholder:text-[var(--text-muted)] transition-colors"
              />
              <button
                type="submit"
                className="p-3 rounded-xl bg-[var(--blue-primary)] hover:bg-[var(--blue-hover)] text-white font-semibold transition-colors cursor-pointer shadow-sm shrink-0"
                aria-label="Submit prompt to ORION"
              >
                <Send className="w-4 h-4" />
              </button>
            </form>
          </div>
        </motion.div>

        {/* Live Context Card (1 Col) */}
        <motion.div variants={cardVariants} className="space-y-6">
          <div className="card p-6 space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-[var(--border)]">
              <span className="text-xs font-semibold text-[var(--text-secondary)] uppercase tracking-wider flex items-center gap-1.5">
                <Database className="w-3.5 h-3.5 text-[var(--blue-primary)]" />
                Live Context Ingestion
              </span>
              <span className="text-[10px] font-bold text-[var(--success)] bg-[var(--success-light)] px-2 py-0.5 rounded-full">
                Synced
              </span>
            </div>

            <div className="space-y-3">
              <div className="p-3 rounded-xl bg-[var(--surface-2)] border border-[var(--border)]">
                <div className="text-[11px] text-[var(--text-muted)]">Period Net Cash Flow</div>
                <div className="text-base font-bold text-[var(--text-primary)] tabular-nums mt-0.5">
                  {overview && overview.net_savings !== null
                    ? `${overview.net_savings >= 0 ? "+" : "−"}${formatCurrency(
                        Math.abs(overview.net_savings),
                        true,
                        overview.currency || "INR"
                      )}`
                    : "—"}
                </div>
                <div className="text-[10px] text-[var(--text-secondary)] mt-0.5">
                  {overview && overview.total_income !== null && overview.total_expenses !== null
                    ? `${formatCurrency(overview.total_income, true, overview.currency || "USD")} income vs ${formatCurrency(
                        overview.total_expenses,
                        true,
                        overview.currency || "INR"
                      )} expenses`
                    : "Authenticated ledger overview"}
                </div>
              </div>

              <div className="p-3 rounded-xl bg-[var(--surface-2)] border border-[var(--border)]">
                <div className="text-[11px] text-[var(--text-muted)]">Liquid Cash Available</div>
                <div className="text-base font-bold text-[var(--text-primary)] tabular-nums mt-0.5">
                  {safeToSpend && safeToSpend.liquid_cash_available !== null
                    ? formatCurrency(safeToSpend.liquid_cash_available, true, safeToSpend.currency || "USD")
                    : "Unavailable"}
                </div>
                <div className="text-[10px] text-[var(--text-secondary)] mt-0.5">
                  {accounts.length} connected{" "}
                  {accounts.length === 1 ? "account" : "accounts"}
                </div>
              </div>

              <div className="p-3 rounded-xl bg-[var(--surface-2)] border border-[var(--border)]">
                <div className="text-[11px] text-[var(--text-muted)]">Safe-to-Spend Headroom</div>
                <div className="text-base font-bold text-[var(--blue-primary)] tabular-nums mt-0.5">
                  {safeToSpend && safeToSpend.safe_to_spend_daily !== null
                    ? `${formatCurrency(safeToSpend.safe_to_spend_daily, true, safeToSpend.currency || "USD")} / day`
                    : "—"}
                </div>
                <div className="text-[10px] text-[var(--text-secondary)] mt-0.5">
                  {safeToSpend
                    ? `${safeToSpend.days_remaining_in_month} days remaining this month`
                    : "FINORA Intelligence Engine"}
                </div>
              </div>
            </div>
          </div>

          {/* Privacy & Guardrails Disclosure */}
          <div className="card p-5 bg-[var(--surface-2)]">
            <div className="flex items-start gap-2.5">
              <ShieldCheck className="w-4 h-4 text-[var(--blue-primary)] shrink-0 mt-0.5" />
              <div>
                <div className="text-xs font-semibold text-[var(--text-primary)]">
                  Cryptographically Protected
                </div>
                <p className="text-[11px] text-[var(--text-secondary)] mt-1 leading-relaxed">
                  Queries are analyzed client-side and against your private local FastAPI intelligence instance. Your financial records are never shared with third-party training datasets.
                </p>
              </div>
            </div>
          </div>
        </motion.div>
      </div>
    </motion.div>
  );
};

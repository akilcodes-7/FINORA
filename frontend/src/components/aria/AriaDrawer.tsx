"use client";

import React, { useState } from "react";
import { Drawer } from "@/components/common/Drawer";
import { Sparkles, Send, Bot, User, CheckCircle2, ShieldCheck } from "lucide-react";
import { finoraApi } from "@/lib/api";

interface AriaDrawerProps {
  isOpen: boolean;
  onClose: () => void;
}

interface Message {
  role: "aria" | "user";
  text: string;
  time: string;
}

export const AriaDrawer: React.FC<AriaDrawerProps> = ({ isOpen, onClose }) => {
  const [messages, setMessages] = useState<Message[]>([
    {
      role: "aria",
      text: "ORION is connected to your authenticated FINORA ledger. Your intelligent financial companion—ask about your runway, affordability, or recurring subscriptions.",
      time: "Ready",
    },
  ]);
  const [input, setInput] = useState("");
  const [isTyping, setIsTyping] = useState(false);

  const quickPrompts = [
    "What is my verified runway?",
    "Can I afford a $1,500 vacation?",
    "Which subscriptions should I cancel?",
    "Simulate trimming dining by $200",
  ];

  const handleSend = async (queryText?: string) => {
    const textToSend = queryText || input;
    if (!textToSend.trim()) return;

    const userMsg: Message = {
      role: "user",
      text: textToSend.trim(),
      time: "Just now",
    };

    setMessages((prev) => [...prev, userMsg]);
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
          role: "aria",
          text: reply,
          time: "Just now",
        },
      ]);
    } catch {
      setMessages((prev) => [
        ...prev,
        {
          role: "aria",
          text: "ORION could not reach the FINORA Intelligence Engine right now. Please try again.",
          time: "Just now",
        },
      ]);
    } finally {
      setIsTyping(false);
    }
  };

  return (
    <Drawer
      isOpen={isOpen}
      onClose={onClose}
      title="ORION"
      description="FINORA Intelligence Engine · Your intelligent financial companion."
      width="md"
    >
      <div className="flex flex-col h-[75vh] justify-between">
        {/* Holographic Header Card */}
        <div className="p-3.5 mb-3 rounded-2xl bg-[var(--surface-2)] border border-[var(--border)] flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-[var(--blue-light)] text-[var(--blue-primary)] flex items-center justify-center">
              <Sparkles className="w-4 h-4 animate-pulse" />
            </div>
            <div>
              <div className="text-xs font-semibold text-[var(--text-primary)]">
                ORION
              </div>
              <div className="text-[10px] text-[var(--text-muted)] flex items-center gap-1.5 mt-0.5">
                <span className="w-1.5 h-1.5 rounded-full bg-[var(--success)]" />
                FINORA Intelligence Engine
              </div>
            </div>
          </div>
          <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-[var(--success-light)] text-[var(--success)]">
            Active
          </span>
        </div>

        {/* Messages Stream */}
        <div className="flex-1 overflow-y-auto space-y-3.5 pr-1">
          {messages.map((m, idx) => (
            <div
              key={idx}
              className={`flex gap-2.5 text-xs ${
                m.role === "user" ? "justify-end" : "justify-start"
              }`}
            >
              {m.role === "aria" && (
                <div className="w-6 h-6 rounded-lg bg-[var(--blue-light)] text-[var(--blue-primary)] flex items-center justify-center shrink-0 mt-0.5">
                  <Bot className="w-3.5 h-3.5" />
                </div>
              )}

              <div
                className={`p-3.5 rounded-2xl max-w-[85%] leading-relaxed ${
                  m.role === "user"
                    ? "bg-[var(--blue-primary)] text-white shadow-sm"
                    : "bg-[var(--surface-2)] text-[var(--text-primary)] border border-[var(--border)]"
                }`}
              >
                <div className="whitespace-pre-line">{m.text}</div>
                <div
                  className={`text-[9px] mt-1 text-right ${
                    m.role === "user" ? "text-blue-100" : "text-[var(--text-muted)]"
                  }`}
                >
                  {m.time}
                </div>
              </div>
            </div>
          ))}

          {isTyping && (
            <div className="flex items-center gap-2 text-xs text-[var(--blue-primary)] p-2">
              <span className="w-2 h-2 rounded-full bg-[var(--blue-primary)] animate-ping" />
              <span>ORION is analyzing verified financial context...</span>
            </div>
          )}
        </div>

        {/* Quick Prompts */}
        <div className="pt-3 border-t border-[var(--border)] space-y-2 shrink-0">
          <div className="flex gap-1.5 overflow-x-auto pb-1">
            {quickPrompts.map((p) => (
              <button
                key={p}
                onClick={() => handleSend(p)}
                className="px-2.5 py-1 rounded-full text-[10px] font-medium whitespace-nowrap bg-[var(--surface)] hover:bg-[var(--surface-hover)] text-[var(--text-secondary)] hover:text-[var(--text-primary)] border border-[var(--border)] transition-colors cursor-pointer shrink-0"
              >
                {p}
              </button>
            ))}
          </div>

          {/* Input Box */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleSend();
            }}
            className="flex items-center gap-2"
          >
            <input
              type="text"
              placeholder="Ask ORION about your finances..."
              value={input}
              onChange={(e) => setInput(e.target.value)}
              className="flex-1 px-3.5 py-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] focus:border-[var(--blue-primary)] focus:outline-none text-[var(--text-primary)] text-xs placeholder:text-[var(--text-muted)] transition-colors"
            />
            <button
              type="submit"
              className="p-2.5 rounded-xl bg-[var(--blue-primary)] hover:bg-[var(--blue-hover)] text-white font-semibold transition-colors cursor-pointer shrink-0 shadow-sm"
              aria-label="Send message to ORION"
            >
              <Send className="w-4 h-4" />
            </button>
          </form>
        </div>
      </div>
    </Drawer>
  );
};

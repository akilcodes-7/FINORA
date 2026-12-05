"use client";

import React, { useEffect } from "react";
import { useRouter } from "next/navigation";
import { ShieldCheck } from "lucide-react";
import { useAuth } from "@/lib/auth";

export function AuthGuard({ children }: { children: React.ReactNode }) {
  const { user, isLoading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!isLoading && !user) {
      router.replace("/login");
    }
  }, [isLoading, user, router]);

  if (isLoading || !user) {
    return (
      <div
        className="min-h-screen flex flex-col items-center justify-center gap-4 px-4"
        style={{ background: "var(--bg-base)", color: "var(--text-primary)" }}
      >
        <div
          className="w-12 h-12 rounded-2xl flex items-center justify-center text-white font-extrabold text-lg animate-pulse"
          style={{ background: "var(--blue-primary)", boxShadow: "var(--shadow-blue)" }}
        >
          F
        </div>
        <div className="flex items-center gap-2 text-sm font-medium text-[var(--text-secondary)]">
          <ShieldCheck className="w-4 h-4 text-[var(--blue-primary)]" />
          <span>Verifying secure FINORA session…</span>
        </div>
      </div>
    );
  }

  return <>{children}</>;
}

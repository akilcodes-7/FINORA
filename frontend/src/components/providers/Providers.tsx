"use client";

import React from "react";
import { MotionConfig } from "framer-motion";
import { ThemeContext, useThemeProvider } from "@/lib/theme";
import { AuthProvider } from "@/lib/auth";

export function Providers({ children }: { children: React.ReactNode }) {
  const themeCtx = useThemeProvider();

  return (
    <MotionConfig reducedMotion="user">
      <ThemeContext.Provider value={themeCtx}>
        <AuthProvider>{children}</AuthProvider>
      </ThemeContext.Provider>
    </MotionConfig>
  );
}

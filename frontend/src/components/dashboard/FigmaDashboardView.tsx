"use client";

import React from "react";
import { OverviewView } from "./OverviewView";
import type { CashFlowMonth, Transaction, SavingsGoal } from "@/types/finance";

interface FigmaDashboardViewProps {
  cashFlow: CashFlowMonth[];
  transactions: Transaction[];
  goals?: SavingsGoal[];
  onOpenActivityModal: () => void;
  onOpenSimulatorModal: () => void;
  onOpenAriaChat: () => void;
  onNavigateTab?: (tab: string) => void;
}

export const FigmaDashboardView: React.FC<FigmaDashboardViewProps> = (props) => {
  return <OverviewView {...props} />;
};

export { OverviewView };

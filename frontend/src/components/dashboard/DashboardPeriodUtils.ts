export type DashboardPeriodPreset =
  | "this_month"
  | "last_month"
  | "3m"
  | "6m"
  | "this_year"
  | "overall"
  | "custom";

export interface PeriodBounds {
  startDate: string;
  endDate: string;
  label: string;
  hasEquivalentPrevious: boolean;
}

export function toLocalIsoDate(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

export function getDashboardPeriodBounds(
  preset: DashboardPeriodPreset,
  customStart: string,
  customEnd: string
): PeriodBounds {
  const now = new Date();
  const todayIso = toLocalIsoDate(now);

  if (preset === "this_month") {
    const start = new Date(now.getFullYear(), now.getMonth(), 1);
    return {
      startDate: toLocalIsoDate(start),
      endDate: todayIso,
      label: now.toLocaleDateString("en-IN", { month: "long", year: "numeric" }),
      hasEquivalentPrevious: true,
    };
  }
  if (preset === "last_month") {
    const start = new Date(now.getFullYear(), now.getMonth() - 1, 1);
    const end = new Date(now.getFullYear(), now.getMonth(), 0);
    return {
      startDate: toLocalIsoDate(start),
      endDate: toLocalIsoDate(end),
      label: start.toLocaleDateString("en-IN", { month: "long", year: "numeric" }),
      hasEquivalentPrevious: true,
    };
  }
  if (preset === "3m") {
    const start = new Date(now.getFullYear(), now.getMonth() - 2, 1);
    return {
      startDate: toLocalIsoDate(start),
      endDate: todayIso,
      label: "Last 3 Months",
      hasEquivalentPrevious: true,
    };
  }
  if (preset === "6m") {
    const start = new Date(now.getFullYear(), now.getMonth() - 5, 1);
    return {
      startDate: toLocalIsoDate(start),
      endDate: todayIso,
      label: "Last 6 Months",
      hasEquivalentPrevious: true,
    };
  }
  if (preset === "this_year") {
    const start = new Date(now.getFullYear(), 0, 1);
    return {
      startDate: toLocalIsoDate(start),
      endDate: todayIso,
      label: `Year ${now.getFullYear()}`,
      hasEquivalentPrevious: true,
    };
  }
  if (preset === "overall") {
    return {
      startDate: "2000-01-01",
      endDate: todayIso,
      label: "Overall History",
      hasEquivalentPrevious: false,
    };
  }
  const s = customStart || toLocalIsoDate(new Date(now.getFullYear(), now.getMonth(), 1));
  const e = customEnd && customEnd >= s ? customEnd : s;
  return {
    startDate: s,
    endDate: e,
    label: `${s} to ${e}`,
    hasEquivalentPrevious: true,
  };
}

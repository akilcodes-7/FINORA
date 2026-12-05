import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function getCurrencySymbol(currency: string = "INR"): string {
  const ccy = (currency || "INR").toUpperCase();
  if (ccy === "INR") return "₹";
  if (ccy === "USD") return "$";
  if (ccy === "EUR") return "€";
  if (ccy === "GBP") return "£";
  return `${ccy} `;
}

export function formatCurrency(
  amount: number,
  showDecimals: boolean = true,
  currency: string = "INR"
): string {
  const isNegative = amount < 0;
  const absAmount = Math.abs(amount);
  const ccy = (currency || "INR").toUpperCase();
  const locale = ccy === "INR" ? "en-IN" : "en-US";

  try {
    const formatted = new Intl.NumberFormat(locale, {
      style: "currency",
      currency: ccy,
      minimumFractionDigits: showDecimals ? 2 : 0,
      maximumFractionDigits: showDecimals ? 2 : 0,
    }).format(absAmount);
    return isNegative ? `-${formatted}` : formatted;
  } catch {
    const formatted = absAmount.toLocaleString(locale, {
      minimumFractionDigits: showDecimals ? 2 : 0,
      maximumFractionDigits: showDecimals ? 2 : 0,
    });
    return isNegative ? `-${ccy} ${formatted}` : `${ccy} ${formatted}`;
  }
}

export function formatCompactCurrency(
  amount: number,
  currency: string = "INR"
): string {
  const isNegative = amount < 0;
  const abs = Math.abs(amount);
  const ccy = (currency || "INR").toUpperCase();
  const symbol = ccy === "INR" ? "₹" : ccy === "USD" ? "$" : `${ccy} `;
  let formatted = "";

  if (ccy === "INR") {
    if (abs >= 10_000_000) {
      formatted = `${symbol}${(abs / 10_000_000).toFixed(2)}Cr`;
    } else if (abs >= 100_000) {
      formatted = `${symbol}${(abs / 100_000).toFixed(2)}L`;
    } else if (abs >= 1_000) {
      formatted = `${symbol}${(abs / 1_000).toFixed(1)}k`;
    } else {
      formatted = `${symbol}${abs.toFixed(0)}`;
    }
  } else if (abs >= 1_000_000) {
    formatted = `${symbol}${(abs / 1_000_000).toFixed(1)}M`;
  } else if (abs >= 1_000) {
    formatted = `${symbol}${(abs / 1_000).toFixed(1)}k`;
  } else {
    formatted = `${symbol}${abs.toFixed(0)}`;
  }

  return isNegative ? `-${formatted}` : formatted;
}

export function formatPercentage(val: number, showSign: boolean = false): string {
  const sign = showSign && val > 0 ? "+" : "";
  return `${sign}${val.toFixed(1)}%`;
}

export function formatDate(dateStr: string): string {
  try {
    const d = new Date(dateStr);
    return new Intl.DateTimeFormat("en-US", {
      month: "short",
      day: "numeric",
      year: "numeric"
    }).format(d);
  } catch {
    return dateStr;
  }
}

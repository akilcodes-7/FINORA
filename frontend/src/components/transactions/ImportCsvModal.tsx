"use client";

import React, { useState, useMemo } from "react";
import { Modal } from "@/components/common/Modal";
import { Button } from "@/components/common/Button";
import type { CsvImportResult } from "@/lib/api";
import {
  Upload,
  FileSpreadsheet,
  CheckCircle2,
  AlertTriangle,
  XCircle,
} from "lucide-react";

interface ImportCsvModalProps {
  isOpen: boolean;
  onClose: () => void;
  onImportCsv: (file: File, currency?: string) => Promise<CsvImportResult>;
}

interface ParsedCsv {
  headers: string[];
  rows: string[][];
}

interface ColumnMapping {
  dateCol: string;
  descriptionCol: string;
  merchantCol: string;
  typeCol: string;
  amountCol: string;
  debitCol: string;
  creditCol: string;
  currencyCol: string;
  paymentMethodCol: string;
  referenceIdCol: string;
}

interface PreviewRow {
  rowNumber: number;
  dateRaw: string;
  descriptionRaw: string;
  currencyRaw: string;
  amountValue: number | null;
  typeLabel: "Income" | "Expense" | "Transfer" | "Refund" | "Invalid";
  status: "valid" | "duplicate" | "invalid";
  error?: string;
}

const DATE_ALIASES = ["date", "transactiondate", "posteddate", "postingdate", "txndate", "valuedate"];
const DESC_ALIASES = [
  "description",
  "narration",
  "details",
  "memo",
  "transactiondescription",
  "particulars",
];
const MERCHANT_ALIASES = ["merchant", "merchantname", "payee", "counterparty"];
const TYPE_ALIASES = ["transactiontype", "type", "txtype", "drcr"];
const AMOUNT_ALIASES = ["amount", "transactionamount"];
const DEBIT_ALIASES = ["debit", "withdrawal", "withdrawals", "dr"];
const CREDIT_ALIASES = ["credit", "deposit", "deposits", "cr"];
const CURRENCY_ALIASES = ["currency", "ccy", "curr"];
const PAYMENT_METHOD_ALIASES = ["paymentmethod", "method", "mode", "channel"];
const REFERENCE_ID_ALIASES = ["referenceid", "reference", "refid", "utr", "rrn", "txnid", "transactionid"];

function normalizeHeader(h: string): string {
  return h.toLowerCase().replace(/[^a-z]/g, "");
}

function parseCsvText(text: string): ParsedCsv {
  const clean = text.replace(/^\uFEFF/, "");
  const rows: string[][] = [];
  let currentRow: string[] = [];
  let currentField = "";
  let inQuotes = false;

  for (let i = 0; i < clean.length; i++) {
    const ch = clean[i];
    const next = clean[i + 1];

    if (inQuotes) {
      if (ch === '"' && next === '"') {
        currentField += '"';
        i++;
      } else if (ch === '"') {
        inQuotes = false;
      } else {
        currentField += ch;
      }
    } else if (ch === '"') {
      inQuotes = true;
    } else if (ch === ",") {
      currentRow.push(currentField.trim());
      currentField = "";
    } else if (ch === "\r" && next === "\n") {
      currentRow.push(currentField.trim());
      if (currentRow.some((c) => c !== "")) rows.push(currentRow);
      currentRow = [];
      currentField = "";
      i++;
    } else if (ch === "\n" || ch === "\r") {
      currentRow.push(currentField.trim());
      if (currentRow.some((c) => c !== "")) rows.push(currentRow);
      currentRow = [];
      currentField = "";
    } else {
      currentField += ch;
    }
  }
  currentRow.push(currentField.trim());
  if (currentRow.some((c) => c !== "")) rows.push(currentRow);

  if (rows.length === 0) return { headers: [], rows: [] };
  return { headers: rows[0], rows: rows.slice(1) };
}

function autoDetectMapping(headers: string[]): ColumnMapping {
  const findMatch = (aliases: string[]) =>
    headers.find((h) => aliases.includes(normalizeHeader(h))) ?? "";

  const descMatch = findMatch(DESC_ALIASES);
  const merchantMatch = findMatch(MERCHANT_ALIASES);

  return {
    dateCol: findMatch(DATE_ALIASES),
    descriptionCol: descMatch || merchantMatch,
    merchantCol: merchantMatch,
    typeCol: findMatch(TYPE_ALIASES),
    amountCol: findMatch(AMOUNT_ALIASES),
    debitCol: findMatch(DEBIT_ALIASES),
    creditCol: findMatch(CREDIT_ALIASES),
    currencyCol: findMatch(CURRENCY_ALIASES),
    paymentMethodCol: findMatch(PAYMENT_METHOD_ALIASES),
    referenceIdCol: findMatch(REFERENCE_ID_ALIASES),
  };
}

function isSupportedDate(raw: string): boolean {
  const s = raw.trim();
  if (!s) return false;
  return (
    /^\d{4}-\d{2}-\d{2}$/.test(s) ||
    /^\d{2}\/\d{2}\/\d{4}$/.test(s) ||
    /^\d{2}-\d{2}-\d{4}$/.test(s) ||
    /^\d{1,2}[\s-][A-Za-z]{3}[\s-]\d{4}$/.test(s)
  );
}

function parsePreviewAmount(raw: string): number | null {
  let s = raw
    .trim()
    .replace(/₹/g, "")
    .replace(/INR/gi, "")
    .replace(/,/g, "")
    .replace(/\s+/g, "");
  if (!s) return null;
  if (s.startsWith("(") && s.endsWith(")")) {
    s = "-" + s.slice(1, -1);
  }
  if (!/^[+-]?\d+(\.\d+)?$/.test(s)) return null;
  const num = Number(s);
  if (!Number.isFinite(num) || num === 0) return null;
  return Math.round(num * 100) / 100;
}

function escapeCsvCell(val: string): string {
  if (/[",\r\n]/.test(val)) {
    return `"${val.replace(/"/g, '""')}"`;
  }
  return val;
}

export const ImportCsvModal: React.FC<ImportCsvModalProps> = ({
  isOpen,
  onClose,
  onImportCsv,
}) => {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [parsed, setParsed] = useState<ParsedCsv>({ headers: [], rows: [] });
  const [mapping, setMapping] = useState<ColumnMapping>({
    dateCol: "",
    descriptionCol: "",
    merchantCol: "",
    typeCol: "",
    amountCol: "",
    debitCol: "",
    creditCol: "",
    currencyCol: "",
    paymentMethodCol: "",
    referenceIdCol: "",
  });
  const [isImporting, setIsImporting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<CsvImportResult | null>(null);
  const [confirmedCurrency, setConfirmedCurrency] = useState<string>("");

  const currencyDetection = useMemo(() => {
    if (parsed.headers.length === 0) {
      return { status: "none" as const, detected: null as string | null, currencies: [] as string[] };
    }
    const idx = (col: string) => (col ? parsed.headers.indexOf(col) : -1);
    const ccyIdx = idx(mapping.currencyCol);
    if (ccyIdx >= 0) {
      const found = Array.from(
        new Set(
          parsed.rows
            .map((r) => (r[ccyIdx] ?? "").trim().toUpperCase())
            .filter((v) => /^[A-Z]{3}$/.test(v))
        )
      );
      if (found.length > 1) return { status: "mixed" as const, detected: null, currencies: found };
      if (found.length === 1) return { status: "explicit" as const, detected: found[0], currencies: found };
    }
    const amtCols = [idx(mapping.amountCol), idx(mapping.debitCol), idx(mapping.creditCol)].filter((i) => i >= 0);
    const symFound = new Set<string>();
    for (const row of parsed.rows) {
      for (const ci of amtCols) {
        const raw = row[ci] ?? "";
        if (/₹|\bRs\.?\b|\bINR\b/i.test(raw)) symFound.add("INR");
        else if (/\$|\bUSD\b/i.test(raw)) symFound.add("USD");
        else if (/€|\bEUR\b/i.test(raw)) symFound.add("EUR");
        else if (/£|\bGBP\b/i.test(raw)) symFound.add("GBP");
      }
    }
    if (symFound.size > 1) return { status: "mixed" as const, detected: null, currencies: Array.from(symFound) };
    if (symFound.size === 1) {
      const only = Array.from(symFound)[0];
      return { status: "symbol" as const, detected: only, currencies: [only] };
    }
    return { status: "uncertain" as const, detected: null, currencies: [] };
  }, [parsed, mapping]);

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    setError(null);
    setResult(null);
    const file = e.target.files?.[0] ?? null;
    if (!file) {
      setSelectedFile(null);
      setParsed({ headers: [], rows: [] });
      return;
    }
    if (!file.name.toLowerCase().endsWith(".csv")) {
      setError("Please select a valid .csv file.");
      setSelectedFile(null);
      setParsed({ headers: [], rows: [] });
      return;
    }

    try {
      const text = await file.text();
      const csvData = parseCsvText(text);
      if (csvData.headers.length === 0) {
        setError("CSV file is empty or missing a header row.");
        setSelectedFile(null);
        setParsed({ headers: [], rows: [] });
        return;
      }
      setSelectedFile(file);
      setParsed(csvData);
      setMapping(autoDetectMapping(csvData.headers));
    } catch {
      setError("Could not read the selected CSV file.");
    }
  };

  const previewRows = useMemo<PreviewRow[]>(() => {
    if (parsed.headers.length === 0) return [];
    const idx = (col: string) => (col ? parsed.headers.indexOf(col) : -1);
    const dIdx = idx(mapping.dateCol);
    const descIdx = idx(mapping.descriptionCol);
    const typeIdx = idx(mapping.typeCol);
    const amtIdx = idx(mapping.amountCol);
    const debIdx = idx(mapping.debitCol);
    const credIdx = idx(mapping.creditCol);
    const ccyIdx = idx(mapping.currencyCol);
    const refIdx = idx(mapping.referenceIdCol);

    const seenKeys = new Set<string>();

    return parsed.rows.map((row, i) => {
      const rowNumber = i + 2;
      const dateRaw = dIdx >= 0 ? row[dIdx] ?? "" : "";
      const descriptionRaw = descIdx >= 0 ? row[descIdx] ?? "" : "";
      const fallbackCcy = currencyDetection.detected || confirmedCurrency || "INR";
      const currencyRaw = ccyIdx >= 0 ? (row[ccyIdx] ?? "").trim().toUpperCase() || fallbackCcy : fallbackCcy;
      const refRaw = refIdx >= 0 ? (row[refIdx] ?? "").trim() : "";

      if (!isSupportedDate(dateRaw)) {
        return {
          rowNumber,
          dateRaw,
          descriptionRaw,
          currencyRaw,
          amountValue: null,
          typeLabel: "Invalid",
          status: "invalid",
          error: "Invalid or missing date",
        };
      }
      if (!descriptionRaw.trim()) {
        return {
          rowNumber,
          dateRaw,
          descriptionRaw,
          currencyRaw,
          amountValue: null,
          typeLabel: "Invalid",
          status: "invalid",
          error: "Description is required",
        };
      }

      let amountValue: number | null = null;
      if (amtIdx >= 0 && (row[amtIdx] ?? "").trim()) {
        amountValue = parsePreviewAmount(row[amtIdx]);
      } else {
        const cred =
          credIdx >= 0 && (row[credIdx] ?? "").trim()
            ? parsePreviewAmount(row[credIdx])
            : null;
        const deb =
          debIdx >= 0 && (row[debIdx] ?? "").trim()
            ? parsePreviewAmount(row[debIdx])
            : null;
        if (cred !== null) amountValue = Math.abs(cred);
        else if (deb !== null) amountValue = -Math.abs(deb);
      }

      if (amountValue === null) {
        return {
          rowNumber,
          dateRaw,
          descriptionRaw,
          currencyRaw,
          amountValue: null,
          typeLabel: "Invalid",
          status: "invalid",
          error: "Invalid or zero amount",
        };
      }

      let typeLabel: PreviewRow["typeLabel"] = amountValue > 0 ? "Income" : "Expense";
      if (typeIdx >= 0) {
        const rawType = (row[typeIdx] ?? "").trim().toLowerCase();
        if (rawType === "income" || rawType === "cr" || rawType === "credit") {
          typeLabel = "Income";
        } else if (rawType === "expense" || rawType === "dr" || rawType === "debit") {
          typeLabel = "Expense";
        } else if (rawType === "transfer") {
          typeLabel = "Transfer";
        } else if (rawType === "refund") {
          typeLabel = "Refund";
        } else {
          return {
            rowNumber,
            dateRaw,
            descriptionRaw,
            currencyRaw,
            amountValue,
            typeLabel: "Invalid",
            status: "invalid",
            error: `Unsupported transaction_type '${row[typeIdx] ?? ""}'`,
          };
        }
      }

      const dedupeSignature = `${dateRaw.trim()}|${descriptionRaw
        .trim()
        .toLowerCase()}|${Math.abs(amountValue).toFixed(2)}|${typeLabel}|${refRaw.toLowerCase()}`;
      const isDup = seenKeys.has(dedupeSignature);
      seenKeys.add(dedupeSignature);

      return {
        rowNumber,
        dateRaw,
        descriptionRaw,
        currencyRaw,
        amountValue: Math.abs(amountValue),
        typeLabel,
        status: isDup ? "duplicate" : "valid",
        error: isDup ? "Duplicate row in file" : undefined,
      };
    });
  }, [parsed, mapping, confirmedCurrency, currencyDetection.detected]);

  const mappingComplete =
    Boolean(mapping.dateCol) &&
    Boolean(mapping.descriptionCol) &&
    Boolean(mapping.amountCol || mapping.debitCol || mapping.creditCol);

  const handleConfirmImport = async () => {
    if (!selectedFile) return;
    if (!mappingComplete) {
      setError("Please map Date, Description, and Amount (or Debit/Credit) columns.");
      return;
    }

    setError(null);
    setIsImporting(true);
    try {
      // Build a normalized CSV file preserving all mapped semantic columns
      const idx = (col: string) => (col ? parsed.headers.indexOf(col) : -1);
      const dIdx = idx(mapping.dateCol);
      const descIdx = idx(mapping.descriptionCol);
      const merchIdx = idx(mapping.merchantCol);
      const typeIdx = idx(mapping.typeCol);
      const amtIdx = idx(mapping.amountCol);
      const debIdx = idx(mapping.debitCol);
      const credIdx = idx(mapping.creditCol);
      const ccyIdx = idx(mapping.currencyCol);
      const pmIdx = idx(mapping.paymentMethodCol);
      const refIdx = idx(mapping.referenceIdCol);

      const useSingleAmount = amtIdx >= 0;
      const outHeaders = ["date", "description"];
      if (merchIdx >= 0) outHeaders.push("merchant_name");
      if (typeIdx >= 0) outHeaders.push("transaction_type");
      if (useSingleAmount) outHeaders.push("amount");
      else outHeaders.push("debit", "credit");
      if (ccyIdx >= 0) outHeaders.push("currency");
      if (pmIdx >= 0) outHeaders.push("payment_method");
      if (refIdx >= 0) outHeaders.push("reference_id");

      const lines = [outHeaders.join(",")];
      for (const row of parsed.rows) {
        const cells = [
          dIdx >= 0 ? row[dIdx] ?? "" : "",
          descIdx >= 0 ? row[descIdx] ?? "" : "",
        ];
        if (merchIdx >= 0) cells.push(row[merchIdx] ?? "");
        if (typeIdx >= 0) cells.push(row[typeIdx] ?? "");
        if (useSingleAmount) {
          cells.push(amtIdx >= 0 ? row[amtIdx] ?? "" : "");
        } else {
          cells.push(debIdx >= 0 ? row[debIdx] ?? "" : "");
          cells.push(credIdx >= 0 ? row[credIdx] ?? "" : "");
        }
        if (ccyIdx >= 0) cells.push(row[ccyIdx] ?? "");
        if (pmIdx >= 0) cells.push(row[pmIdx] ?? "");
        if (refIdx >= 0) cells.push(row[refIdx] ?? "");
        lines.push(cells.map((c) => escapeCsvCell(c)).join(","));
      }

      const normalizedFile = new File([lines.join("\n")], selectedFile.name, {
        type: "text/csv",
      });
      const ccyToSend =
        currencyDetection.status === "mixed"
          ? undefined
          : currencyDetection.detected || confirmedCurrency || undefined;
      const res = await onImportCsv(normalizedFile, ccyToSend);
      setResult(res);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to import bank statement."
      );
    } finally {
      setIsImporting(false);
    }
  };

  const handleCloseModal = () => {
    setSelectedFile(null);
    setParsed({ headers: [], rows: [] });
    setError(null);
    setResult(null);
    onClose();
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={handleCloseModal}
      title="Import Bank Statement (CSV)"
      description="Upload a UTF-8 CSV statement, verify column mapping and row validation, and persist accepted entries."
      maxWidth="lg"
    >
      <div className="space-y-4">
        {error && (
          <div
            role="alert"
            className="px-3.5 py-2.5 rounded-xl border text-xs font-medium"
            style={{
              background: "var(--danger-light)",
              borderColor: "var(--danger)",
              color: "var(--danger-text)",
            }}
          >
            {error}
          </div>
        )}

        {/* File Selection */}
        <label className="flex flex-col items-center justify-center p-5 rounded-2xl border-2 border-dashed border-[var(--border)] bg-[var(--surface-2)] hover:border-[var(--blue-primary)] transition-colors cursor-pointer text-center">
          <Upload className="w-6 h-6 text-[var(--blue-primary)] mb-2" />
          <span className="text-xs font-semibold text-[var(--text-primary)]">
            {selectedFile ? selectedFile.name : "Choose a .csv bank statement"}
          </span>
          <span className="text-[11px] text-[var(--text-muted)] mt-1">
            Supports YYYY-MM-DD, DD/MM/YYYY, DD-MM-YYYY, DD MMM YYYY · Strips ₹ / INR and commas
          </span>
          <input
            id="csv-file-input"
            type="file"
            accept=".csv,text/csv"
            onChange={(e) => void handleFileChange(e)}
            className="hidden"
          />
        </label>

        {/* Column Mapping */}
        {parsed.headers.length > 0 && !result && (
          <div className="p-4 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] space-y-3">
            <div className="flex items-center gap-2 text-xs font-semibold text-[var(--text-primary)]">
              <FileSpreadsheet className="w-4 h-4 text-[var(--blue-primary)]" />
              Column Mapping ({parsed.rows.length} rows detected)
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5 text-xs">
              {[
                { key: "dateCol" as const, label: "Date *" },
                { key: "descriptionCol" as const, label: "Description *" },
                { key: "typeCol" as const, label: "Type" },
                { key: "amountCol" as const, label: "Amount" },
                { key: "currencyCol" as const, label: "Currency" },
                { key: "merchantCol" as const, label: "Merchant" },
                { key: "debitCol" as const, label: "Debit" },
                { key: "creditCol" as const, label: "Credit" },
                { key: "paymentMethodCol" as const, label: "Method" },
                { key: "referenceIdCol" as const, label: "Ref ID" },
              ].map((field) => (
                <div key={field.key}>
                  <label className="block text-[10px] font-medium text-[var(--text-secondary)] mb-1">
                    {field.label}
                  </label>
                  <select
                    aria-label={field.label}
                    value={mapping[field.key]}
                    onChange={(e) =>
                      setMapping((prev) => ({
                        ...prev,
                        [field.key]: e.target.value,
                      }))
                    }
                    className="w-full px-2 py-1.5 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-xs text-[var(--text-primary)]"
                  >
                    <option value="">-- Unmapped --</option>
                    {parsed.headers.map((h) => (
                      <option key={h} value={h}>
                        {h}
                      </option>
                    ))}
                  </select>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Preview Table */}
        {previewRows.length > 0 && !result && (
          <div className="border border-[var(--border)] rounded-xl overflow-hidden">
            <div className="max-h-56 overflow-y-auto">
              <table className="w-full text-xs">
                <thead className="bg-[var(--surface-2)] border-b border-[var(--border)] text-[var(--text-muted)] text-left sticky top-0">
                  <tr>
                    <th className="py-2 px-3">Row</th>
                    <th className="py-2 px-3">Date</th>
                    <th className="py-2 px-3">Description</th>
                    <th className="py-2 px-3">Type</th>
                    <th className="py-2 px-3 text-right">Amount</th>
                    <th className="py-2 px-3">Pre-Check</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border)]">
                  {previewRows.slice(0, 25).map((r) => (
                    <tr key={r.rowNumber}>
                      <td className="py-2 px-3 text-[var(--text-muted)]">
                        {r.rowNumber}
                      </td>
                      <td className="py-2 px-3">{r.dateRaw || "—"}</td>
                      <td className="py-2 px-3 truncate max-w-[180px]">
                        {r.descriptionRaw || "—"}
                      </td>
                      <td className="py-2 px-3">{r.typeLabel}</td>
                      <td className="py-2 px-3 text-right tabular-nums">
                        {r.amountValue !== null
                          ? `${r.currencyRaw === "INR" ? "₹" : r.currencyRaw === "USD" ? "$" : `${r.currencyRaw} `}${r.amountValue.toFixed(2)}`
                          : "—"}
                      </td>
                      <td className="py-2 px-3">
                        {r.status === "valid" ? (
                          <span className="text-[var(--success)] font-medium">
                            Ready
                          </span>
                        ) : r.status === "duplicate" ? (
                          <span className="text-[var(--warning)] font-medium">
                            Duplicate
                          </span>
                        ) : (
                          <span className="text-[var(--danger)] font-medium">
                            {r.error}
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* Import Result Summary */}
        {result && (
          <div className="p-4 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] space-y-3">
            <div className="text-xs font-bold text-[var(--text-primary)]">
              Import Summary (Batch #{result.batch_id})
            </div>
            <div className="grid grid-cols-3 gap-3 text-xs">
              <div className="p-3 rounded-lg bg-[var(--surface)] border border-[var(--border)]">
                <div className="flex items-center gap-1.5 text-[var(--success)] font-semibold">
                  <CheckCircle2 className="w-3.5 h-3.5" /> Accepted
                </div>
                <div className="text-xl font-bold mt-1 tabular-nums">
                  {result.imported}
                </div>
              </div>
              <div className="p-3 rounded-lg bg-[var(--surface)] border border-[var(--border)]">
                <div className="flex items-center gap-1.5 text-[var(--warning)] font-semibold">
                  <AlertTriangle className="w-3.5 h-3.5" /> Duplicates
                </div>
                <div className="text-xl font-bold mt-1 tabular-nums">
                  {result.duplicates}
                </div>
              </div>
              <div className="p-3 rounded-lg bg-[var(--surface)] border border-[var(--border)]">
                <div className="flex items-center gap-1.5 text-[var(--danger)] font-semibold">
                  <XCircle className="w-3.5 h-3.5" /> Rejected
                </div>
                <div className="text-xl font-bold mt-1 tabular-nums">
                  {result.failed}
                </div>
              </div>
            </div>

            {result.type_counts && (
              <div className="grid grid-cols-4 gap-2 text-[11px] pt-1">
                {(["INCOME", "EXPENSE", "TRANSFER", "REFUND"] as const).map((t) => (
                  <div
                    key={t}
                    className="px-2.5 py-1.5 rounded-lg bg-[var(--surface)] border border-[var(--border)] flex items-center justify-between"
                  >
                    <span className="text-[var(--text-muted)] font-medium">{t}</span>
                    <span className="font-bold tabular-nums">{result.type_counts?.[t] ?? 0}</span>
                  </div>
                ))}
              </div>
            )}

            {(result.currencies || typeof result.linked_refunds === "number") && (
              <div className="text-[11px] text-[var(--text-secondary)] flex flex-wrap gap-x-4 gap-y-1">
                {result.currencies && (
                  <span>
                    Currencies:{" "}
                    <strong>
                      {Object.entries(result.currencies)
                        .map(([k, v]) => `${k} (${v})`)
                        .join(", ")}
                    </strong>
                  </span>
                )}
                {typeof result.linked_refunds === "number" && (
                  <span>
                    Refunds linked: <strong>{result.linked_refunds}</strong>
                    {result.unlinked_refunds ? ` · Unlinked: ${result.unlinked_refunds}` : ""}
                  </span>
                )}
              </div>
            )}

            {result.errors.length > 0 && (
              <div className="max-h-32 overflow-y-auto space-y-1 pt-2 border-t border-[var(--border)]">
                {result.errors.map((err) => (
                  <div
                    key={`${err.row}-${err.error}`}
                    className="text-[11px] text-[var(--danger-text)]"
                  >
                    Row {err.row}: {err.error}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Currency Detection Banner */}
        {parsed.headers.length > 0 && !result && (
          <div className="p-3 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div>
              {currencyDetection.status === "mixed" ? (
                <span className="text-[var(--warning)] font-semibold">
                  Multiple currencies detected ({currencyDetection.currencies.join(", ")}). Each row&apos;s original currency will be preserved without conversion.
                </span>
              ) : currencyDetection.detected ? (
                <span className="text-[var(--text-secondary)]">
                  Detected statement currency: <strong className="text-[var(--text-primary)]">{currencyDetection.detected}</strong>{" "}
                  ({currencyDetection.status === "explicit" ? "from currency column" : "from currency symbol"})
                </span>
              ) : (
                <span className="text-[var(--warning)] font-semibold">
                  Statement currency could not be reliably detected. Please confirm currency before importing:
                </span>
              )}
            </div>
            {currencyDetection.status === "uncertain" && (
              <select
                value={confirmedCurrency}
                onChange={(e) => setConfirmedCurrency(e.target.value)}
                aria-label="Confirm statement currency"
                className="px-2.5 py-1.5 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-xs font-semibold text-[var(--text-primary)]"
              >
                <option value="">Select currency...</option>
                <option value="INR">INR (₹)</option>
                <option value="USD">USD ($)</option>
                <option value="EUR">EUR (€)</option>
                <option value="GBP">GBP (£)</option>
                <option value="SGD">SGD</option>
                <option value="AED">AED</option>
              </select>
            )}
          </div>
        )}

        {/* Actions */}
        <div className="flex items-center justify-end gap-3 pt-3 border-t border-[var(--border)]">
          <Button type="button" variant="ghost" onClick={handleCloseModal}>
            {result ? "Done" : "Cancel"}
          </Button>
          {!result && (
            <Button
              type="button"
              variant="primary"
              disabled={
                !selectedFile ||
                !mappingComplete ||
                isImporting ||
                (currencyDetection.status === "uncertain" && !confirmedCurrency)
              }
              onClick={() => void handleConfirmImport()}
            >
              {isImporting ? "Importing..." : "Import Statement"}
            </Button>
          )}
        </div>
      </div>
    </Modal>
  );
};

"use client";

import React, { useState } from "react";
import { Modal } from "@/components/common/Modal";
import { Button } from "@/components/common/Button";
import { Account, Transaction } from "@/types/finance";
import { formatCurrency } from "@/lib/utils";
import { Plus, Wallet } from "lucide-react";

interface AddTransactionModalProps {
  isOpen: boolean;
  onClose: () => void;
  accounts: Account[];
  onCreateAccount: (input: {
    name: string;
    type: Account["type"];
    balance?: number;
    institution?: string;
    mask?: string;
  }) => Promise<Account>;
  onAddTransaction: (tx: Omit<Transaction, "id" | "status">) => Promise<void>;
}

export const AddTransactionModal: React.FC<AddTransactionModalProps> = ({
  isOpen,
  onClose,
  accounts,
  onCreateAccount,
  onAddTransaction,
}) => {
  const [type, setType] = useState<"expense" | "income">("expense");
  const [merchant, setMerchant] = useState("");
  const [amount, setAmount] = useState("");
  const [category, setCategory] = useState<string>("Dining & food");
  const [selectedAccountId, setSelectedAccountId] = useState<string>("");
  const [description, setDescription] = useState("");
  const [date, setDate] = useState(() => new Date().toISOString().split("T")[0]);
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Inline account creation state when user has no accounts (or clicks "+ New Account")
  const [showNewAccountForm, setShowNewAccountForm] = useState(false);
  const [newAccName, setNewAccName] = useState("");
  const [newAccType, setNewAccType] = useState<Account["type"]>("checking");
  const [newAccBalance, setNewAccBalance] = useState("0.00");
  const [newAccInstitution, setNewAccInstitution] = useState("");
  const [isCreatingAccount, setIsCreatingAccount] = useState(false);

  const activeAccount =
    accounts.find((a) => a.id === selectedAccountId) ?? accounts[0] ?? null;

  const handleCreateAccount = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (!newAccName.trim()) {
      setError("Please enter an account name.");
      return;
    }

    const parsedBalance = parseFloat(newAccBalance || "0");
    if (isNaN(parsedBalance)) {
      setError("Please enter a valid opening balance.");
      return;
    }

    setIsCreatingAccount(true);
    try {
      const created = await onCreateAccount({
        name: newAccName.trim(),
        type: newAccType,
        balance: parsedBalance,
        institution: newAccInstitution.trim() || "Primary Institution",
      });
      setSelectedAccountId(created.id);
      setNewAccName("");
      setNewAccBalance("0.00");
      setNewAccInstitution("");
      setShowNewAccountForm(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create account.");
    } finally {
      setIsCreatingAccount(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (!activeAccount) {
      setError("Please create or select an account before recording a transaction.");
      return;
    }

    const parsedAmount = parseFloat(amount);
    if (isNaN(parsedAmount) || parsedAmount <= 0) {
      setError("Please enter a valid amount greater than 0.");
      return;
    }

    setIsSubmitting(true);
    try {
      await onAddTransaction({
        merchant: merchant.trim() || (type === "income" ? "Client Payout" : "Retail Merchant"),
        amount: type === "expense" ? -Math.abs(parsedAmount) : Math.abs(parsedAmount),
        category: type === "income" ? "Income" : category,
        account: activeAccount.name,
        accountId: activeAccount.id,
        description:
          description.trim() ||
          `${merchant.trim() || (type === "income" ? "Income" : category)} entry`,
        date,
        type,
      });

      setMerchant("");
      setAmount("");
      setDescription("");
      setError(null);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save transaction.");
    } finally {
      setIsSubmitting(false);
    }
  };

  const needsAccount = accounts.length === 0 || showNewAccountForm;

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title="Record Transaction"
      description="Add a verified ledger entry to update your real-time cash flow and account balance."
      maxWidth="md"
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

        {needsAccount ? (
          <form
            onSubmit={handleCreateAccount}
            className="p-4 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] space-y-3"
          >
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-xs font-semibold text-[var(--text-primary)]">
                <Wallet className="w-4 h-4 text-[var(--blue-primary)]" />
                {accounts.length === 0
                  ? "Create Your First Account"
                  : "Create New Account"}
              </div>
              {accounts.length > 0 && (
                <button
                  type="button"
                  onClick={() => setShowNewAccountForm(false)}
                  className="text-xs text-[var(--text-secondary)] hover:text-[var(--text-primary)] cursor-pointer"
                >
                  Back to accounts
                </button>
              )}
            </div>

            {accounts.length === 0 && (
              <p className="text-xs text-[var(--text-secondary)]">
                Transactions must be linked to an account you own. Create an account below to get started.
              </p>
            )}

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label
                  htmlFor="new-account-name"
                  className="block text-xs font-medium text-[var(--text-secondary)] mb-1"
                >
                  Account Name
                </label>
                <input
                  id="new-account-name"
                  type="text"
                  required
                  placeholder="e.g. Primary Checking"
                  value={newAccName}
                  onChange={(e) => setNewAccName(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-[var(--surface)] border border-[var(--border)] focus:border-[var(--blue-primary)] focus:outline-none text-[var(--text-primary)] text-sm"
                />
              </div>
              <div>
                <label
                  htmlFor="new-account-type"
                  className="block text-xs font-medium text-[var(--text-secondary)] mb-1"
                >
                  Account Type
                </label>
                <select
                  id="new-account-type"
                  value={newAccType}
                  onChange={(e) => setNewAccType(e.target.value as Account["type"])}
                  className="w-full px-3 py-2 rounded-xl bg-[var(--surface)] border border-[var(--border)] focus:border-[var(--blue-primary)] focus:outline-none text-[var(--text-primary)] text-sm cursor-pointer"
                >
                  <option value="checking">Checking</option>
                  <option value="savings">Savings</option>
                  <option value="investment">Investment</option>
                  <option value="credit">Credit</option>
                </select>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label
                  htmlFor="new-account-balance"
                  className="block text-xs font-medium text-[var(--text-secondary)] mb-1"
                >
                  Opening Balance ($)
                </label>
                <input
                  id="new-account-balance"
                  type="number"
                  step="0.01"
                  value={newAccBalance}
                  onChange={(e) => setNewAccBalance(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-[var(--surface)] border border-[var(--border)] focus:border-[var(--blue-primary)] focus:outline-none text-[var(--text-primary)] text-sm tabular-nums"
                />
              </div>
              <div>
                <label
                  htmlFor="new-account-institution"
                  className="block text-xs font-medium text-[var(--text-secondary)] mb-1"
                >
                  Institution (Optional)
                </label>
                <input
                  id="new-account-institution"
                  type="text"
                  placeholder="e.g. Mercury, Chase"
                  value={newAccInstitution}
                  onChange={(e) => setNewAccInstitution(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-[var(--surface)] border border-[var(--border)] focus:border-[var(--blue-primary)] focus:outline-none text-[var(--text-primary)] text-sm"
                />
              </div>
            </div>

            <div className="flex justify-end pt-1">
              <Button type="submit" variant="primary" disabled={isCreatingAccount}>
                {isCreatingAccount ? "Creating..." : "Create Account"}
              </Button>
            </div>
          </form>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-4">
            {/* Type Toggle */}
            <div className="grid grid-cols-2 gap-2 p-1 rounded-xl bg-[var(--surface-2)] border border-[var(--border)]">
              <button
                type="button"
                onClick={() => setType("expense")}
                className={`py-2 text-xs font-semibold rounded-lg transition-all cursor-pointer ${
                  type === "expense"
                    ? "bg-[var(--surface)] text-[var(--danger)] shadow-sm border border-[var(--border)]"
                    : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                }`}
              >
                Expense
              </button>
              <button
                type="button"
                onClick={() => setType("income")}
                className={`py-2 text-xs font-semibold rounded-lg transition-all cursor-pointer ${
                  type === "income"
                    ? "bg-[var(--surface)] text-[var(--success)] shadow-sm border border-[var(--border)]"
                    : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                }`}
              >
                Income
              </button>
            </div>

            {/* Amount Input */}
            <div>
              <label
                htmlFor="tx-amount"
                className="block text-xs font-medium text-[var(--text-secondary)] mb-1.5"
              >
                Amount ($)
              </label>
              <div className="relative">
                <span className="absolute left-3.5 top-2.5 text-[var(--text-muted)] font-medium">
                  $
                </span>
                <input
                  id="tx-amount"
                  type="number"
                  step="0.01"
                  placeholder="0.00"
                  required
                  value={amount}
                  onChange={(e) => setAmount(e.target.value)}
                  className="w-full pl-8 pr-4 py-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] focus:border-[var(--blue-primary)] focus:outline-none text-[var(--text-primary)] text-sm font-semibold transition-colors tabular-nums"
                />
              </div>
            </div>

            {/* Merchant & Category */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label
                  htmlFor="tx-merchant"
                  className="block text-xs font-medium text-[var(--text-secondary)] mb-1.5"
                >
                  Merchant / Counterparty
                </label>
                <input
                  id="tx-merchant"
                  type="text"
                  placeholder="e.g. Whole Foods, Apple"
                  required
                  value={merchant}
                  onChange={(e) => setMerchant(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] focus:border-[var(--blue-primary)] focus:outline-none text-[var(--text-primary)] text-sm transition-colors"
                />
              </div>

              <div>
                <label
                  htmlFor="tx-category"
                  className="block text-xs font-medium text-[var(--text-secondary)] mb-1.5"
                >
                  Category
                </label>
                <select
                  id="tx-category"
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  disabled={type === "income"}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] focus:border-[var(--blue-primary)] focus:outline-none text-[var(--text-primary)] text-sm transition-colors cursor-pointer disabled:opacity-50"
                >
                  <option value="Bills & commitments">Bills & commitments</option>
                  <option value="Dining & food">Dining & food</option>
                  <option value="Groceries">Groceries</option>
                  <option value="Shopping & apparel">Shopping & apparel</option>
                  <option value="Transit & rides">Transit & rides</option>
                  <option value="Subscriptions">Subscriptions</option>
                  <option value="Health & fitness">Health & fitness</option>
                  <option value="Other">Other</option>
                </select>
              </div>
            </div>

            {/* Account & Date */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label
                    htmlFor="tx-account"
                    className="block text-xs font-medium text-[var(--text-secondary)]"
                  >
                    Account
                  </label>
                  <button
                    type="button"
                    onClick={() => setShowNewAccountForm(true)}
                    className="text-[11px] font-semibold text-[var(--blue-primary)] hover:underline flex items-center gap-0.5 cursor-pointer"
                  >
                    <Plus className="w-3 h-3" />
                    New
                  </button>
                </div>
                <select
                  id="tx-account"
                  value={activeAccount?.id ?? ""}
                  onChange={(e) => setSelectedAccountId(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] focus:border-[var(--blue-primary)] focus:outline-none text-[var(--text-primary)] text-sm transition-colors cursor-pointer"
                >
                  {accounts.map((acc) => (
                    <option key={acc.id} value={acc.id}>
                      {acc.name} ({acc.mask}) ·{" "}
                      {acc.balance !== null
                        ? formatCurrency(acc.balance)
                        : "Balance unavailable"}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label
                  htmlFor="tx-date"
                  className="block text-xs font-medium text-[var(--text-secondary)] mb-1.5"
                >
                  Date
                </label>
                <input
                  id="tx-date"
                  type="date"
                  value={date}
                  onChange={(e) => setDate(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] focus:border-[var(--blue-primary)] focus:outline-none text-[var(--text-primary)] text-sm transition-colors"
                />
              </div>
            </div>

            {/* Description / Notes */}
            <div>
              <label
                htmlFor="tx-description"
                className="block text-xs font-medium text-[var(--text-secondary)] mb-1.5"
              >
                Note / Description (Optional)
              </label>
              <input
                id="tx-description"
                type="text"
                placeholder="e.g. Weekly team lunch, subscription renewal"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                className="w-full px-3.5 py-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] focus:border-[var(--blue-primary)] focus:outline-none text-[var(--text-primary)] text-sm transition-colors"
              />
            </div>

            {/* Form Actions */}
            <div className="flex items-center justify-end gap-3 pt-4 border-t border-[var(--border)]">
              <Button type="button" variant="ghost" onClick={onClose} disabled={isSubmitting}>
                Cancel
              </Button>
              <Button type="submit" variant="primary" disabled={isSubmitting}>
                {isSubmitting ? "Saving..." : "Confirm & Save Entry"}
              </Button>
            </div>
          </form>
        )}
      </div>
    </Modal>
  );
};

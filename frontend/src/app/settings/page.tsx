"use client";

import { useSearchParams } from "next/navigation";
import { getGmailConnectUrl } from "@/lib/api";
import { Mail, CreditCard, CheckCircle2, ExternalLink } from "lucide-react";

export default function SettingsPage() {
  const searchParams = useSearchParams();
  const gmailConnected = searchParams.get("gmail") === "connected";

  function connectGmail() {
    window.location.href = getGmailConnectUrl();
  }

  return (
    <div className="px-8 py-8 max-w-2xl">
      <h1 className="text-2xl font-bold text-gray-900 mb-1">Settings</h1>
      <p className="text-sm text-gray-500 mb-8">Connect your accounts to start scanning.</p>

      {gmailConnected && (
        <div className="mb-6 flex items-center gap-2 rounded-lg bg-emerald-50 border border-emerald-200 px-4 py-3 text-sm text-emerald-700">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          Gmail connected successfully!
        </div>
      )}

      {/* Gmail */}
      <section className="mb-6">
        <div className="rounded-xl border border-gray-200 bg-white p-6">
          <div className="flex items-start gap-4">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-red-50">
              <Mail className="h-5 w-5 text-red-500" />
            </div>
            <div className="flex-1">
              <h2 className="text-sm font-semibold text-gray-900">Gmail</h2>
              <p className="text-xs text-gray-500 mt-0.5 mb-4">
                Read-only access to detect subscription receipts and billing emails.
                We never read personal emails.
              </p>
              <button
                onClick={connectGmail}
                className="flex items-center gap-2 rounded-lg bg-gray-900 px-4 py-2 text-sm font-medium text-white hover:bg-gray-700 transition-colors"
              >
                <Mail className="h-4 w-4" />
                Connect Gmail
                <ExternalLink className="h-3.5 w-3.5 opacity-60" />
              </button>
            </div>
          </div>
        </div>
      </section>

      {/* Plaid — info only, full flow needs Plaid Link JS SDK */}
      <section className="mb-6">
        <div className="rounded-xl border border-gray-200 bg-white p-6">
          <div className="flex items-start gap-4">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-indigo-50">
              <CreditCard className="h-5 w-5 text-indigo-500" />
            </div>
            <div className="flex-1">
              <h2 className="text-sm font-semibold text-gray-900">Bank Account (Plaid)</h2>
              <p className="text-xs text-gray-500 mt-0.5 mb-4">
                Securely connects to your bank via Plaid to scan for recurring charges.
                Credentials are never stored — only transaction data.
              </p>
              <PlaidConnectButton />
            </div>
          </div>
        </div>
      </section>

      {/* What we access */}
      <section className="rounded-xl border border-gray-100 bg-gray-50 p-5">
        <p className="text-xs font-semibold uppercase tracking-wide text-gray-400 mb-3">
          What we access
        </p>
        <ul className="space-y-2">
          {[
            "Gmail receipts and billing emails (read-only)",
            "Bank transaction history (read-only via Plaid)",
            "No passwords are ever stored",
            "You can revoke access at any time",
          ].map((item) => (
            <li key={item} className="flex items-center gap-2 text-xs text-gray-600">
              <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500 shrink-0" />
              {item}
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

function PlaidConnectButton() {
  // Full Plaid Link requires loading the Plaid Link JS SDK.
  // For now this shows the flow — POST /auth/plaid/link to get a link_token,
  // then open Plaid Link, then POST /auth/plaid/exchange with the public_token.
  async function handleConnect() {
    try {
      const token = localStorage.getItem("token");
      const res = await fetch("http://localhost:8000/auth/plaid/link", {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
      });
      const { link_token } = await res.json();
      alert(
        `Plaid Link token generated: ${link_token}\n\n` +
        "In production, this opens the Plaid Link modal. " +
        "Add the Plaid Link SDK to complete the flow."
      );
    } catch {
      alert("Plaid not configured. Add PLAID_CLIENT_ID and PLAID_SECRET to your .env file.");
    }
  }

  return (
    <button
      onClick={handleConnect}
      className="flex items-center gap-2 rounded-lg border border-gray-200 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50 transition-colors"
    >
      <CreditCard className="h-4 w-4" />
      Connect Bank Account
    </button>
  );
}

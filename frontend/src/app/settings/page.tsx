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
    <div className="max-w-3xl animate-fade-in">
      <h1 className="text-2xl font-bold text-white mb-1">Settings</h1>
      <p className="text-sm text-gray mb-8">Connect your accounts to start scanning.</p>

      {gmailConnected && (
        <div className="mb-8 flex items-center gap-3 rounded-xl border border-success/30 bg-success/10 px-5 py-4 text-sm text-success font-medium">
          <CheckCircle2 className="h-5 w-5 shrink-0" />
          Gmail connected successfully!
        </div>
      )}

      {/* Gmail */}
      <section className="mb-6">
        <div className="glass-panel p-6 hover:shadow-[0_8px_30px_rgba(239,68,68,0.15)] transition-shadow">
          <div className="flex items-start gap-5">
            <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-danger/10 border border-danger/20">
              <Mail className="h-6 w-6 text-danger" />
            </div>
            <div className="flex-1">
              <h2 className="text-lg font-semibold text-white">Gmail</h2>
              <p className="text-sm text-gray mt-1 mb-5 leading-relaxed">
                Read-only access to detect subscription receipts and billing emails.
                We never read personal emails.
              </p>
              <button
                onClick={connectGmail}
                className="flex items-center gap-2 rounded-lg bg-white/10 hover:bg-white/20 border border-white/10 px-5 py-2.5 text-sm font-semibold text-white transition-all"
              >
                <Mail className="h-4 w-4" />
                Connect Gmail
                <ExternalLink className="h-3.5 w-3.5 opacity-60 ml-1" />
              </button>
            </div>
          </div>
        </div>
      </section>

      {/* Plaid */}
      <section className="mb-8">
        <div className="glass-panel p-6 hover:shadow-[0_8px_30px_rgba(56,189,248,0.15)] transition-shadow">
          <div className="flex items-start gap-5">
            <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-accent-primary/10 border border-accent-primary/20">
              <CreditCard className="h-6 w-6 text-accent-primary" />
            </div>
            <div className="flex-1">
              <h2 className="text-lg font-semibold text-white">Bank Account (Plaid)</h2>
              <p className="text-sm text-gray mt-1 mb-5 leading-relaxed">
                Securely connects to your bank via Plaid to scan for recurring charges.
                Credentials are never stored — only transaction data.
              </p>
              <PlaidConnectButton />
            </div>
          </div>
        </div>
      </section>

      {/* What we access */}
      <section className="glass-panel p-6 bg-black/20 border-white/5">
        <p className="text-xs font-semibold uppercase tracking-wider text-gray opacity-80 mb-4">
          What we access
        </p>
        <ul className="space-y-3">
          {[
            "Gmail receipts and billing emails (read-only)",
            "Bank transaction history (read-only via Plaid)",
            "No passwords are ever stored",
            "You can revoke access at any time",
          ].map((item) => (
            <li key={item} className="flex items-center gap-3 text-sm text-gray">
              <CheckCircle2 className="h-4 w-4 text-success shrink-0" />
              {item}
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

function PlaidConnectButton() {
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
      className="btn-primary flex items-center gap-2"
    >
      <CreditCard className="h-4 w-4" />
      Connect Bank Account
    </button>
  );
}

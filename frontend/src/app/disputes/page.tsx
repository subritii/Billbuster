"use client";

import { useEffect, useState } from "react";
import { getSubscriptions, initiateDispute, getDispute, sendDispute, type Subscription, type Dispute } from "@/lib/api";
import { FileText, Send, Loader2, ChevronDown, ChevronUp } from "lucide-react";

export default function DisputesPage() {
  const [subs, setSubs] = useState<Subscription[]>([]);
  const [disputes, setDisputes] = useState<Dispute[]>([]);
  const [loadingSubs, setLoadingSubs] = useState(true);
  const [showForm, setShowForm] = useState(false);

  useEffect(() => {
    getSubscriptions()
      .then(setSubs)
      .finally(() => setLoadingSubs(false));
  }, []);

  async function handleInitiate(subId: string, txnId: string, context: string) {
    const dispute = await initiateDispute(subId, txnId, context);
    setDisputes((prev) => [dispute, ...prev]);
    setShowForm(false);
  }

  async function handleRefresh(id: string) {
    const updated = await getDispute(id);
    setDisputes((prev) => prev.map((d) => d.id === id ? updated : d));
  }

  async function handleSend(id: string) {
    await sendDispute(id);
    setDisputes((prev) => prev.map((d) => d.id === id ? { ...d, status: "sent" } : d));
  }

  return (
    <div className="px-8 py-8 max-w-3xl">
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Disputes</h1>
          <p className="text-sm text-gray-500 mt-0.5">
            Draft and send refund requests with AI-generated evidence.
          </p>
        </div>
        <button
          onClick={() => setShowForm(!showForm)}
          className="flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 transition-colors"
        >
          <FileText className="h-4 w-4" />
          New dispute
        </button>
      </div>

      {showForm && !loadingSubs && (
        <InitiateForm subs={subs} onSubmit={handleInitiate} onCancel={() => setShowForm(false)} />
      )}

      {disputes.length === 0 ? (
        <div className="rounded-xl border border-dashed border-gray-200 bg-white px-6 py-16 text-center">
          <FileText className="h-8 w-8 text-gray-300 mx-auto mb-2" />
          <p className="text-sm text-gray-500">No disputes yet. Click "New dispute" to get started.</p>
        </div>
      ) : (
        <div className="space-y-4">
          {disputes.map((d) => (
            <DisputeCard
              key={d.id}
              dispute={d}
              onRefresh={handleRefresh}
              onSend={handleSend}
            />
          ))}
        </div>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------

function InitiateForm({
  subs, onSubmit, onCancel,
}: {
  subs: Subscription[];
  onSubmit: (subId: string, txnId: string, context: string) => Promise<void>;
  onCancel: () => void;
}) {
  const [subId, setSubId] = useState(subs[0]?.id ?? "");
  const [txnId, setTxnId] = useState("");
  const [context, setContext] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      await onSubmit(subId, txnId, context);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <form onSubmit={submit} className="rounded-xl border border-indigo-100 bg-indigo-50 p-5 mb-6 space-y-4">
      <p className="text-sm font-semibold text-gray-900">Initiate a new dispute</p>

      <div>
        <label className="block text-xs font-medium text-gray-700 mb-1">Subscription</label>
        <select
          value={subId}
          onChange={(e) => setSubId(e.target.value)}
          required
          className="w-full rounded-lg border border-gray-200 bg-white px-3 py-2 text-sm"
        >
          {subs.length === 0 && <option value="">No subscriptions found</option>}
          {subs.map((s) => (
            <option key={s.id} value={s.id}>
              {s.merchant_name} — ${s.amount_baseline}
            </option>
          ))}
        </select>
      </div>

      <div>
        <label className="block text-xs font-medium text-gray-700 mb-1">Transaction ID</label>
        <input
          value={txnId}
          onChange={(e) => setTxnId(e.target.value)}
          required
          placeholder="e.g. txn_abc123"
          className="w-full rounded-lg border border-gray-200 bg-white px-3 py-2 text-sm"
        />
      </div>

      <div>
        <label className="block text-xs font-medium text-gray-700 mb-1">
          Additional context <span className="text-gray-400">(optional)</span>
        </label>
        <textarea
          value={context}
          onChange={(e) => setContext(e.target.value)}
          rows={2}
          placeholder="e.g. I cancelled but was still charged."
          className="w-full rounded-lg border border-gray-200 bg-white px-3 py-2 text-sm resize-none"
        />
      </div>

      {error && <p className="text-sm text-red-600">{error}</p>}

      <div className="flex gap-2">
        <button
          type="submit"
          disabled={loading || subs.length === 0}
          className="flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-1.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          {loading && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
          {loading ? "Initiating…" : "Submit"}
        </button>
        <button type="button" onClick={onCancel} className="rounded-lg px-4 py-1.5 text-sm text-gray-600 hover:bg-white">
          Cancel
        </button>
      </div>
    </form>
  );
}

function DisputeCard({
  dispute, onRefresh, onSend,
}: {
  dispute: Dispute;
  onRefresh: (id: string) => Promise<void>;
  onSend: (id: string) => Promise<void>;
}) {
  const [expanded, setExpanded] = useState(false);
  const [sending, setSending] = useState(false);
  const [refreshing, setRefreshing] = useState(false);

  const statusColors: Record<string, string> = {
    initiated: "bg-gray-100 text-gray-700",
    draft_ready: "bg-indigo-100 text-indigo-700",
    sent: "bg-emerald-100 text-emerald-700",
    escalated: "bg-red-100 text-red-700",
  };

  async function handleSend() {
    setSending(true);
    try { await onSend(dispute.id); }
    finally { setSending(false); }
  }

  async function handleRefresh() {
    setRefreshing(true);
    try { await onRefresh(dispute.id); }
    finally { setRefreshing(false); }
  }

  return (
    <div className="rounded-xl border border-gray-200 bg-white overflow-hidden">
      <div className="flex items-center gap-3 px-5 py-4">
        <span className={`rounded-md px-2 py-0.5 text-xs font-medium ${statusColors[dispute.status] ?? statusColors.initiated}`}>
          {dispute.status.replace(/_/g, " ")}
        </span>
        <div className="flex-1 min-w-0">
          <p className="text-sm font-medium text-gray-900 truncate">
            Dispute #{dispute.id.slice(0, 8)}
          </p>
          <p className="text-xs text-gray-400">{new Date(dispute.created_at).toLocaleString()}</p>
        </div>
        <div className="flex items-center gap-2">
          {dispute.status === "initiated" && (
            <button
              onClick={handleRefresh}
              disabled={refreshing}
              className="flex items-center gap-1 text-xs text-indigo-600 hover:underline"
            >
              {refreshing ? <Loader2 className="h-3 w-3 animate-spin" /> : null}
              {refreshing ? "Checking…" : "Check status"}
            </button>
          )}
          {dispute.status === "draft_ready" && (
            <button
              onClick={handleSend}
              disabled={sending}
              className="flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              {sending ? <Loader2 className="h-3 w-3 animate-spin" /> : <Send className="h-3 w-3" />}
              Send
            </button>
          )}
          <button onClick={() => setExpanded(!expanded)} className="text-gray-400 hover:text-gray-600">
            {expanded ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
          </button>
        </div>
      </div>

      {expanded && dispute.draft_email_body && (
        <div className="border-t border-gray-100 px-5 py-4 bg-gray-50">
          {dispute.draft_email_subject && (
            <p className="text-xs font-semibold text-gray-700 mb-1">
              Subject: {dispute.draft_email_subject}
            </p>
          )}
          <pre className="text-xs text-gray-600 whitespace-pre-wrap font-sans leading-relaxed">
            {dispute.draft_email_body}
          </pre>
        </div>
      )}
    </div>
  );
}

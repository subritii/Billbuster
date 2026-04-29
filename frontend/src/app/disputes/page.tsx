"use client";

import { useEffect, useState } from "react";
import { getSubscriptions, initiateDispute, getDispute, sendDispute, type Subscription, type Dispute } from "@/lib/api";
import { FileText, Send, Loader2, ChevronDown, ChevronUp } from "lucide-react";
import clsx from "clsx";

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
    <div className="max-w-3xl animate-fade-in">
      <div className="flex-between mb-8">
        <div>
          <h1 className="text-2xl font-bold text-white">Disputes</h1>
          <p className="text-sm text-gray mt-0.5">
            Draft and send refund requests with AI-generated evidence.
          </p>
        </div>
        <button
          onClick={() => setShowForm(!showForm)}
          className="btn-primary flex items-center gap-2"
        >
          <FileText className="h-4 w-4" />
          New dispute
        </button>
      </div>

      {showForm && !loadingSubs && (
        <InitiateForm subs={subs} onSubmit={handleInitiate} onCancel={() => setShowForm(false)} />
      )}

      {disputes.length === 0 ? (
        <div className="glass-panel p-10 text-center">
          <FileText className="h-10 w-10 text-gray mx-auto mb-4 opacity-50" />
          <p className="text-gray">No disputes yet. Click "New dispute" to get started.</p>
        </div>
      ) : (
        <div className="flex-column gap-6">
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
    <form onSubmit={submit} className="glass-panel p-6 mb-8 space-y-5">
      <p className="text-lg font-semibold text-white">Initiate a new dispute</p>

      <div>
        <label className="block text-sm font-medium text-gray mb-2">Subscription</label>
        <select
          value={subId}
          onChange={(e) => setSubId(e.target.value)}
          required
          className="w-full rounded-lg border border-white/10 bg-white/5 px-4 py-2.5 text-sm text-white focus:outline-none focus:border-accent-primary"
        >
          {subs.length === 0 && <option value="">No subscriptions found</option>}
          {subs.map((s) => (
            <option key={s.id} value={s.id} className="bg-slate-800">
              {s.merchant_name} — ${s.amount_baseline}
            </option>
          ))}
        </select>
      </div>

      <div>
        <label className="block text-sm font-medium text-gray mb-2">Transaction ID</label>
        <input
          value={txnId}
          onChange={(e) => setTxnId(e.target.value)}
          required
          placeholder="e.g. txn_abc123"
          className="w-full rounded-lg border border-white/10 bg-white/5 px-4 py-2.5 text-sm text-white focus:outline-none focus:border-accent-primary"
        />
      </div>

      <div>
        <label className="block text-sm font-medium text-gray mb-2">
          Additional context <span className="text-gray/50">(optional)</span>
        </label>
        <textarea
          value={context}
          onChange={(e) => setContext(e.target.value)}
          rows={3}
          placeholder="e.g. I cancelled but was still charged."
          className="w-full rounded-lg border border-white/10 bg-white/5 px-4 py-2.5 text-sm text-white resize-none focus:outline-none focus:border-accent-primary"
        />
      </div>

      {error && <p className="text-sm text-danger">{error}</p>}

      <div className="flex gap-3 pt-2">
        <button
          type="submit"
          disabled={loading || subs.length === 0}
          className="btn-primary flex items-center gap-2 disabled:opacity-50"
        >
          {loading && <Loader2 className="h-4 w-4 animate-spin" />}
          {loading ? "Initiating…" : "Submit"}
        </button>
        <button type="button" onClick={onCancel} className="px-4 py-2 text-sm font-medium text-gray hover:text-white transition-colors">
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

  const statusClasses: Record<string, string> = {
    initiated: "badge",
    draft_ready: "badge-blue",
    sent: "badge-green",
    escalated: "badge-red",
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
    <div className="glass-panel overflow-hidden">
      <div className="flex items-center gap-4 p-5">
        <span className={clsx("shrink-0", statusClasses[dispute.status] ?? statusClasses.initiated)}>
          {dispute.status.replace(/_/g, " ")}
        </span>
        <div className="flex-1 min-w-0">
          <p className="text-sm font-semibold text-white truncate">
            Dispute #{dispute.id.slice(0, 8)}
          </p>
          <p className="text-xs text-gray mt-1 opacity-70">
            {new Date(dispute.created_at).toLocaleString()}
          </p>
        </div>
        <div className="flex items-center gap-3">
          {dispute.status === "initiated" && (
            <button
              onClick={handleRefresh}
              disabled={refreshing}
              className="flex items-center gap-1.5 text-xs text-accent-primary hover:text-white transition-colors"
            >
              {refreshing ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : null}
              {refreshing ? "Checking…" : "Check status"}
            </button>
          )}
          {dispute.status === "draft_ready" && (
            <button
              onClick={handleSend}
              disabled={sending}
              className="btn-primary flex items-center gap-2 py-1.5 px-3 text-xs"
            >
              {sending ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
              Send
            </button>
          )}
          <button onClick={() => setExpanded(!expanded)} className="p-1.5 text-gray hover:text-white hover:bg-white/10 rounded transition-all">
            {expanded ? <ChevronUp className="h-5 w-5" /> : <ChevronDown className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {expanded && dispute.draft_email_body && (
        <div className="border-t border-white/10 bg-black/20 p-5">
          {dispute.draft_email_subject && (
            <p className="text-sm font-semibold text-white mb-3">
              Subject: {dispute.draft_email_subject}
            </p>
          )}
          <pre className="text-sm text-gray whitespace-pre-wrap font-sans leading-relaxed">
            {dispute.draft_email_body}
          </pre>
        </div>
      )}
    </div>
  );
}

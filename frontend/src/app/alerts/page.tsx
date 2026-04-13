"use client";

import { useEffect, useState } from "react";
import { getAlerts, markAlertRead, updatePreferences, type Alert } from "@/lib/api";
import { Bell, CheckCheck, Settings } from "lucide-react";
import clsx from "clsx";

const typeColors: Record<string, string> = {
  price_hike: "bg-red-100 text-red-700",
  trial_expiring: "bg-amber-100 text-amber-800",
  kill_switch: "bg-orange-100 text-orange-700",
  dispute_ready: "bg-indigo-100 text-indigo-700",
  general: "bg-gray-100 text-gray-600",
};

export default function AlertsPage() {
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [loading, setLoading] = useState(true);
  const [showPrefs, setShowPrefs] = useState(false);

  useEffect(() => { load(); }, []);

  async function load() {
    setLoading(true);
    try { setAlerts(await getAlerts()); }
    finally { setLoading(false); }
  }

  async function handleRead(id: string) {
    await markAlertRead(id);
    setAlerts((prev) => prev.map((a) => a.id === id ? { ...a, read_at: new Date().toISOString() } : a));
  }

  const unread = alerts.filter((a) => !a.read_at);
  const read = alerts.filter((a) => a.read_at);

  return (
    <div className="px-8 py-8 max-w-3xl">
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Alerts</h1>
          <p className="text-sm text-gray-500 mt-0.5">
            {unread.length > 0 ? `${unread.length} unread` : "All caught up"}
          </p>
        </div>
        <button
          onClick={() => setShowPrefs(!showPrefs)}
          className="flex items-center gap-1.5 rounded-lg border border-gray-200 bg-white px-3 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
        >
          <Settings className="h-3.5 w-3.5" />
          Preferences
        </button>
      </div>

      {showPrefs && <PreferencesPanel onClose={() => setShowPrefs(false)} />}

      {loading ? (
        <SkeletonList rows={4} />
      ) : alerts.length === 0 ? (
        <div className="rounded-xl border border-dashed border-gray-200 bg-white px-6 py-16 text-center">
          <Bell className="h-8 w-8 text-gray-300 mx-auto mb-2" />
          <p className="text-sm text-gray-500">No alerts yet.</p>
        </div>
      ) : (
        <div className="space-y-6">
          {unread.length > 0 && (
            <Section title="Unread" alerts={unread} onRead={handleRead} />
          )}
          {read.length > 0 && (
            <Section title="Read" alerts={read} onRead={handleRead} dimmed />
          )}
        </div>
      )}
    </div>
  );
}

function Section({
  title, alerts, onRead, dimmed = false,
}: {
  title: string;
  alerts: Alert[];
  onRead: (id: string) => void;
  dimmed?: boolean;
}) {
  return (
    <div>
      <p className="text-xs font-semibold uppercase tracking-wider text-gray-400 mb-2">{title}</p>
      <div className="divide-y divide-gray-100 rounded-xl border border-gray-200 bg-white overflow-hidden">
        {alerts.map((alert) => (
          <AlertRow key={alert.id} alert={alert} onRead={onRead} dimmed={dimmed} />
        ))}
      </div>
    </div>
  );
}

function AlertRow({
  alert, onRead, dimmed,
}: {
  alert: Alert; onRead: (id: string) => void; dimmed?: boolean;
}) {
  return (
    <div className={clsx("flex items-start gap-3 px-5 py-4", dimmed && "opacity-60")}>
      <span className={clsx(
        "mt-0.5 shrink-0 rounded-md px-2 py-0.5 text-xs font-medium capitalize whitespace-nowrap",
        typeColors[alert.alert_type] ?? typeColors.general
      )}>
        {alert.alert_type.replace(/_/g, " ")}
      </span>
      <div className="flex-1 min-w-0">
        <p className="text-sm font-medium text-gray-900">{alert.title}</p>
        <p className="text-xs text-gray-500 mt-0.5">{alert.body}</p>
        <p className="text-xs text-gray-400 mt-1">
          {new Date(alert.created_at).toLocaleString()}
        </p>
      </div>
      {!alert.read_at && (
        <button
          onClick={() => onRead(alert.id)}
          className="shrink-0 rounded-md p-1.5 text-gray-400 hover:bg-gray-100 hover:text-gray-600 transition-colors"
          title="Mark as read"
        >
          <CheckCheck className="h-4 w-4" />
        </button>
      )}
    </div>
  );
}

function PreferencesPanel({ onClose }: { onClose: () => void }) {
  const [channels, setChannels] = useState<string[]>(["in_app"]);
  const [quietStart, setQuietStart] = useState("");
  const [quietEnd, setQuietEnd] = useState("");
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  async function save() {
    setSaving(true);
    await updatePreferences({
      channels,
      quiet_hours_start: quietStart ? parseInt(quietStart) : undefined,
      quiet_hours_end: quietEnd ? parseInt(quietEnd) : undefined,
    });
    setSaving(false);
    setSaved(true);
    setTimeout(() => setSaved(false), 2000);
  }

  const toggle = (ch: string) =>
    setChannels((prev) =>
      prev.includes(ch) ? prev.filter((c) => c !== ch) : [...prev, ch]
    );

  return (
    <div className="rounded-xl border border-indigo-100 bg-indigo-50 p-5 mb-6 space-y-4">
      <div>
        <p className="text-sm font-medium text-gray-900 mb-2">Notification channels</p>
        <div className="flex gap-3">
          {["in_app", "email", "push"].map((ch) => (
            <label key={ch} className="flex items-center gap-1.5 text-sm text-gray-700">
              <input type="checkbox" checked={channels.includes(ch)} onChange={() => toggle(ch)} className="rounded" />
              {ch.replace(/_/g, " ")}
            </label>
          ))}
        </div>
      </div>
      <div className="flex gap-4">
        <div>
          <label className="block text-xs text-gray-600 mb-1">Quiet hours start (0–23)</label>
          <input
            type="number" min={0} max={23} value={quietStart}
            onChange={(e) => setQuietStart(e.target.value)}
            className="w-20 rounded-lg border border-gray-200 px-2 py-1.5 text-sm"
            placeholder="22"
          />
        </div>
        <div>
          <label className="block text-xs text-gray-600 mb-1">Quiet hours end (0–23)</label>
          <input
            type="number" min={0} max={23} value={quietEnd}
            onChange={(e) => setQuietEnd(e.target.value)}
            className="w-20 rounded-lg border border-gray-200 px-2 py-1.5 text-sm"
            placeholder="8"
          />
        </div>
      </div>
      <div className="flex gap-2">
        <button
          onClick={save}
          disabled={saving}
          className="rounded-lg bg-indigo-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          {saved ? "Saved!" : saving ? "Saving…" : "Save"}
        </button>
        <button onClick={onClose} className="rounded-lg px-4 py-1.5 text-sm text-gray-600 hover:bg-white">
          Close
        </button>
      </div>
    </div>
  );
}

function SkeletonList({ rows }: { rows: number }) {
  return (
    <div className="divide-y divide-gray-100 rounded-xl border border-gray-200 bg-white overflow-hidden animate-pulse">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="flex items-center gap-3 px-5 py-4">
          <div className="h-5 w-20 rounded-md bg-gray-100" />
          <div className="flex-1 space-y-1.5">
            <div className="h-3 w-48 rounded bg-gray-100" />
            <div className="h-2.5 w-64 rounded bg-gray-100" />
          </div>
        </div>
      ))}
    </div>
  );
}

"use client";

import { useEffect, useState } from "react";
import { getAlerts, markAlertRead, updatePreferences, type Alert } from "@/lib/api";
import { Bell, CheckCheck, Settings } from "lucide-react";
import clsx from "clsx";

const typeColors: Record<string, string> = {
  price_hike: "badge-red",
  trial_expiring: "badge-yellow",
  kill_switch: "badge-blue",
  dispute_ready: "badge-green",
  general: "badge",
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
    <div className="max-w-3xl animate-fade-in">
      <div className="flex-between mb-8">
        <div>
          <h1 className="text-2xl font-bold text-white">Alerts</h1>
          <p className="text-sm text-gray mt-0.5">
            {unread.length > 0 ? `${unread.length} unread` : "All caught up"}
          </p>
        </div>
        <button
          onClick={() => setShowPrefs(!showPrefs)}
          className="glass-panel flex items-center gap-2 px-4 py-2 text-sm font-medium hover:bg-white/5 transition-colors"
        >
          <Settings className="h-4 w-4" />
          Preferences
        </button>
      </div>

      {showPrefs && <PreferencesPanel onClose={() => setShowPrefs(false)} />}

      {loading ? (
        <SkeletonList rows={4} />
      ) : alerts.length === 0 ? (
        <div className="glass-panel p-10 text-center">
          <Bell className="h-10 w-10 text-gray mx-auto mb-4 opacity-50" />
          <p className="text-gray">No alerts yet.</p>
        </div>
      ) : (
        <div className="flex-column gap-8">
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
      <p className="text-xs font-semibold uppercase tracking-wider text-gray mb-3">{title}</p>
      <div className="glass-panel overflow-hidden divide-y divide-white/5">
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
    <div className={clsx("flex items-start gap-4 p-5 hover:bg-white/5 transition-colors", dimmed && "opacity-60")}>
      <span className={clsx("mt-1 shrink-0", typeColors[alert.alert_type] ?? typeColors.general)}>
        {alert.alert_type.replace(/_/g, " ")}
      </span>
      <div className="flex-1 min-w-0">
        <p className="text-sm font-semibold text-white">{alert.title}</p>
        <p className="text-sm text-gray mt-1 leading-relaxed">{alert.body}</p>
        <p className="text-xs text-gray opacity-70 mt-2">
          {new Date(alert.created_at).toLocaleString()}
        </p>
      </div>
      {!alert.read_at && (
        <button
          onClick={() => onRead(alert.id)}
          className="shrink-0 p-2 text-gray hover:text-white hover:bg-white/10 rounded-lg transition-all"
          title="Mark as read"
        >
          <CheckCheck className="h-5 w-5" />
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
    <div className="glass-panel p-6 mb-8 space-y-6">
      <div>
        <p className="text-sm font-semibold text-white mb-3">Notification channels</p>
        <div className="flex gap-4">
          {["in_app", "email", "push"].map((ch) => (
            <label key={ch} className="flex items-center gap-2 text-sm text-gray cursor-pointer">
              <input type="checkbox" checked={channels.includes(ch)} onChange={() => toggle(ch)} className="rounded bg-white/10 border-white/20 text-accent-primary focus:ring-accent-primary" />
              {ch.replace(/_/g, " ")}
            </label>
          ))}
        </div>
      </div>
      <div className="flex gap-6">
        <div>
          <label className="block text-xs text-gray mb-2">Quiet hours start (0–23)</label>
          <input
            type="number" min={0} max={23} value={quietStart}
            onChange={(e) => setQuietStart(e.target.value)}
            className="w-24 rounded-lg border border-white/10 bg-white/5 px-3 py-2 text-sm text-white focus:outline-none focus:border-accent-primary"
            placeholder="22"
          />
        </div>
        <div>
          <label className="block text-xs text-gray mb-2">Quiet hours end (0–23)</label>
          <input
            type="number" min={0} max={23} value={quietEnd}
            onChange={(e) => setQuietEnd(e.target.value)}
            className="w-24 rounded-lg border border-white/10 bg-white/5 px-3 py-2 text-sm text-white focus:outline-none focus:border-accent-primary"
            placeholder="8"
          />
        </div>
      </div>
      <div className="flex gap-3 pt-2">
        <button onClick={save} disabled={saving} className="btn-primary">
          {saved ? "Saved!" : saving ? "Saving…" : "Save Preferences"}
        </button>
        <button onClick={onClose} className="px-4 py-2 text-sm font-medium text-gray hover:text-white transition-colors">
          Close
        </button>
      </div>
    </div>
  );
}

function SkeletonList({ rows }: { rows: number }) {
  return (
    <div className="glass-panel overflow-hidden divide-y divide-white/5 animate-pulse">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="flex items-start gap-4 p-5">
          <div className="h-6 w-24 rounded bg-white/10" />
          <div className="flex-1 space-y-3 mt-1">
            <div className="h-4 w-1/3 rounded bg-white/10" />
            <div className="h-3 w-3/4 rounded bg-white/5" />
          </div>
        </div>
      ))}
    </div>
  );
}

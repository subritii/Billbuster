"use client";

import { useEffect, useState } from "react";
import { getHorizon, getAlerts, getSubscriptions, type HorizonItem, type Alert, type Subscription } from "@/lib/api";
import { KillSwitchBadge } from "@/components/KillSwitchBadge";
import { TrendingUp, Bell, CreditCard, CalendarClock } from "lucide-react";
import clsx from "clsx";

export default function DashboardPage() {
  const [horizon, setHorizon] = useState<HorizonItem[]>([]);
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [subs, setSubs] = useState<Subscription[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([getHorizon(), getAlerts(true), getSubscriptions()])
      .then(([h, a, s]) => {
        setHorizon(h);
        setAlerts(a);
        setSubs(s);
      })
      .finally(() => setLoading(false));
  }, []);

  const unread = alerts.filter((a) => !a.read_at).length;
  const atRisk = subs.filter((s) => s.kill_switch_status === "red").length;
  const trials = subs.filter((s) => s.is_trial).length;

  return (
    <div className="px-8 py-8 max-w-5xl">
      <h1 className="text-2xl font-bold text-gray-900 mb-1">Dashboard</h1>
      <p className="text-sm text-gray-500 mb-8">Your subscription overview at a glance.</p>

      {/* Stat cards */}
      <div className="grid grid-cols-2 gap-4 mb-10 lg:grid-cols-4">
        <StatCard label="Active Subscriptions" value={subs.length} icon={CreditCard} color="indigo" loading={loading} />
        <StatCard label="Unread Alerts" value={unread} icon={Bell} color="amber" loading={loading} />
        <StatCard label="At Risk" value={atRisk} icon={TrendingUp} color="red" loading={loading} />
        <StatCard label="Active Trials" value={trials} icon={CalendarClock} color="emerald" loading={loading} />
      </div>

      {/* 7-Day Horizon */}
      <section className="mb-10">
        <h2 className="text-base font-semibold text-gray-900 mb-3">
          7-Day Billing Horizon
        </h2>
        {loading ? (
          <SkeletonList rows={3} />
        ) : horizon.length === 0 ? (
          <EmptyState message="No upcoming charges in the next 7 days." />
        ) : (
          <div className="divide-y divide-gray-100 rounded-xl border border-gray-200 bg-white overflow-hidden">
            {horizon.map((item) => (
              <HorizonRow key={item.subscription_id} item={item} />
            ))}
          </div>
        )}
      </section>

      {/* Recent Alerts */}
      <section>
        <h2 className="text-base font-semibold text-gray-900 mb-3">Recent Alerts</h2>
        {loading ? (
          <SkeletonList rows={2} />
        ) : alerts.length === 0 ? (
          <EmptyState message="No unread alerts — you're all caught up." />
        ) : (
          <div className="divide-y divide-gray-100 rounded-xl border border-gray-200 bg-white overflow-hidden">
            {alerts.slice(0, 5).map((alert) => (
              <AlertRow key={alert.id} alert={alert} />
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Sub-components
// ---------------------------------------------------------------------------

function StatCard({
  label, value, icon: Icon, color, loading,
}: {
  label: string; value: number; icon: React.ComponentType<{ className?: string }>;
  color: string; loading: boolean;
}) {
  const ring: Record<string, string> = {
    indigo: "text-indigo-600 bg-indigo-50",
    amber: "text-amber-600 bg-amber-50",
    red: "text-red-600 bg-red-50",
    emerald: "text-emerald-600 bg-emerald-50",
  };
  return (
    <div className="rounded-xl border border-gray-200 bg-white p-5">
      <div className={clsx("inline-flex rounded-lg p-2 mb-3", ring[color])}>
        <Icon className="h-4 w-4" />
      </div>
      <p className="text-2xl font-bold text-gray-900">{loading ? "—" : value}</p>
      <p className="text-xs text-gray-500 mt-0.5">{label}</p>
    </div>
  );
}

function HorizonRow({ item }: { item: HorizonItem }) {
  return (
    <div className="flex items-center gap-4 px-5 py-4">
      <div className="flex-1 min-w-0">
        <p className="font-medium text-gray-900 text-sm truncate">{item.merchant_name}</p>
        <p className="text-xs text-gray-500 mt-0.5">
          {new Date(item.next_billing_date).toLocaleDateString()} · ${item.amount}
        </p>
      </div>
      {/* Progress bar */}
      <div className="w-28 hidden sm:block">
        <div className="h-1.5 rounded-full bg-gray-100 overflow-hidden">
          <div
            className={clsx(
              "h-full rounded-full transition-all",
              item.kill_switch_status === "green" && "bg-emerald-400",
              item.kill_switch_status === "yellow" && "bg-amber-400",
              item.kill_switch_status === "red" && "bg-red-400"
            )}
            style={{ width: `${item.progress_pct}%` }}
          />
        </div>
      </div>
      <KillSwitchBadge status={item.kill_switch_status} days={item.days_until_billing} />
    </div>
  );
}

function AlertRow({ alert }: { alert: Alert }) {
  const typeColors: Record<string, string> = {
    price_hike: "bg-red-100 text-red-700",
    trial_expiring: "bg-amber-100 text-amber-700",
    kill_switch: "bg-orange-100 text-orange-700",
    dispute_ready: "bg-indigo-100 text-indigo-700",
    general: "bg-gray-100 text-gray-700",
  };
  return (
    <div className="flex items-start gap-3 px-5 py-4">
      <span className={clsx("mt-0.5 rounded-md px-2 py-0.5 text-xs font-medium whitespace-nowrap", typeColors[alert.alert_type] ?? typeColors.general)}>
        {alert.alert_type.replace(/_/g, " ")}
      </span>
      <div className="min-w-0">
        <p className="text-sm font-medium text-gray-900">{alert.title}</p>
        <p className="text-xs text-gray-500 mt-0.5 line-clamp-1">{alert.body}</p>
      </div>
    </div>
  );
}

function EmptyState({ message }: { message: string }) {
  return (
    <div className="rounded-xl border border-dashed border-gray-200 bg-white px-6 py-10 text-center">
      <p className="text-sm text-gray-400">{message}</p>
    </div>
  );
}

function SkeletonList({ rows }: { rows: number }) {
  return (
    <div className="divide-y divide-gray-100 rounded-xl border border-gray-200 bg-white overflow-hidden">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="flex items-center gap-4 px-5 py-4 animate-pulse">
          <div className="flex-1 space-y-2">
            <div className="h-3 w-32 rounded bg-gray-100" />
            <div className="h-2.5 w-48 rounded bg-gray-100" />
          </div>
          <div className="h-5 w-16 rounded-full bg-gray-100" />
        </div>
      ))}
    </div>
  );
}

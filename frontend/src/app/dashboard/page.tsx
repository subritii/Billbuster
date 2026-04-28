"use client";

import { useEffect, useState } from "react";
import { getHorizon, getAlerts, getSubscriptions, type HorizonItem, type Alert, type Subscription } from "@/lib/api";
import { TrendingUp, Bell, CreditCard, CalendarClock } from "lucide-react";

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
    <div className="animate-fade-in text-primary">
      <h1 className="mb-8">Dashboard</h1>
      
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '24px', marginBottom: '40px' }}>
        <StatCard label="Active Subscriptions" value={subs.length} icon={CreditCard} color="var(--accent-primary)" loading={loading} />
        <StatCard label="Unread Alerts" value={unread} icon={Bell} color="var(--warning)" loading={loading} />
        <StatCard label="At Risk" value={atRisk} icon={TrendingUp} color="var(--danger)" loading={loading} />
        <StatCard label="Active Trials" value={trials} icon={CalendarClock} color="var(--success)" loading={loading} />
      </div>

      <section className="mb-8">
        <h2 style={{ fontSize: '1.25rem', marginBottom: '16px' }}>7-Day Billing Horizon</h2>
        {loading ? (
          <div className="glass-panel" style={{ padding: '24px' }}>Loading...</div>
        ) : horizon.length === 0 ? (
          <div className="glass-panel" style={{ padding: '24px', textAlign: 'center', color: 'var(--text-secondary)' }}>No upcoming charges in next 7 days.</div>
        ) : (
          <div className="glass-panel">
            {horizon.map((item, idx) => (
              <div key={item.subscription_id} className="flex-between" style={{ padding: '16px', borderBottom: idx < horizon.length - 1 ? '1px solid var(--border-color)' : 'none' }}>
                <div>
                  <strong>{item.merchant_name}</strong>
                  <div className="text-sm text-gray">{new Date(item.next_billing_date).toLocaleDateString()} · ${item.amount}</div>
                </div>
                <div style={{ width: '120px', background: 'rgba(255,255,255,0.1)', height: '8px', borderRadius: '4px', overflow: 'hidden' }}>
                  <div style={{ width: `${item.progress_pct}%`, height: '100%', background: 'var(--warning)', borderRadius: '4px' }} />
                </div>
                <span className={`badge badge-${item.kill_switch_status}`}>{item.kill_switch_status.toUpperCase()} ({item.days_until_billing}d)</span>
              </div>
            ))}
          </div>
        )}
      </section>

      <section>
        <h2 style={{ fontSize: '1.25rem', marginBottom: '16px' }}>Recent Alerts</h2>
        {loading ? (
          <div className="glass-panel" style={{ padding: '24px' }}>Loading...</div>
        ) : alerts.length === 0 ? (
          <div className="glass-panel" style={{ padding: '24px', textAlign: 'center', color: 'var(--text-secondary)' }}>No unread alerts — you're all caught up.</div>
        ) : (
          <div className="glass-panel">
            {alerts.slice(0, 5).map((alert, idx) => (
              <div key={alert.id} style={{ padding: '16px', borderBottom: idx < alerts.length - 1 ? '1px solid var(--border-color)' : 'none' }}>
                <span className="badge badge-blue">{alert.alert_type.replace(/_/g, " ")}</span>
                <strong style={{ display: 'block', margin: '8px 0 4px 0' }}>{alert.title}</strong>
                <span className="text-sm text-gray">{alert.body}</span>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

function StatCard({ label, value, icon: Icon, color, loading }: any) {
  return (
    <div className="glass-panel" style={{ padding: '24px', display: 'flex', flexDirection: 'column', gap: '16px' }}>
      <Icon color={color} size={28} />
      <div>
        <div style={{ fontSize: '2rem', fontWeight: 700, marginBottom: '4px' }}>{loading ? "—" : value}</div>
        <div className="text-sm text-gray">{label}</div>
      </div>
    </div>
  );
}

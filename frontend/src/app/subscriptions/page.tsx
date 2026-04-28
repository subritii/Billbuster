"use client";

import { useEffect, useState } from "react";
import { getSubscriptions, type Subscription } from "@/lib/api";
import Link from "next/link";
import { ExternalLink, RefreshCw } from "lucide-react";

function CategoryBadge({ category }: { category: string }) {
  const colorClass = category.includes("streaming") ? "badge-blue" : "badge-yellow";
  return <span className={`badge ${colorClass}`}>{category}</span>;
}

function KillSwitchBadge({ status }: { status: string }) {
  const colorClass = 
    status === "green" ? "badge-green" 
    : status === "yellow" ? "badge-yellow" 
    : "badge-red";
  return <span className={`badge ${colorClass}`}>{status.toUpperCase()}</span>;
}

export default function SubscriptionsPage() {
  const [subs, setSubs] = useState<Subscription[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => { load(); }, []);

  async function load() {
    setLoading(true);
    setError("");
    try {
      setSubs(await getSubscriptions());
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to load");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="animate-fade-in">
      <div className="flex-between mb-8">
        <div>
          <h1>Subscriptions</h1>
          <p className="text-sm text-gray mt-4">All detected recurring charges.</p>
        </div>
        <button onClick={load} className="btn-primary flex-between gap-2">
          <RefreshCw size={16} /> Refresh
        </button>
      </div>

      {error && <div className="badge badge-red mb-8">{error}</div>}

      {loading ? (
        <div className="glass-panel" style={{ padding: '20px', textAlign: 'center' }}>Loading subscriptions...</div>
      ) : subs.length === 0 ? (
        <div className="glass-panel" style={{ padding: '40px', textAlign: 'center' }}>
          <h3>No subscriptions detected yet.</h3>
          <p className="text-gray mt-4">Connect your bank account via Plaid to start scanning.</p>
        </div>
      ) : (
        <div className="glass-panel">
          <table>
            <thead>
              <tr>
                <th>Merchant</th>
                <th>Category</th>
                <th>Amount</th>
                <th>Next Billing</th>
                <th>Status</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {subs.map((sub) => (
                <tr key={sub.id}>
                  <td>
                    <div className="flex-column">
                      <strong>{sub.merchant_name}</strong>
                      <span className="text-xs text-gray">{sub.merchant_raw}</span>
                      {sub.is_trial && <span className="badge badge-yellow" style={{width: 'fit-content', marginTop: '4px'}}>TRIAL</span>}
                    </div>
                  </td>
                  <td><CategoryBadge category={sub.category} /></td>
                  <td>
                    <strong>${sub.amount_baseline}</strong>
                    <span className="text-xs text-gray"> / {sub.billing_cycle_days}d</span>
                  </td>
                  <td className="text-gray text-sm">
                    {sub.next_billing_date ? new Date(sub.next_billing_date).toLocaleDateString() : "—"}
                  </td>
                  <td><KillSwitchBadge status={sub.kill_switch_status} /></td>
                  <td>
                    {sub.kill_switch_status === "red" ? (
                      <span className="badge badge-red">Terminated</span>
                    ) : (
                      <Link href={`/cancel/${sub.id}`} className="btn-danger flex-between gap-2" style={{textDecoration: 'none', display: 'inline-flex', fontSize: '0.85rem'}}>
                        One-Tap Cancel <ExternalLink size={14} />
                      </Link>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

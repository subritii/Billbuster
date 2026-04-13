"use client";

import { useEffect, useState } from "react";
import { getSubscriptions, type Subscription } from "@/lib/api";
import { KillSwitchBadge } from "@/components/KillSwitchBadge";
import { CategoryBadge } from "@/components/CategoryBadge";
import { ExternalLink, RefreshCw } from "lucide-react";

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
    <div className="px-8 py-8 max-w-5xl">
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Subscriptions</h1>
          <p className="text-sm text-gray-500 mt-0.5">All detected recurring charges.</p>
        </div>
        <button
          onClick={load}
          className="flex items-center gap-1.5 rounded-lg border border-gray-200 bg-white px-3 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50 transition-colors"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </button>
      </div>

      {error && (
        <div className="rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700 mb-6">{error}</div>
      )}

      {loading ? (
        <SkeletonTable />
      ) : subs.length === 0 ? (
        <div className="rounded-xl border border-dashed border-gray-200 bg-white px-6 py-16 text-center">
          <p className="text-sm font-medium text-gray-700">No subscriptions detected yet.</p>
          <p className="text-xs text-gray-400 mt-1">
            Connect your bank account via Plaid to start scanning.
          </p>
        </div>
      ) : (
        <div className="rounded-xl border border-gray-200 bg-white overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-gray-100 bg-gray-50 text-left text-xs font-medium text-gray-500 uppercase tracking-wide">
                <th className="px-5 py-3">Merchant</th>
                <th className="px-5 py-3">Category</th>
                <th className="px-5 py-3">Amount</th>
                <th className="px-5 py-3">Next Billing</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3">Cancel</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {subs.map((sub) => (
                <tr key={sub.id} className="hover:bg-gray-50 transition-colors">
                  <td className="px-5 py-4">
                    <p className="font-medium text-gray-900">{sub.merchant_name}</p>
                    <p className="text-xs text-gray-400 mt-0.5">{sub.merchant_raw}</p>
                    {sub.is_trial && (
                      <span className="mt-1 inline-block rounded bg-amber-100 px-1.5 py-0.5 text-xs font-medium text-amber-800">
                        Trial
                      </span>
                    )}
                  </td>
                  <td className="px-5 py-4">
                    <CategoryBadge category={sub.category} />
                  </td>
                  <td className="px-5 py-4 font-medium text-gray-900">
                    ${sub.amount_baseline}
                    <span className="text-xs text-gray-400 ml-1">/ {sub.billing_cycle_days}d</span>
                  </td>
                  <td className="px-5 py-4 text-gray-600">
                    {sub.next_billing_date
                      ? new Date(sub.next_billing_date).toLocaleDateString()
                      : "—"}
                  </td>
                  <td className="px-5 py-4">
                    <KillSwitchBadge status={sub.kill_switch_status} />
                  </td>
                  <td className="px-5 py-4">
                    {sub.cancel_url ? (
                      <a
                        href={sub.cancel_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="flex items-center gap-1 text-indigo-600 hover:underline text-xs"
                      >
                        Cancel <ExternalLink className="h-3 w-3" />
                      </a>
                    ) : (
                      <span className="text-gray-400 text-xs">—</span>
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

function SkeletonTable() {
  return (
    <div className="rounded-xl border border-gray-200 bg-white overflow-hidden animate-pulse">
      {Array.from({ length: 4 }).map((_, i) => (
        <div key={i} className="flex items-center gap-4 px-5 py-4 border-b border-gray-100">
          <div className="flex-1 space-y-1.5">
            <div className="h-3 w-36 rounded bg-gray-100" />
            <div className="h-2.5 w-24 rounded bg-gray-100" />
          </div>
          <div className="h-5 w-20 rounded bg-gray-100" />
          <div className="h-5 w-16 rounded bg-gray-100" />
        </div>
      ))}
    </div>
  );
}

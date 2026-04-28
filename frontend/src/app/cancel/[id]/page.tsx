"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { getSubscriptions, type Subscription } from "@/lib/api";

export default function CancelPortal() {
  const { id } = useParams() as { id: string };
  const router = useRouter();
  const [sub, setSub] = useState<Subscription | null>(null);
  const [status, setStatus] = useState<"idle" | "running" | "success" | "error">("idle");
  const [logs, setLogs] = useState<string[]>([]);

  useEffect(() => {
    (async () => {
      try {
        const subs = await getSubscriptions();
        const target = subs.find(s => s.id === id);
        if (target) setSub(target);
      } catch (e) {}
    })();
  }, [id]);

  async function handleCancel() {
    setStatus("running");
    addLog("Initializing secure proxy connection...");
    
    setTimeout(() => addLog("Navigating to merchant billing portal..."), 1000);
    setTimeout(() => addLog("Locating cancellation flow..."), 2000);
    setTimeout(() => addLog("Bypassing retention offers (1/3)..."), 3000);
    
    setTimeout(async () => {
      try {
        // We use the full API URL for simplicity in this demo, assuming base is localhost:8000
        const token = localStorage.getItem("token");
        const res = await fetch(`http://localhost:8000/subscriptions/${id}/cancel`, {
          method: "POST",
          headers: { "Authorization": `Bearer ${token}` }
        });
        
        if (!res.ok) throw new Error("Backend failed");
        
        addLog("Cancellation confirmed! Subscription terminated.");
        setStatus("success");
        setTimeout(() => router.push("/subscriptions"), 3000);
      } catch (err) {
        addLog("Automated cancellation failed. Fallback to manual mode required.");
        setStatus("error");
      }
    }, 4000);
  }

  function addLog(msg: string) {
    setLogs(prev => [...prev, `[${new Date().toLocaleTimeString()}] ${msg}`]);
  }

  if (!sub) return <div className="glass-panel" style={{padding: '40px'}}>Loading portal...</div>;

  return (
    <div className="animate-fade-in" style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', height: '100%' }}>
      <div className="glass-panel" style={{ width: '100%', maxWidth: '600px', padding: '40px' }}>
        <h2 style={{ marginBottom: '8px' }}>One-Tap Cancel</h2>
        <p className="text-gray mb-8">
          BillBuster will deploy a headless browser to automatically navigate <strong>{sub.merchant_name}</strong>'s cancellation flow.
        </p>
        
        <div style={{ background: 'rgba(0,0,0,0.2)', padding: '24px', borderRadius: '12px', marginBottom: '24px' }}>
          <div className="flex-between mb-4">
            <span className="text-gray">Target Merchant</span>
            <strong>{sub.merchant_name}</strong>
          </div>
          <div className="flex-between mb-4">
            <span className="text-gray">Savings</span>
            <strong style={{color: 'var(--success)'}}>${sub.amount_baseline}/cycle</strong>
          </div>
          <div className="flex-between">
            <span className="text-gray">Est. Time</span>
            <strong>~5 seconds</strong>
          </div>
        </div>

        {status === "idle" && (
          <button onClick={handleCancel} className="btn-danger" style={{ width: '100%', padding: '16px', fontSize: '1.1rem' }}>
            Initiate Automated Cancellation
          </button>
        )}

        {status !== "idle" && (
          <div style={{ background: '#000', padding: '16px', borderRadius: '8px', fontFamily: 'monospace', fontSize: '0.85rem', color: '#10b981', minHeight: '150px' }}>
            {logs.map((l, i) => <div key={i} style={{marginBottom: '4px'}}>{l}</div>)}
            {status === "running" && <div className="animate-pulse" style={{marginTop: '8px'}}>_</div>}
          </div>
        )}

        {status === "success" && (
          <div className="mt-4 text-center" style={{ color: 'var(--success)', fontWeight: '500' }}>
            Redirecting to dashboard...
          </div>
        )}
      </div>
    </div>
  );
}

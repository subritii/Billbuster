"use client";

import { useState } from "react";
import Image from "next/image";
import { useRouter } from "next/navigation";
import { login, register } from "@/lib/api";
import { saveToken } from "@/lib/auth";

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const fn = mode === "login" ? login : register;
      const res = await fn(email, password);
      saveToken(res.access_token);
      router.push("/dashboard");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Something went wrong");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex min-h-screen">
      {/* Left — poster panel */}
      <div className="hidden lg:flex lg:w-1/2 flex-col items-center justify-center gap-10 bg-indigo-600 px-16 py-20">
        <Image
          src="/billbustermascot.png"
          alt="BillBuster mascot"
          width={320}
          height={320}
          className="drop-shadow-2xl"
          priority
        />

        <div className="text-center">
          <h1 className="text-4xl font-extrabold text-white tracking-tight mb-4">
            BillBuster
          </h1>
          <p className="text-lg text-indigo-100 leading-relaxed max-w-sm">
            The subscription economy is designed to take more than you agreed to.
            We're designed to fight back.
          </p>
        </div>

        <ul className="space-y-3 text-sm text-indigo-100 w-full max-w-sm">
          {[
            ["Detect price hikes", "Catch the moment a company quietly raises your bill."],
            ["Spot ghost subscriptions", "Find charges you forgot you signed up for."],
            ["Draft dispute emails", "AI-written refund requests, sent in one click."],
            ["Cancel window alerts", "Know exactly when to cancel before you're charged."],
          ].map(([title, desc]) => (
            <li key={title} className="flex items-start gap-3">
              <span className="mt-0.5 h-5 w-5 shrink-0 rounded-full bg-indigo-500 flex items-center justify-center">
                <svg className="h-3 w-3 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={3}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
                </svg>
              </span>
              <span>
                <span className="font-semibold text-white">{title} — </span>
                {desc}
              </span>
            </li>
          ))}
        </ul>
      </div>

      {/* Right — form panel */}
      <div className="flex flex-1 flex-col items-center justify-center bg-gray-50 px-6 py-12">
        {/* Mobile logo (shown only when left panel is hidden) */}
        <div className="flex lg:hidden flex-col items-center gap-3 mb-10">
          <Image src="/billbustermascot.png" alt="BillBuster" width={96} height={96} className="drop-shadow-md" />
          <span className="text-2xl font-bold text-gray-900">BillBuster</span>
          <p className="text-sm text-gray-500 text-center max-w-xs">
            Monitor, decode, and fight back against the subscription economy.
          </p>
        </div>

        <div className="w-full max-w-sm">
          <div className="rounded-2xl border border-gray-200 bg-white p-8 shadow-sm">
            <h2 className="text-lg font-semibold text-gray-900 mb-2">
              {mode === "login" ? "Sign in to your account" : "Create your account"}
            </h2>
            <p className="text-sm text-gray-500 mb-6">
              {mode === "login"
                ? "Welcome back. Your subscriptions have been monitored."
                : "Start tracking, disputing, and reclaiming what's yours."}
            </p>

            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Email</label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
                  placeholder="you@example.com"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Password</label>
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
                  placeholder="••••••••"
                />
              </div>

              {error && (
                <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>
              )}

              <button
                type="submit"
                disabled={loading}
                className="w-full rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50 transition-colors"
              >
                {loading ? "Please wait…" : mode === "login" ? "Sign in" : "Create account"}
              </button>
            </form>

            <p className="mt-4 text-center text-sm text-gray-600">
              {mode === "login" ? "Don't have an account? " : "Already have an account? "}
              <button
                onClick={() => setMode(mode === "login" ? "register" : "login")}
                className="font-medium text-indigo-600 hover:underline"
              >
                {mode === "login" ? "Sign up" : "Sign in"}
              </button>
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}

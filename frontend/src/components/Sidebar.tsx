"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  LayoutDashboard,
  CreditCard,
  Bell,
  FileText,
  LogOut,
  ShieldAlert,
  Settings,
} from "lucide-react";
import { clearToken } from "@/lib/auth";

const navItems = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/subscriptions", label: "Subscriptions", icon: CreditCard },
  { href: "/alerts", label: "Alerts", icon: Bell },
  { href: "/disputes", label: "Disputes", icon: FileText },
  { href: "/settings", label: "Settings", icon: Settings },
];

export function Sidebar() {
  const pathname = usePathname();
  const router = useRouter();

  function handleLogout() {
    clearToken();
    router.push("/login");
  }

  return (
    <aside className="sidebar">
      {/* Logo */}
      <div className="flex-between" style={{ paddingBottom: '16px', borderBottom: '1px solid var(--border-color)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
          <ShieldAlert color="var(--accent-primary)" size={24} />
          <h2 style={{ margin: 0, fontSize: '1.25rem' }}>BillBuster</h2>
        </div>
      </div>

      {/* Nav links */}
      <nav className="sidebar-nav" style={{ flex: 1 }}>
        {navItems.map(({ href, label, icon: Icon }) => (
          <Link
            key={href}
            href={href}
            className={`nav-link ${pathname.startsWith(href) ? "active" : ""}`}
          >
            <Icon size={18} />
            {label}
          </Link>
        ))}
      </nav>

      {/* Logout */}
      <div style={{ paddingTop: '16px', borderTop: '1px solid var(--border-color)' }}>
        <button onClick={handleLogout} className="nav-link" style={{ width: '100%', background: 'none', border: 'none', cursor: 'pointer', textAlign: 'left' }}>
          <LogOut size={18} />
          Log out
        </button>
      </div>
    </aside>
  );
}

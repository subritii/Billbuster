interface Props {
  status: "green" | "yellow" | "red" | string;
  days?: number;
}

const styles: Record<string, { badge: string; dot: string; label: string }> = {
  green:  { badge: "bg-emerald-100 text-emerald-800", dot: "bg-emerald-500", label: "Safe to cancel" },
  yellow: { badge: "bg-amber-100 text-amber-800",     dot: "bg-amber-500",   label: "Cancel soon" },
  red:    { badge: "bg-red-100 text-red-800",          dot: "bg-red-500",     label: "Billing imminent" },
};

export function KillSwitchBadge({ status, days }: Props) {
  const s = styles[status] ?? styles.green;
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold ${s.badge}`}>
      <span className={`h-1.5 w-1.5 rounded-full ${s.dot}`} />
      {s.label}
      {days !== undefined && days >= 0 && (
        <span className="opacity-70">· {days === 0 ? "today" : `${days}d`}</span>
      )}
    </span>
  );
}

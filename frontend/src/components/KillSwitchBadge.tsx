import clsx from "clsx";

interface Props {
  status: "green" | "yellow" | "red";
  days?: number;
}

const labels: Record<string, string> = {
  green: "Safe",
  yellow: "Act Soon",
  red: "At Risk",
};

export function KillSwitchBadge({ status, days }: Props) {
  return (
    <span
      className={clsx(
        "inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold",
        status === "green" && "bg-emerald-100 text-emerald-800",
        status === "yellow" && "bg-amber-100 text-amber-800",
        status === "red" && "bg-red-100 text-red-800"
      )}
    >
      <span
        className={clsx(
          "h-1.5 w-1.5 rounded-full",
          status === "green" && "bg-emerald-500",
          status === "yellow" && "bg-amber-500",
          status === "red" && "bg-red-500"
        )}
      />
      {labels[status]}
      {days !== undefined && days >= 0 && ` · ${days}d`}
    </span>
  );
}

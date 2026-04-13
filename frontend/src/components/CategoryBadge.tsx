import clsx from "clsx";

const colors: Record<string, string> = {
  streaming: "bg-purple-100 text-purple-800",
  software: "bg-blue-100 text-blue-800",
  fitness: "bg-orange-100 text-orange-800",
  cloud_storage: "bg-sky-100 text-sky-800",
  news_media: "bg-indigo-100 text-indigo-800",
  food_delivery: "bg-yellow-100 text-yellow-800",
  digital_service: "bg-teal-100 text-teal-800",
  physical_continuity: "bg-pink-100 text-pink-800",
  unknown: "bg-gray-100 text-gray-600",
};

export function CategoryBadge({ category }: { category: string }) {
  const label = category.replace(/_/g, " ");
  return (
    <span
      className={clsx(
        "rounded-md px-2 py-0.5 text-xs font-medium capitalize",
        colors[category] ?? colors.unknown
      )}
    >
      {label}
    </span>
  );
}

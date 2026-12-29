export function formatDate(value: string | null) {
  if (!value) return "Undated";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "Undated"
    : date.toLocaleDateString("en-US", {
      month: "short",
      day: "numeric",
      year: "numeric",
    });
}

export function timestamp(value: string | null) {
  return Date.parse(value ?? "") || 0;
}

export function relativeDate(value: string | null, reference: Date | null) {
  const published = timestamp(value);
  if (!published || !reference) return formatDate(value);
  const elapsed = reference.getTime() - published;
  if (elapsed < 0 || elapsed >= 7 * 86400000) return formatDate(value);
  if (elapsed < 60000) return "Just published";
  if (elapsed < 3600000) return `${Math.floor(elapsed / 60000)}m ago`;
  if (elapsed < 86400000) return `${Math.floor(elapsed / 3600000)}h ago`;
  return `${Math.floor(elapsed / 86400000)}d ago`;
}

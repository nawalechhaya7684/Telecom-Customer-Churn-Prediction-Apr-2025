export const pct = (x, digits = 1) => (x == null ? "—" : `${(x * 100).toFixed(digits)}%`);

export const recordId = (id) => `#${String(id).padStart(6, "0")}`;

export function formatTimestamp(iso) {
  return new Date(iso).toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false,
  });
}

export const ARCHITECTURE_NAMES = {
  efficientnet_v2_s: "EfficientNetV2-S",
};

export const displayName = (health, label) => health?.class_info?.[label]?.display_name ?? label;

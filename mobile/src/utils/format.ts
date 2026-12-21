/**
 * Formatting and URL normalization helpers.
 */

/**
 * Normalize a user-supplied laptop backend URL to its origin root.
 *
 * Strips trailing slashes and accidentally pasted `/api/v1` (or `/api/v1/health`)
 * suffixes so the API client never constructs `/api/v1/api/v1/...`.
 */
export function normalizeBaseUrl(raw: string): string {
  let trimmed = raw.trim();
  if (!trimmed) {
    return "";
  }
  if (!/^https?:\/\//i.test(trimmed)) {
    trimmed = `http://${trimmed}`;
  }
  // Remove trailing slashes first
  trimmed = trimmed.replace(/\/+$/, "");
  // Strip accidentally pasted /api/v1/health or /api/v1 suffix
  trimmed = trimmed.replace(/\/api\/v1(\/health)?$/i, "");
  return trimmed.replace(/\/+$/, "");
}

export function isValidServerUrl(url: string): boolean {
  if (!url) {
    return false;
  }
  try {
    const parsed = new URL(url);
    return parsed.protocol === "http:" || parsed.protocol === "https:";
  } catch {
    return false;
  }
}

export function resolveMediaUrl(baseUrl: string, relativeApiPath: string): string {
  if (!relativeApiPath) {
    return "";
  }
  if (/^https?:\/\//i.test(relativeApiPath)) {
    return relativeApiPath;
  }
  const cleanBase = normalizeBaseUrl(baseUrl);
  const cleanPath = relativeApiPath.startsWith("/")
    ? relativeApiPath
    : `/${relativeApiPath}`;
  return `${cleanBase}${cleanPath}`;
}

export function formatPrice(
  amount: string | number | null | undefined,
  currency: string = "INR"
): string {
  if (amount === null || amount === undefined || amount === "") {
    return "—";
  }
  const numeric = typeof amount === "number" ? amount : Number(amount);
  if (Number.isNaN(numeric)) {
    return `${currency} ${amount}`;
  }
  try {
    return new Intl.NumberFormat("en-IN", {
      style: "currency",
      currency,
      maximumFractionDigits: numeric % 1 === 0 ? 0 : 2,
    }).format(numeric);
  } catch {
    return `${currency} ${numeric.toFixed(2)}`;
  }
}

export function formatDate(isoDate: string | null | undefined): string {
  if (!isoDate) {
    return "—";
  }
  const parsed = new Date(isoDate);
  if (Number.isNaN(parsed.getTime())) {
    return isoDate;
  }
  return parsed.toLocaleDateString("en-IN", {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

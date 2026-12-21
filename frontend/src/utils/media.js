import { API_BASE_URL } from "../api/client";

export const MAX_UPLOAD_MB = 10;
export const MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024;

export function validateFileMaxSize(file, maxMb = MAX_UPLOAD_MB) {
  if (!file) return null;
  if (file.size > maxMb * 1024 * 1024) {
    const actualMb = (file.size / (1024 * 1024)).toFixed(1);
    return `File "${file.name}" (${actualMb} MB) exceeds the ${maxMb} MB maximum upload limit.`;
  }
  return null;
}

const BACKEND_ORIGIN = API_BASE_URL ? API_BASE_URL.replace(/\/api\/v1$/, "") : "";

export function resolveMediaUrl(url) {
  if (!url) return "";
  const trimmed = String(url).trim();
  if (!trimmed) return "";
  if (
    trimmed.startsWith("http://") ||
    trimmed.startsWith("https://") ||
    trimmed.startsWith("data:") ||
    trimmed.startsWith("blob:")
  ) {
    return trimmed;
  }
  if (trimmed.startsWith("/")) {
    return BACKEND_ORIGIN ? `${BACKEND_ORIGIN}${trimmed}` : trimmed;
  }
  return trimmed;
}

const CATEGORY_THEMES = {
  catering: { bg1: "#c2410c", bg2: "#fb923c", label: "Catering & Culinary" },
  "party halls": { bg1: "#4338ca", bg2: "#818cf8", label: "Party Halls" },
  decoration: { bg1: "#be185d", bg2: "#f472b6", label: "Event Decoration" },
  photography: { bg1: "#1e3a8a", bg2: "#60a5fa", label: "Photography & Cinema" },
  security: { bg1: "#0f172a", bg2: "#475569", label: "Event Security" },
  florist: { bg1: "#9d174d", bg2: "#f9a8d4", label: "Floral Design" },
  "lighting & sound": { bg1: "#4c1d95", bg2: "#a78bfa", label: "Lighting & Sound" },
  "makeup & styling": { bg1: "#831843", bg2: "#f472b6", label: "Makeup & Styling" },
  "music & dj": { bg1: "#0e7490", bg2: "#22d3ee", label: "Music & DJ" },
  transportation: { bg1: "#1e293b", bg2: "#64748b", label: "Guest Transportation" },
  venue: { bg1: "#92400e", bg2: "#f59e0b", label: "Event Venue" },
};

export function getCategoryFallbackImage(categoryName) {
  const key = (categoryName || "").trim().toLowerCase();
  const theme = CATEGORY_THEMES[key] || {
    bg1: "#1d4ed8",
    bg2: "#60a5fa",
    label: categoryName || "Verified Event Vendor",
  };
  const safeLabel = theme.label.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="480" height="300" viewBox="0 0 480 300">
    <defs>
      <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0%" stop-color="${theme.bg1}"/>
        <stop offset="100%" stop-color="${theme.bg2}"/>
      </linearGradient>
    </defs>
    <rect width="480" height="300" fill="url(#g)"/>
    <circle cx="410" cy="60" r="70" fill="#ffffff" fill-opacity="0.10"/>
    <circle cx="70" cy="245" r="90" fill="#ffffff" fill-opacity="0.08"/>
    <rect x="196" y="84" width="88" height="62" rx="12" fill="#ffffff" fill-opacity="0.18" stroke="#ffffff" stroke-opacity="0.55" stroke-width="2"/>
    <circle cx="222" cy="107" r="7" fill="#ffffff" fill-opacity="0.85"/>
    <path d="M206 136l22-20 16 14 14-12 16 18H206z" fill="#ffffff" fill-opacity="0.85"/>
    <text x="240" y="188" text-anchor="middle" fill="#ffffff" font-family="system-ui,-apple-system,Segoe UI,sans-serif" font-size="22" font-weight="700">${safeLabel}</text>
    <text x="240" y="214" text-anchor="middle" fill="#ffffff" fill-opacity="0.85" font-family="system-ui,-apple-system,Segoe UI,sans-serif" font-size="13">TAG-VB Verified Partner</text>
  </svg>`;
  return `data:image/svg+xml;utf8,${encodeURIComponent(svg)}`;
}

export function getVendorImageSrc(url, categoryName) {
  return resolveMediaUrl(url) || getCategoryFallbackImage(categoryName);
}

export function handleMediaError(e, categoryName) {
  const img = e.currentTarget;
  if (img.dataset.fallbackApplied === "true") return;
  img.dataset.fallbackApplied = "true";
  img.src = getCategoryFallbackImage(categoryName);
}

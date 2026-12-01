export const APPLICATION_STATUSES = [
  "Interested",
  "Preparing",
  "Submitted",
  "Interview",
  "Offer",
  "Rejected",
  "Withdrawn",
];

export function normalizeOpportunity(item = {}) {
  const url = String(item.url || item.link || "").trim();
  const title = String(item.title || "Untitled opportunity").trim();
  const source = String(item.source || "Academic source").trim();
  const id = String(item.id || url || `${title}:${source}`);
  return {
    ...item,
    id,
    title,
    url,
    source,
    status: APPLICATION_STATUSES.includes(item.status) ? item.status : "Interested",
    savedAt: item.savedAt || new Date().toISOString(),
    updatedAt: item.updatedAt || item.savedAt || new Date().toISOString(),
    deadline: item.deadline || "",
    notes: item.notes || "",
    nextAction: item.nextAction || "",
  };
}

export function updateOpportunity(items, id, patch) {
  return items.map((item) => item.id === id
    ? { ...item, ...patch, id: item.id, updatedAt: new Date().toISOString() }
    : item);
}

export function getOpportunityCounts(items) {
  return APPLICATION_STATUSES.reduce((counts, status) => {
    counts[status] = items.filter((item) => (item.status || "Interested") === status).length;
    return counts;
  }, {});
}

export function isDeadlineUpcoming(deadline, now = new Date()) {
  if (!deadline) return false;
  const parsed = new Date(deadline);
  if (Number.isNaN(parsed.getTime())) return false;
  const today = new Date(now);
  today.setHours(0, 0, 0, 0);
  const target = new Date(parsed);
  target.setHours(0, 0, 0, 0);
  const days = Math.ceil((target - today) / 86400000);
  return days >= 0 && days <= 30;
}

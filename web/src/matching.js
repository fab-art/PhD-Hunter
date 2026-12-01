export function tokenize(value = "") {
  return new Set(
    value.toLowerCase().normalize("NFKD").replace(/[^a-z0-9\s]/g, " ")
      .split(/\s+/).filter((word) => word.length > 2)
  );
}

export function explainMatch(profile, opportunity) {
  const profileTerms = tokenize([
    profile?.discipline, profile?.researchInterests, profile?.skills,
    profile?.degree, profile?.experience
  ].join(" "));
  const opportunityTerms = tokenize([
    opportunity?.title, opportunity?.institution, opportunity?.country,
    opportunity?.description
  ].join(" "));
  if (!profileTerms.size || !opportunityTerms.size) {
    return { score: 0, matchedTerms: [], missingTerms: [] };
  }
  const matchedTerms = [...profileTerms].filter((term) => opportunityTerms.has(term));
  const score = Math.round((matchedTerms.length / Math.max(1, Math.min(profileTerms.size, 12))) * 100);
  return { score: Math.min(score, 99), matchedTerms, missingTerms: [] };
}

export function filterByCountry(opportunities, countries = []) {
  const filters = countries.map((country) => country.trim().toLowerCase()).filter(Boolean);
  if (!filters.length) return opportunities;
  return opportunities.filter((item) =>
    filters.some((country) => (item.country || "").toLowerCase().includes(country))
  );
}

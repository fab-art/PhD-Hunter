export async function searchOpportunities({
  apiUrl,
  payload,
  fetchImpl = fetch,
  attempts = 2,
  timeoutMs = 45000,
}) {
  let lastError;
  for (let attempt = 0; attempt < attempts; attempt += 1) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const response = await fetchImpl(`${apiUrl.replace(/\/$/, "")}/api/search`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
        signal: controller.signal,
      });
      if (!response.ok) {
        const retryable = response.status === 408 || response.status === 429 || response.status >= 500;
        const error = new Error(`Search service returned ${response.status}`);
        error.retryable = retryable;
        throw error;
      }
      const data = await response.json();
      if (!Array.isArray(data.results)) throw new Error("Search service returned an invalid response.");
      return data;
    } catch (error) {
      lastError = error.name === "AbortError"
        ? new Error("Search timed out. Try fewer keywords or pages.")
        : error;
      const retryable = error.name === "AbortError" || error.retryable || error instanceof TypeError;
      if (!retryable || attempt === attempts - 1) break;
      await new Promise((resolve) => setTimeout(resolve, 700 * (attempt + 1)));
    } finally {
      clearTimeout(timeout);
    }
  }
  throw lastError || new Error("Search could not be completed.");
}

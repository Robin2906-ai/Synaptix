/** The page a reader is on. The search text is deliberately absent: it stays out of addresses and logs. */
export type View = { page: string; topic: string; company: string };

const PAGES: Record<string, string> = {
  explore: "Explore", companies: "Companies", ask: "AI Assistant", saved: "Saved",
};

export function viewPath({ page, topic, company }: View): string {
  const name = Object.keys(PAGES).find(key => PAGES[key] === page);
  const params = new URLSearchParams();
  if (name) params.set("view", name);
  if (topic && topic !== "All") params.set("topic", topic);
  if (company) params.set("company", company);
  const query = params.toString();
  return query ? `/?${query}` : "/";
}

export function viewFrom(search: string): View {
  const params = new URLSearchParams(search);
  const name = params.get("view") ?? "";
  const page = Object.hasOwn(PAGES, name) ? PAGES[name] : "Home";
  // Limits match the search service. Only Explore filters by company.
  return {
    page,
    topic: (params.get("topic") ?? "").slice(0, 100) || "All",
    company: page === "Explore" ? (params.get("company") ?? "").slice(0, 200) : "",
  };
}

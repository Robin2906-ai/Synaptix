export const SITE_TITLE = "Synaptix — Intelligence. Connected.";
export const SITE_DESCRIPTION = "Technology news, explained simply, with sources you can check.";

export function storyPath(id: number) {
  return `/story/${id}`;
}

export function storyIdFrom(pathname: string): number | null {
  const match = /^\/story\/([1-9]\d{0,8})\/?$/.exec(pathname);
  return match ? Number(match[1]) : null;
}

/** The public origin, or null when this copy is private and should stay out of search engines. */
export function siteOrigin(value = process.env.SYNAPTIX_SITE_URL): string | null {
  try {
    const url = new URL(value ?? "");
    return url.protocol === "https:" && !url.username && !url.password ? url.origin : null;
  } catch {
    return null;
  }
}

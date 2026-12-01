export const fileHref = (url: string) => `/api/file?url=${encodeURIComponent(url)}`;
export const resourceHref = (cmid: string) => `/api/file?cmid=${cmid}`;

export function internalHref(url: string): string | null {
  let parsed: URL;
  try {
    parsed = new URL(url);
  } catch {
    return null;
  }
  const id = parsed.searchParams.get("id");
  const d = parsed.searchParams.get("d");
  const path = parsed.pathname;
  if (path.endsWith("/mod/assign/view.php") && id) return `/assignment/?id=${id}`;
  if (path.endsWith("/mod/forum/view.php") && id) return `/forum/?id=${id}`;
  if (path.endsWith("/mod/forum/discuss.php") && d) return `/thread/?id=${d}`;
  if (path.endsWith("/course/view.php") && id) return `/course/?id=${id}`;
  return null;
}

export const isWebUrl = (url: string) => /^https?:\/\//i.test(url);

export function sameOrigin(url: string, base: string): boolean {
  try {
    return new URL(url).origin === new URL(base).origin;
  } catch {
    return false;
  }
}

export function formatBytes(bytes: number | null | undefined): string {
  if (!bytes) return "";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

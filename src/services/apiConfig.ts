const configuredBaseUrl = (
  import.meta.env.VITE_API_BASE_URL as string | undefined
)?.trim();

export const apiBaseUrl = (
  configuredBaseUrl || "/api/v1"
).replace(/\/+$/, "");

export function websocketUrl(
  apiPath: string,
  portId: string,
): string {
  const url = new URL(apiPath, window.location.origin);
  url.protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  url.searchParams.set("port_id", portId);
  return url.toString();
}

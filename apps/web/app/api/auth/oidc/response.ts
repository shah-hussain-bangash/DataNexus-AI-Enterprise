import { NextResponse } from "next/server";

export const attemptCookie = "datanexus_oidc_attempt";

export function portalOrigin() {
  return new URL(process.env.DATANEXUS_PUBLIC_ORIGIN || "http://127.0.0.1:13000");
}

export function attemptOptions() {
  return { httpOnly: true, sameSite: "lax" as const, path: "/api/auth/oidc",
    secure: portalOrigin().protocol === "https:" };
}

export function authRedirect(target: string | URL) {
  const response = NextResponse.redirect(new URL(target, portalOrigin()), 303);
  response.headers.set("Cache-Control", "no-store");
  response.headers.set("Referrer-Policy", "no-referrer");
  return response;
}

export function providerRequest(action: "start" | "finish", body?: object) {
  return fetch(new URL(`/auth/oidc/${action}`, process.env.API_INTERNAL_URL || "http://api:8000"), {
    method: "POST", cache: "no-store", signal: AbortSignal.timeout(18_000),
    ...(body && { headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  });
}

import { NextRequest } from "next/server";
import { attemptCookie, attemptOptions, authRedirect, portalOrigin, providerRequest } from "../response";

export const dynamic = "force-dynamic";

export async function GET(request: NextRequest) {
  const attempt = request.cookies.get(attemptCookie)?.value;
  const code = request.nextUrl.searchParams.get("code");
  const state = request.nextUrl.searchParams.get("state");
  if (process.env.DATANEXUS_OIDC_ISSUER && attempt && code && state) {
    try {
      const upstream = await providerRequest("finish", { attempt, code, state });
      if (!upstream.ok) throw new Error("Identity rejected");
      const result = await upstream.json() as { access_token?: string; expires_in?: number };
      if (!result.access_token || !result.expires_in) throw new Error("Invalid portal session");
      const response = authRedirect("/");
      response.cookies.set(attemptCookie, "", { ...attemptOptions(), maxAge: 0 });
      response.cookies.set("datanexus_session", result.access_token, { httpOnly: true, sameSite: "lax",
        secure: portalOrigin().protocol === "https:", path: "/", maxAge: result.expires_in });
      return response;
    } catch {
      // Return a retryable message without exposing identity-provider details.
    }
  }
  const response = authRedirect("/sign-in?error=sso");
  response.cookies.set(attemptCookie, "", { ...attemptOptions(), maxAge: 0 });
  return response;
}

import { attemptCookie, attemptOptions, authRedirect, providerRequest } from "../response";

export const dynamic = "force-dynamic";

export async function GET() {
  const issuer = process.env.DATANEXUS_OIDC_ISSUER;
  if (issuer) {
    try {
      const upstream = await providerRequest("start");
      if (!upstream.ok) throw new Error("Enterprise sign-in unavailable");
      const result = await upstream.json() as { url: string; attempt: string };
      const destination = new URL(result.url);
      if (destination.origin !== new URL(issuer).origin || !result.attempt) throw new Error("Invalid provider response");
      const response = authRedirect(destination);
      response.cookies.set(attemptCookie, result.attempt, { ...attemptOptions(), maxAge: 300 });
      return response;
    } catch {
      return authRedirect("/sign-in?error=sso");
    }
  }
  return authRedirect("/sign-in");
}

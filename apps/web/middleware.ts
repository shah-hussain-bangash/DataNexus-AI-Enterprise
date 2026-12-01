import { NextRequest, NextResponse } from "next/server";
export function middleware(request: NextRequest) {
  const { pathname, searchParams } = request.nextUrl;
  const hostedDemo = process.env.NEXT_PUBLIC_DATANEXUS_HOSTED_DEMO === "true";
  const hasSession = Boolean(request.cookies.get("datanexus_session")?.value);
  const isWorkspace = pathname === "/workspaces" || pathname === "/workspaces/";
  if ((pathname === "/" || (hostedDemo && isWorkspace)) && !hasSession) {
    const signInUrl = new URL("/sign-in", request.url);
    if (hostedDemo && isWorkspace && request.nextUrl.search) {
      signInUrl.searchParams.set("returnTo", "/workspaces" + request.nextUrl.search);
    }
    return NextResponse.redirect(signInUrl);
  }
  if (hostedDemo && pathname === "/" && searchParams.get("view") !== "aviation") {
    return NextResponse.redirect(new URL("/workspaces", request.url));
  }
  // Only token presence here; FastAPI checks signature and expiration.
  // Sign-in remains accessible even if a cookie expires.
  return NextResponse.next();
}
export const config = { matcher: ["/", "/workspaces"] };

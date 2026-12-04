import { NextRequest, NextResponse } from "next/server";
export async function POST(request: NextRequest) {
  const origin = request.headers.get("origin");
  if (origin && origin !== process.env.DATANEXUS_PUBLIC_ORIGIN) return NextResponse.json({ error: "Invalid origin" }, { status: 403 });
  const token = request.cookies.get("datanexus_session")?.value;
  if (token) {
    try {
      const upstream = await fetch(new URL("/auth/logout", process.env.API_INTERNAL_URL || "http://api:8000"), {
        method: "POST", headers: { Authorization: "Bearer " + token },
        cache: "no-store", signal: AbortSignal.timeout(7000),
      });
      if (!upstream.ok) throw new Error("Logout failed");
    } catch {
      return NextResponse.json({ error: "Sign-out unavailable. Please try again." },
        { status: 503, headers: { "Cache-Control": "no-store" } });
    }
  }
  const response = NextResponse.json({ ok: true }, { headers: { "Cache-Control": "no-store" } });
  response.cookies.set("datanexus_session", "", { httpOnly: true, sameSite: "strict",
    secure: process.env.NODE_ENV === "production", path: "/", maxAge: 0 });
  return response;
}

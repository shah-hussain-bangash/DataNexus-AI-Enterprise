import { NextResponse } from "next/server";

export const dynamic = "force-dynamic";

export async function GET() {
  let healthy = false;
  try {
    const response = await fetch(new URL("/health", process.env.API_INTERNAL_URL || "http://api:8000"), {
      cache: "no-store",
      signal: AbortSignal.timeout(2500),
    });
    healthy = response.ok && (await response.json())?.status === "ok";
  } catch {
    // An unavailable or invalid backend response means the demo is not ready.
  }

  return NextResponse.json({ status: healthy ? "ok" : "unavailable" }, {
    status: healthy ? 200 : 503,
    headers: { "Cache-Control": "no-store" },
  });
}

import { NextResponse } from "next/server";

export const dynamic = "force-dynamic";

export function GET() {
  return NextResponse.json({ enterprise: Boolean(process.env.DATANEXUS_OIDC_ISSUER) },
    { headers: { "Cache-Control": "no-store" } });
}

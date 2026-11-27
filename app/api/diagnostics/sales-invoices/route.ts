import { requireApiUser, apiError } from "../../../../lib/api-auth";
import { NextResponse } from "next/server";
import { rawSalesInvoices } from "../../../../lib/accurate";

export const dynamic = "force-dynamic";

export async function GET() {
  try { await requireApiUser(); } catch (e: any) { return apiError(e); }
  try {
    const response = await rawSalesInvoices();
    return NextResponse.json({ ok: true, response });
  } catch (e: any) {
    return NextResponse.json({ ok: false, error: e?.message || "Gagal mengambil daftar faktur penjualan" }, { status: 500 });
  }
}

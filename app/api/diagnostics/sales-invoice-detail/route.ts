import { requireApiUser, apiError } from "../../../../lib/api-auth";
import { NextRequest, NextResponse } from "next/server";
import { rawSalesInvoiceDetail } from "../../../../lib/accurate";

export const dynamic = "force-dynamic";

export async function GET(req: NextRequest) {
  try { await requireApiUser(); } catch (e: any) { return apiError(e); }
  try {
    const id = Number(new URL(req.url).searchParams.get("id"));
    if (!id) return NextResponse.json({ ok: false, error: "Isi parameter ?id=ID_FAKTUR" }, { status: 400 });
    const response = await rawSalesInvoiceDetail(id);
    return NextResponse.json({ ok: true, response });
  } catch (e: any) {
    return NextResponse.json({ ok: false, error: e?.message || "Gagal mengambil detail faktur penjualan" }, { status: 500 });
  }
}

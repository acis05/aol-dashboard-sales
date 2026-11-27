import { NextRequest, NextResponse } from "next/server";
import { requireApiUser, apiError } from "../../../lib/api-auth";
import { buildSalesAnalytics } from "../../../lib/sales-analytics";
export const dynamic="force-dynamic";
export async function GET(req:NextRequest){
 try{await requireApiUser()}catch(e:any){return apiError(e)}
 try{const u=new URL(req.url);const now=new Date();const from=u.searchParams.get("from")||`${now.getFullYear()}-01-01`;const to=u.searchParams.get("to")||now.toISOString().slice(0,10);return NextResponse.json({ok:true,data:await buildSalesAnalytics(from,to)})}
 catch(e:any){return NextResponse.json({ok:false,error:e?.message||"Gagal membaca analisa penjualan"},{status:500})}
}

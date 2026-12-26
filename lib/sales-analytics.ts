import { listSalesInvoices, getSalesInvoiceDetail, getCustomerDetail, getCustomerCategoryDetail } from "./accurate";

type Bucket={key:string;name:string;omzet:number;qty:number;hpp:number;grossProfit:number;costComplete?:boolean};

const n=(v:any)=>{const x=Number(v);return Number.isFinite(x)?x:0};
const s=(...v:any[])=>{for(const x of v){if(x!==undefined&&x!==null&&String(x).trim()!=="")return String(x)}return ""};

function detailOf(body:any){return body?.d ?? body?.data?.d ?? body?.data ?? body?.result ?? body ?? {}};
function lineArray(d:any):any[]{
 const c=[d?.detailItem,d?.detailItems,d?.detailSalesInvoice,d?.detailSalesInvoiceList,d?.salesInvoiceDetail,d?.salesInvoiceDetails,d?.details,d?.detail];
 return c.find(Array.isArray)||[];
}
function lineItem(x:any){
 const item=x?.item||x?.itemRef||x?.itemData||{};
 const itemNo=s(item?.no,x?.itemNo,x?.itemNoRef,x?.no);
 const itemName=s(item?.name,x?.itemName,x?.itemNameRef,x?.description,itemNo,"Tanpa nama barang");
 const qty=n(x?.quantity ?? x?.qty ?? x?.itemQuantity ?? x?.quantityBase);
 const unitPrice=n(x?.unitPrice ?? x?.price ?? x?.sellingPrice ?? x?.unitPriceBase);
 const lineAmountCandidates=[x?.netAmount,x?.totalPrice,x?.totalAmount,x?.amount,x?.salesAmount,x?.baseAmount,x?.primeAmount];
 let omzet=0; for(const v of lineAmountCandidates){if(v!==undefined&&v!==null&&Number.isFinite(Number(v))){omzet=Math.abs(Number(v)); if(omzet) break;}}
 if(!omzet && qty && unitPrice) omzet=Math.abs(qty*unitPrice);
 const discount=n(x?.discountAmount ?? x?.itemCashDiscount ?? x?.cashDiscountAmount);
 if(!lineAmountCandidates.some(v=>v!==undefined&&v!==null) && discount) omzet=Math.max(0,omzet-Math.abs(discount));
 const costUnit=n(x?.unitCost ?? x?.cost ?? x?.costPrice ?? x?.itemCost ?? x?.averageCost ?? x?.avgCost ?? x?.lastCost);
 let hpp=n(x?.cogsAmount ?? x?.costOfGoodsSold ?? x?.totalCost ?? x?.costAmount ?? x?.hpp);
 if(!hpp && costUnit && qty) hpp=Math.abs(costUnit*qty);
 const costKnown=[x?.cogsAmount,x?.costOfGoodsSold,x?.totalCost,x?.costAmount,x?.hpp].some(v=>v!=null&&v!==""&&Number.isFinite(Number(v))) || costUnit>0;
 return {costKnown,itemNo,itemName,qty:Math.abs(qty),omzet:Math.abs(omzet),hpp:Math.abs(hpp),raw:x};
}
function salesmanOf(line:any,d:any){
 const e=line?.salesman||line?.employee||d?.salesman||d?.employee||{};
 return {key:s(e?.id,e?.no,line?.salesmanId,line?.employeeId,d?.salesmanId,d?.employeeId,"-"),name:s(e?.name,line?.salesmanName,line?.employeeName,d?.salesmanName,d?.employeeName,"Tanpa Salesman")};
}
function customerOf(d:any,h:any){
 const c=d?.customer||h?.customer||{};
 return {id:n(c?.id ?? d?.customerId ?? h?.customerId),no:s(c?.customerNo,c?.no,d?.customerNo,h?.customerNo),name:s(c?.name,d?.customerName,h?.customerName,d?.customerNo,h?.customerNo,"Tanpa Pelanggan"),categoryId:n(c?.categoryId ?? c?.customerCategoryId ?? d?.customerCategoryId),categoryName:s(c?.category?.name,c?.customerCategory?.name,d?.customerCategoryName)};
}
function add(map:Map<string,Bucket>,key:string,name:string,v:{omzet?:number;qty?:number;hpp?:number;costKnown?:boolean}){const k=key||name||"-";const b=map.get(k)||{key:k,name:name||k,omzet:0,qty:0,hpp:0,grossProfit:0};b.omzet+=v.omzet||0;b.qty+=v.qty||0;b.hpp+=v.hpp||0;b.grossProfit=b.omzet-b.hpp;if(v.costKnown!==undefined)b.costComplete=(b.costComplete!==false)&&v.costKnown;map.set(k,b)}
function top(map:Map<string,Bucket>,field:keyof Bucket){return [...map.values()].sort((a,b)=>Number(b[field])-Number(a[field])).slice(0,10)}

export async function buildSalesAnalytics(from:string,to:string){
 const headers=await listSalesInvoices(from,to);
 const itemMap=new Map<string,Bucket>(),customerMap=new Map<string,Bucket>(),salesmanMap=new Map<string,Bucket>(),categoryMap=new Map<string,Bucket>();
 const customerCache=new Map<number,any>(),categoryCache=new Map<number,string>();
 const lastPurchases=new Map<string,{key:string;name:string;lastDate:string;omzet:number;days:number;invoiceId:number}>();
 let totalOmzet=0,totalQty=0,totalHpp=0,mappedLines=0;
 const batchSize=5;
 for(let i=0;i<headers.length;i+=batchSize){
  const batch=headers.slice(i,i+batchSize);
  const details=await Promise.all(batch.map(async h=>({h,body:await getSalesInvoiceDetail(h.id)})));
  for(const {h,body} of details){
   const d=detailOf(body); let cust=customerOf(d,h);
   if(cust.id && (!cust.name || !cust.categoryName || !cust.categoryId)){
    let cd=customerCache.get(cust.id); if(!cd){try{cd=detailOf(await getCustomerDetail(cust.id));customerCache.set(cust.id,cd)}catch{}}
    if(cd){const c2=customerOf({customer:cd},h);cust={id:cust.id,no:cust.no||c2.no,name:(cust.name&&cust.name!==cust.no)?cust.name:c2.name,categoryId:cust.categoryId||c2.categoryId,categoryName:cust.categoryName||c2.categoryName}}
   }
   if(cust.categoryId && !cust.categoryName){let cn=categoryCache.get(cust.categoryId);if(!cn){try{const cat=detailOf(await getCustomerCategoryDetail(cust.categoryId));cn=s(cat?.name,cat?.description,`Kategori ${cust.categoryId}`);categoryCache.set(cust.categoryId,cn)}catch{}}cust.categoryName=cn||`Kategori ${cust.categoryId}`}
   const lines=lineArray(d);
   let invoiceOmzet=0;
   for(const raw of lines){
    const line=lineItem(raw); if(!line.itemNo&&!line.itemName) continue; mappedLines++;
    invoiceOmzet+=line.omzet; totalQty+=line.qty; totalHpp+=line.hpp;
    add(itemMap,line.itemNo||line.itemName,line.itemName,{omzet:line.omzet,qty:line.qty,hpp:line.hpp,costKnown:line.costKnown});
    const sm=salesmanOf(raw,d); add(salesmanMap,sm.key,sm.name,{omzet:line.omzet,qty:line.qty,hpp:line.hpp});
   }
   if(!invoiceOmzet){invoiceOmzet=Math.abs(n(d?.totalAmount ?? d?.totalPrice ?? d?.netAmount ?? d?.grandTotal ?? d?.primeOwing ?? d?.owing));}
   totalOmzet+=invoiceOmzet;
   const customerKey=cust.no||(cust.id?String(cust.id):"");
   if(customerKey){
    add(customerMap,customerKey,cust.name,{omzet:invoiceOmzet});
    const rawDate=String(h.transDate||d.transDate||"");
    const m=rawDate.match(/^(\d{2})\/(\d{2})\/(\d{4})/);
    const lastDate=m?`${m[3]}-${m[2]}-${m[1]}`:rawDate.slice(0,10);
    const days=Math.floor((Date.parse(to)-Date.parse(lastDate))/86400000);
    const old=lastPurchases.get(customerKey);
    if(Number.isFinite(days)&&days>=0&&(!old||lastDate>old.lastDate||(lastDate===old.lastDate&&Number(h.id)>old.invoiceId)))lastPurchases.set(customerKey,{key:customerKey,name:cust.name,lastDate,omzet:invoiceOmzet,days,invoiceId:Number(h.id)});
   }
   add(categoryMap,String(cust.categoryId||cust.categoryName||"-"),cust.categoryName||"Tanpa Tipe Pelanggan",{omzet:invoiceOmzet});
  }
 }
 return {
  period:{from,to},summary:{invoiceCount:headers.length,totalOmzet,totalQty,totalHpp,grossProfit:totalOmzet-totalHpp,mappedLines,hppAvailable:itemMap.size>0&&[...itemMap.values()].every(x=>x.costComplete===true),customerCount:customerMap.size},
  topItemsBySales:top(itemMap,"omzet"),topCustomers:top(customerMap,"omzet"),topSalesmen:top(salesmanMap,"omzet"),topCustomerTypes:top(categoryMap,"omzet"),topItemsByQty:top(itemMap,"qty"),topGrossProfitItems:top(new Map([...itemMap].filter(([,v])=>v.costComplete===true)),"grossProfit"),bottomGrossProfitItems:[...itemMap.values()].filter(v=>v.costComplete===true).sort((a,b)=>a.grossProfit-b.grossProfit).slice(0,10),inactiveCustomers:[...lastPurchases.values()].filter(v=>v.days>=30).sort((a,b)=>b.days-a.days).slice(0,10)
 };
}

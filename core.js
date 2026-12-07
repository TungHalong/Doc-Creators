"use strict";
const DocCore = (function makeCore(){
 const letterKinds=[
 ["request","Đề nghị","đề nghị|kiến nghị"],["inquiry","Hỏi thông tin","hỏi thông tin|đề nghị cung cấp thông tin"],["approval_request","Xin chấp thuận","xin chấp thuận|xin phê duyệt"],["inform","Thông tin","cung cấp thông tin|thông tin về"],["comment","Tham gia ý kiến","góp ý|tham gia ý kiến|xin ý kiến|lấy ý kiến"],["invitation","Mời tham dự","mời tham dự|kính mời"],["reminder","Đôn đốc","đôn đốc|nhắc nhở"],["coordination","Phối hợp","phối hợp|hiệp đồng"],["assistance","Đề nghị hỗ trợ","đề nghị hỗ trợ|đề nghị giúp đỡ"],["reply","Phúc đáp","phúc đáp|trả lời|hồi đáp"],["confirm","Xác nhận","xác nhận"],["petition_reply","Trả lời kiến nghị","trả lời kiến nghị"],["proposal_reply","Trả lời đề xuất","trả lời đề xuất"],["forward","Chuyển văn bản","chuyển tiếp|chuyển văn bản"]];
 const otherKinds=[["report","Báo cáo","báo cáo kết quả|báo cáo tình hình|yêu cầu báo cáo|báo cáo"],["plan","Kế hoạch","lập kế hoạch|xây dựng kế hoạch|triển khai kế hoạch"],["submission","Tờ trình","tờ trình|xin chủ trương"],["clarify","Giải trình","giải trình|làm rõ"],["instruction","Hướng dẫn","hướng dẫn"],["notice","Thông báo","thông báo"]];
 const kinds=[...letterKinds,...otherKinds];
 const clean=s=>String(s??"").normalize("NFC").replace(/\s+/g," ").trim();
 const norm=s=>clean(s).toLocaleLowerCase("vi");
 const tokens=s=>new Set(norm(s).match(/[\p{L}\p{N}]+/gu)||[]);
 const score=(a,b)=>{const aa=tokens(a),bb=tokens(b);return [...aa].filter(x=>bb.has(x)).length/Math.max(1,aa.size)};
 const missing=s=>!clean(s)||/\[CẦN BỔ SUNG[^\]]*\]/u.test(s);
 const numberPattern=/\b\d+\/[A-ZĐ](?:[A-ZĐ0-9.-]*[A-ZĐ0-9])?/gu;
 const replies=new Set(["reply","comment","clarify","petition_reply","proposal_reply"]);
 function classify(text,relation="unknown"){
  const t=norm(text);let matches=kinds.filter(x=>new RegExp(x[2],"iu").test(t)).map(x=>x[0]);
  const priority=["petition_reply","proposal_reply","clarify","report","comment","reply","plan","submission","approval_request","assistance","inquiry","coordination","reminder","invitation","forward","confirm","instruction","notice","inform","request"];
  matches=priority.filter(k=>matches.includes(k));
  return {suggested:matches[0]||null,alternatives:matches.slice(1),relation,needsReview:true,warning:relation==="unknown"?"Cần xác nhận quan hệ hành chính":""};
 }
 function extractTasks(text){
  return String(text??"").split(/\r?\n|;\s*/u).map(clean).filter(s=>/^(?:[-•]|\d+[.)])?\s*(?:đề nghị|yêu cầu|giao|thực hiện|báo cáo|phối hợp|tổ chức|gửi|hoàn thành|rà soát|tổng hợp|trình)(?=\s|[,:.]|$)/iu.test(s)||/(?:yêu cầu|đề nghị|giao nhiệm vụ|trước ngày|chậm nhất)/iu.test(s)).map((quote,i)=>({id:`T${i+1}`,quote,deadline:quote.match(/(?:trước ngày|chậm nhất(?: là)?|đến ngày)\s*(\d{1,2}[./-]\d{1,2}[./-]\d{4})/iu)?.[1]||null,status:"unconfirmed",answer:""}));
 }
 function validateSource(s,asOf){
  if(!s||!s.id||!s.version||!s.text||!s.reviewed||s.status!=="active")return false;
  if(!/^\d{4}-\d{2}-\d{2}$/.test(asOf||""))return false;
  if(s.validFrom&&s.validFrom>asOf)return false;
  if(s.validTo&&s.validTo<asOf)return false;
  return true;
 }
 function search(sources,query,asOf,limit=5){
  return sources.filter(s=>validateSource(s,asOf)).flatMap(s=>String(s.text).split(/\n+/).map((quote,i)=>({sourceId:s.id,version:s.version,locator:`L${i+1}`,quote:clean(quote),score:score(query,quote)}))).filter(x=>x.quote&&x.score>0).sort((a,b)=>b.score-a.score).slice(0,limit);
 }
 function verify(c,sources,asOf){
  const s=sources.find(x=>x.id===c.sourceId&&x.version===c.version);
  if(!validateSource(s,asOf))return {ok:false,reason:"Nguồn chưa duyệt, sai phiên bản hoặc không có hiệu lực"};
  const m=/^L([1-9]\d*)$/.exec(c.locator||"");
  if(!m||!clean(c.quote)||!clean(String(s.text).split(/\n+/)[Number(m[1])-1]).includes(clean(c.quote)))return {ok:false,reason:"Trích dẫn không khớp đoạn nguồn"};
  if(c.documentNumber&&clean(c.documentNumber)!==clean(s.documentNumber))return {ok:false,reason:"Số hiệu không khớp nguồn"};
  return {ok:true,reason:"Khớp đoạn nguồn; cần xác nhận ý nghĩa và khả năng áp dụng"};
 }
 function learn(record,existing=[]){
  if(!record.approved||!clean(record.reviewer)||!clean(record.kind)||!clean(record.after)||!clean(record.before)||!record.consent)throw Error("Cần bản đã duyệt, người duyệt và đồng ý lưu");
  if(!kinds.some(k=>k[0]===record.kind))throw Error("Loại văn bản không hợp lệ");
  if(existing.some(r=>r.id===record.id))throw Error("Mã bản ghi trùng");
  if(!clean(record.id)||!clean(record.rule))throw Error("Cần mã và quy tắc đã xác nhận");
  return [...existing,{...record,status:"approved"}];
 }
 function examples(records,kind,query){return records.filter(r=>r.status==="approved"&&r.kind===kind).map(r=>({...r,score:score(query,r.rule+" "+r.after)})).sort((a,b)=>b.score-a.score).slice(0,3)}
 function regen(previous,current){
  const signature=x=>JSON.stringify([x.version,x.status,x.text,x.reviewed,x.validFrom,x.validTo,x.documentNumber]);
  const a=new Map(previous.map(x=>[x.id,signature(x)])),b=new Map(current.map(x=>[x.id,signature(x)]));
  return [...new Set([...a.keys(),...b.keys()])].filter(k=>a.get(k)!==b.get(k));
 }
 function suggestRecipients(org,relation){return Array.isArray(org?.recipients?.[relation])?org.recipients[relation].filter(x=>typeof x==="string"&&clean(x)):[]}
 function fill(template,fields){return String(template).replace(/\{\{([a-zA-Z0-9_]+)\}\}/g,(_,k)=>missing(fields[k])?`[CẦN BỔ SUNG: ${k}]`:String(fields[k]))}
 function aggregate(rows,key,metric){const groups=new Map();for(const r of rows){const k=clean(r[key]);const raw=r[metric];if(!k||raw===null||raw===undefined||clean(raw)===""||!Number.isFinite(Number(raw)))throw Error("Dữ liệu tổng hợp không hợp lệ");const g=groups.get(k)||{group:k,count:0,total:0};g.count++;g.total+=Number(raw);groups.set(k,g)}return [...groups.values()]}
 function validateDraft(d,sources,asOf){
  const errors=[];
  for(const k of ["issuer","recipient","subject","kind","body","signer","number","date"])if(missing(d[k]))errors.push(`Thiếu ${k}`);
  if(!kinds.some(k=>k[0]===d.kind))errors.push("Loại văn bản chưa xác nhận");
  if(!["superior","peer","subordinate"].includes(d.relation))errors.push("Quan hệ hành chính chưa xác nhận");
  if(replies.has(d.kind)&&missing(d.incomingNumber))errors.push("Thiếu số văn bản đến");
  if(replies.has(d.kind)&&!missing(d.incomingNumber)&&!clean(d.body).includes(clean(d.incomingNumber)))errors.push("Chưa viện dẫn văn bản đến");
  if((d.tasks||[]).some(t=>t.status!=="confirmed"||missing(t.answer)))errors.push("Còn yêu cầu chưa được xử lý hoặc xác nhận");
  if((d.citations||[]).some(c=>!verify(c,sources,asOf).ok))errors.push("Có căn cứ chưa xác minh");
  if((d.citations||[]).some(c=>!c.applicabilityReviewed))errors.push("Chưa xác nhận khả năng áp dụng căn cứ");
  const refs=[...String(d.body||"").matchAll(numberPattern)].map(m=>m[0]);
  const allowed=new Set([d.number,d.incomingNumber,...(d.citations||[]).map(c=>c.documentNumber)].map(clean));
  if(refs.some(r=>!allowed.has(r)))errors.push("Có số hiệu văn bản chưa được đối chiếu");
  if(/\[CẦN BỔ SUNG[^\]]*\]/u.test(d.body||""))errors.push("Còn trường thông tin thiếu");
  return {ok:!errors.length,errors};
 }
 function draft(input){
  const heading=kinds.find(k=>k[0]===input.kind)?.[1]||"[CẦN BỔ SUNG: loại văn bản]";
  const ref=clean(input.incomingNumber)?`Thực hiện nội dung tại văn bản số ${clean(input.incomingNumber)}, `:replies.has(input.kind)?"[CẦN BỔ SUNG: căn cứ văn bản đến] ":"";
  const sections=(input.tasks||[]).map((t,i)=>`${i+1}. ${t.quote}\n${clean(t.answer)||"[CẦN BỔ SUNG: kết quả hoặc ý kiến trả lời]"}`).join("\n\n");
  return `${heading.toUpperCase()}\n${clean(input.subject)||"[CẦN BỔ SUNG: trích yếu]"}\n\n${ref}${clean(input.issuer)||"[CẦN BỔ SUNG: cơ quan]"} dự thảo nội dung như sau:\n\n${sections||"[CẦN BỔ SUNG: nội dung đã xác minh]"}\n\n[CẦN BỔ SUNG: kết luận hoặc kiến nghị nếu phù hợp]`;
 }
 return {letterKinds,kinds,clean,classify,extractTasks,validateSource,search,verify,learn,examples,regen,suggestRecipients,fill,aggregate,validateDraft,draft};
})();
if(typeof module!=="undefined")module.exports=DocCore;

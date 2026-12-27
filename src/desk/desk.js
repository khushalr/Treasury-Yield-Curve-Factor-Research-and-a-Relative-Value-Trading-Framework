"use strict";
const $=id=>document.getElementById(id), db=JSON.parse($("data").textContent);
const keys=[1,2,3,5,7,10,20,30], labels=["6M",...keys.map(t=>t+"Y")];
const views=["Yield curve","Bond pricing","Scenarios","Relative value","Credit lab"];
const state={tab:0,lag:21,metric:"par",source:"cmt",day:"",note:"91282CJJ1",face:10000,shock:25,demo:false,mode:"z",z:150,price:95,hazard:2,recovery:40,coupon:5,maturity:"2031-01-15",filter:"all"};
let csv=[],data,idx,now;
const fmt=(v,n=2)=>v.toLocaleString("en-US",{minimumFractionDigits:n,maximumFractionDigits:n});
const usd=v=>(v<0?"−":"")+"$"+fmt(Math.abs(v));
const pct=v=>fmt(v)+"%";
const dateLabel=s=>new Date(s+"T00:00:00Z").toLocaleDateString("en-US",{month:"short",day:"numeric",year:"numeric",timeZone:"UTC"});
const esc=s=>String(s).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
const opts=(entries,selected)=>entries.map(([v,t])=>`<option value="${esc(v)}" ${String(v)===String(selected)?"selected":""}>${esc(t)}</option>`).join("");
const field=(id,name,type,value,extra="")=>`<label>${name}<input id="${id}" type="${type}" value="${esc(value)}" ${extra}></label>`;
const select=(id,name,entries,selected)=>`<label>${name}<select id="${id}">${opts(entries,selected)}</select></label>`;
const panel=(name,body,badge="")=>`<article><div class="row"><h2>${name}</h2>${badge}</div>${body}</article>`;
const table=(head,rows,id="")=>`<div class="scroll"><table id="${id}"><thead><tr>${head.map(x=>`<th>${x}</th>`).join("")}</tr></thead><tbody>${rows.map(r=>`<tr>${r.map(x=>`<td>${x}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
const tag=t=>`<span class="pill">${t}</span>`;
const card=(name,value,foot,spark="")=>`<div class="card"><div class="name">${name}</div><div class="value">${value}</div><small>${foot}</small>${spark}</div>`;
const delta=v=>`<span class="delta ${v>.005?"positive":v<-.005?"negative":""}">${v>.005?"+":""}${fmt(Math.abs(v)<.005?0:v,Math.abs(v-Math.round(v))<.005?0:1)} bp</span>`;
function setDate(day){
  data=db[state.source]; const choices=data.slice(-252).reverse();
  now=choices.find(r=>r.day===day)||choices[0];idx=data.indexOf(now);state.day=now.day;
  $("date").innerHTML=opts(choices.map(r=>[r.day,dateLabel(r.day)]),now.day);
}
function spark(values){
  const m=Math.min(...values),range=Math.max(...values)-m||1;
  return `<svg class="spark" viewBox="0 0 110 46"><polyline fill="none" stroke="#4679ef" stroke-linejoin="round" stroke-width="1.8" points="${values.map((v,i)=>`${i*108/(values.length-1)+1},${41-(v-m)*36/range}`).join(" ")}"/></svg>`;
}
function chart(){
  const box=$("chart");if(!box)return;
  const w=box.clientWidth,h=w<460?245:306,x=i=>44+(w-62)*i/8;
  const a=now[state.metric],b=data[idx-state.lag][state.metric];
  const top=Math.ceil(Math.max(...a,...b)*10+.4)/10,bottom=Math.floor(Math.min(...a,...b)*10-.4)/10;
  const y=v=>14+(h-49)*(top-v)/(top-bottom);
  const points=r=>r.map((v,i)=>`${x(i)},${y(v)}`).join(" ");
  let g=`<defs><linearGradient id="shade" x2="0" y2="1"><stop stop-color="#3065f6" stop-opacity=".15"/><stop offset="1" stop-color="#3065f6" stop-opacity=".01"/></linearGradient></defs>`;
  for(let j=0;j<=5;j++){
    const v=bottom+(top-bottom)*j/5;
    g+=`<path d="M44 ${y(v)}H${w-12}" stroke="#e5eaf2" stroke-dasharray="3 4"/><text x="34" y="${y(v)+4}" text-anchor="end">${fmt(v)}</text>`;
  }
  g+=`<polygon points="${x(0)},${h-35} ${points(a)} ${x(8)},${h-35}" fill="url(#shade)"/>
  <polyline points="${points(b)}" fill="none" stroke="#e1943c" stroke-width="2" stroke-dasharray="6 5"/>
  <polyline points="${points(a)}" fill="none" stroke="#2456ed" stroke-width="2.8" stroke-linejoin="round"/>`;
  labels.forEach((k,i)=>{g+=`<text x="${x(i)}" y="${h-9}" text-anchor="middle">${k}</text><circle cx="${x(i)}" cy="${y(a[i])}" r="4.2" fill="#2456ed" stroke="white" stroke-width="1.8"/>`});
  box.innerHTML=`<svg role="img" aria-label="Yields in percent by tenor. Values in the adjacent table." viewBox="0 0 ${w} ${h}">${g}<line id="guide" y1="8" y2="${h-35}" stroke="#8497b3" visibility="hidden"/></svg><div class="tip" hidden></div>`;
  const tip=box.lastChild;
  box.onpointermove=box.onpointerdown=e=>{
    const i=Math.min(8,Math.max(0,Math.round((e.clientX-box.getBoundingClientRect().left-44)*8/(w-62))));
    $("guide").setAttribute("x1",x(i));$("guide").setAttribute("x2",x(i));$("guide").setAttribute("visibility","visible");
    tip.hidden=false;tip.innerHTML=`<b>${labels[i]} &nbsp; ${fmt(a[i],3)}%</b><br>Prior &nbsp; ${fmt(b[i],3)}%<br>Move &nbsp; ${fmt((a[i]-b[i])*100,1)} bp`;
    tip.style.left=Math.max(0,Math.min(w-tip.offsetWidth,x(i)+(i>4?-tip.offsetWidth-12:12)))+"px";
    tip.style.top=Math.max(0,y(a[i])-98)+"px";
  };
  box.onpointerleave=()=>{tip.hidden=true;$("guide").setAttribute("visibility","hidden")};
}
function overview(){
  const m=state.source==="fed"?"zero":state.metric;state.metric=m;
  const a=now[m],b=data[idx-state.lag][m],prev=data[idx-1][m];
  const cards=[["2-year yield",2],["10-year yield",6],["30-year yield",8],["2s10s spread",-1]].map(([name,k])=>{
    const f=r=>k<0?r[6]-r[2]:r[k];
    const digits=m==="par"?0:1;
    return card(name,k<0?fmt(f(a)*100,digits)+"<i>bp</i>":fmt(f(a))+"<i>%</i>",delta((f(a)-f(prev))*100)+" vs prior session",spark(data.slice(idx-29,idx+1).map(r=>f(r[m]))));
  }).join("");
  const seg=state.source==="cmt"?`<div class="seg">${["par","zero"].map(k=>`<button data-mode="${k}" class="${m===k?"on":""}">${k==="par"?"Par yields":"Zero rates"}</button>`).join("")}</div>`:tag("GSW zero rates");
  const legend=`<div class="legend"><span>${dateLabel(now.day)}</span><span>${dateLabel(data[idx-state.lag].day)}</span><select id="lag" aria-label="Compare with">${opts([[1,"1 session ago"],[5,"5 sessions ago"],[21,"21 sessions ago"],[63,"63 sessions ago"],[252,"252 sessions ago"]],state.lag)}</select></div>`;
  csv=[["Tenor",now.day+" (%)",data[idx-state.lag].day+" (%)","Move (bp)"],...labels.map((k,i)=>[k,a[i],b[i],(a[i]-b[i])*100])];
  return `<div class="cards">${cards}</div><div class="columns">`+
    panel("Term structure",legend+`<div id="chart" class="chart"></div>`,seg)+
    panel("Tenor breakdown",table(["Term","Yield","Prior","Move"],labels.map((k,i)=>[k,pct(a[i]),pct(b[i]),delta(100*(a[i]-b[i]))]),"rates"),tag(state.lag+(state.lag===1?" session":" sessions")))+
    `</div><div class="columns">`+panel("Curve spreads",table(["Spread","Current","1 day","5 days","21 days"],[["10Y − 2Y",6,2],["30Y − 5Y",8,4],["10Y − 6M",6,0],["7Y fly",5,4]].map(([n,j,k])=>{
      const s=r=>100*(j===5 ? 2*r[5]-r[4]-r[6] : r[j]-r[k]);return [n,fmt(s(a),1)+" bp",...[1,5,21].map(l=>delta(s(a)-s(data[idx-l][m])))];
    })))+factorCard()+`</div>`;
}
function factorCard(){
  const p=now.pca;
  if(!p)return panel("Principal components","Insufficient independent factors.");
  return panel("Principal components",`<div class="caption">Variance of prior daily zero-rate changes</div><div class="strip">${p.shares.map(v=>`<i style="width:${100*v}%"></i>`).join("")}</div><div class="factor">${p.shares.map((v,i)=>`<div><small>PC${i+1}</small><strong>${fmt(v*100,1)}%</strong></div>`).join("")}</div>`,tag("252 days"));
}
const ms=86400000;
function zero(t){
  if(now.log){
    if(t<=.5)return -2*now.log[0];
    if(t>=30)return -now.log[59]/30;
    const i=Math.floor(t*2),w=t*2-i;
    return -(now.log[i-1]*(1-w)+now.log[i]*w)/t;
  }
  const [a,b,c,d,t1,t2]=now.params,x=t/t1,y=t/t2,l=u=>-Math.expm1(-u)/u;
  return (a+b*l(x)+c*(l(x)-Math.exp(-x))+d*(l(y)-Math.exp(-y)))/100;
}
function flows(maturity,coupon,corp=false){
  const end=new Date(maturity),today=new Date(now.day);
  if(!(end>today&&(end-today)/ms/365.25<=30.01))throw Error("Choose a maturity after the observation, within 30 years.");
  let dates=[],d;
  for(let k=0;k<64;k++){
    const month=end.getUTCMonth()-k*6,yr=end.getUTCFullYear();
    d=new Date(Date.UTC(yr,month,Math.min(end.getUTCDate(),new Date(Date.UTC(yr,month+1,0)).getUTCDate())));
    if(d<=today)break;
    dates.unshift(d);
  }
  const first=(dates[0]-today)/(dates[0]-d);
  const dc=v=>v.getUTCFullYear()*360+v.getUTCMonth()*30+Math.min(30,v.getUTCDate());
  const accrued=corp?coupon*(dc(today)-dc(d))/360:coupon*(1-first)/2;
  const cf=dates.map((date,i)=>{
    const t=(date-today)/ms/365.25,cash=coupon/2+(i===dates.length-1?100:0),df=Math.exp(-zero(t)*t);
    return {t,cash,df,pv:cash*df,day:date.toISOString().slice(0,10),period:first+i};
  });
  const sum=f=>cf.reduce((v,c)=>v+f(c),0);
  const value=bp=>sum(c=>c.pv*Math.exp(-c.t*bp/10000));
  return {cf,accrued,sum,value,dirty:value(0)};
}
function solve(f,target,lo,hi){
  if(target>f(lo)||target<f(hi))throw Error("Price outside the supported range.");
  for(let i=0;i<80;i++){const mid=(lo+hi)/2;if(f(mid)>target)lo=mid;else hi=mid}
  return (lo+hi)/2;
}
function interp(v,t){
  if(t<=1)return v[0];
  for(let i=1;i<keys.length;i++)if(t<=keys[i])return v[i-1]+(v[i]-v[i-1])*(t-keys[i-1])/(keys[i]-keys[i-1]);
  return v.at(-1);
}
function analytics(){
  const [,m,c]=db.notes[state.note],b=flows(m,c),{sum,dirty,value,accrued}=b;
  const price=y=>sum(x=>x.cash/(1+y/200)**x.period),ytm=solve(price,dirty,-199,150);
  const mod=sum(x=>x.period/2*x.cash/(1+ytm/200)**x.period)/dirty/(1+ytm/200);
  const repr=v=>sum(x=>x.pv*Math.exp(-x.t*interp(v,x.t)/10000));
  const kr=keys.map(k=>{const v=keys.map(t=>+(k===t));return (repr(v.map(x=>-x))-repr(v))*5000/dirty});
  return {...b,ytm,mod,kr,repr,clean:dirty-accrued,dv01:(value(-1)-value(1))/2,conv:(value(-1)+value(1)-2*dirty)*1e8/dirty};
}
const dollars=v=>usd(v*state.face/100);
function pricing(b){
  const {kr,dirty,clean,accrued,mod,ytm,conv,dv01}=b;
  const cards=card("Clean price",fmt(clean,4),"Per $100 face")+card("Settlement value",dollars(dirty),dollars(accrued)+" accrued")+card("Yield to maturity",fmt(ytm,3)+"%","Semiannual yield")+card("Curve DV01",dollars(dv01),"Parallel move of 1 bp");
  const bars=kr.map((k,i)=>`<div class="bar"><span>${keys[i]}Y</span><div><i style="width:${100*k/Math.max(...kr)}%"></i></div><b>${fmt(k,4)}</b></div>`).join("");
  csv=[["Payment","Years","Cash flow USD","Discount factor","Present value USD"],...b.cf.map(f=>[f.day,f.t,f.cash*state.face/100,f.df,f.pv*state.face/100])];
  return `<div class="cards">${cards}</div><div class="columns">`+panel("Key rate duration",`<div class="bars">${bars}</div>`,tag("Years"))+
  panel("Risk profile",table(["Measure","Value"],[["Macaulay duration",fmt(mod*(1+ytm/200),3)+" yr"],["Modified duration",fmt(mod,3)+" yr"],["Effective duration",fmt(dv01*10000/dirty,3)+" yr"],["Convexity",fmt(conv,2)+" yr²"],["Clean value",dollars(clean)],["Accrued interest",dollars(accrued)]])+`<p class="caption">Model values use same-day settlement and approximate ACT/ACT accrual.</p>`)+
  `</div>`+panel("Cash flows",table(csv[0],b.cf.map(c=>[dateLabel(c.day),fmt(c.t,3),dollars(c.cash),fmt(c.df,6),dollars(c.pv)])),tag(b.cf.length+" payments"));
}
function scenario(b){
  const s=state.shock,level=keys.map(()=>s),slope=keys.map(k=>s*(k-7)/(k<=7?6:23));
  const pairs=[["Parallel up","Parallel down",level],["Steepener","Flattener",slope]];
  (now.pca?.moves||[]).forEach((v,i)=>pairs.push([`PC${i+1} +1σ`,`PC${i+1} −1σ`,v]));
  const rows=pairs.flatMap(([p,n,v])=>[[p,v],[n,v.map(x=>-x)]]).map(([label,v])=>{
    const dirty=b.repr(v);return [label,(dirty-b.dirty)*state.face/100,dirty-b.accrued,...v];
  });
  csv=[["Scenario","Change USD","Clean per 100",...keys.map(k=>k+"Y bp")],...rows];
  const limit=Math.max(...rows.map(r=>Math.abs(r[1])))||1;
  const bars=rows.map(([name,v])=>`<div class="bar" style="grid-template-columns:92px 1fr minmax(85px,auto)"><span>${name}</span><div style="background:linear-gradient(90deg,#f2f5fa 49.8%,#bdc9d9 50%,#f2f5fa 50.2%)"><i style="margin-left:${50+Math.min(v,0)*50/limit}%;width:${Math.abs(v)*50/limit}%;background:${v<0?"var(--red)":"var(--green)"}"></i></div><b>${usd(v)}</b></div>`).join("");
  return `<div class="columns">`+panel("Change in value",`<div class="bars">${bars}</div>`,tag("USD"))+`<div>`+factorCard()+`<p class="caption">The shift size controls the four deterministic shocks. Each twist pivots at seven years. PC shocks use one sample standard deviation from the 252 changes before the observation. All scenarios reprice the same cash flows.</p></div></div>`+panel("Shock details",table(csv[0],rows.map(([n,v,c,...moves])=>[n,usd(v),fmt(c,4),...moves.map(x=>fmt(x,2))])));
}
function credit(){
  const b=flows(state.maturity,state.coupon,true);
  const z=state.mode==="price"?solve(b.value,state.price+b.accrued,-10000,10000):state.z;
  const hazard=state.mode==="hazard",surv=t=>Math.exp(-state.hazard*t/100);
  let prior=1;
  const rows=b.cf.map(c=>{
    const s=surv(c.t),pv=hazard?c.pv*s+c.df*state.recovery*(prior-s):c.pv*Math.exp(-z*c.t/10000);
    prior=s;return [c.day,c.cash*state.face/100,c.pv*state.face/100,pv*state.face/100];
  });
  const dirty=rows.reduce((v,r)=>v+r[3],0)*100/state.face;
  csv=[["Payment","Promised USD","Treasury PV USD","Credit PV USD"],...rows];
  const cards=card("Clean price",fmt(dirty-b.accrued,4),"Per $100 face")+card("Dirty value",dollars(dirty),dollars(b.accrued)+" accrued")+
  card(hazard?"Default probability":"Z-spread",hazard?pct(100*(1-prior)):fmt(z,2)+" bp",hazard?"Modelled to maturity":"Continuous spread")+
  card(hazard?"Recovery assumption":"Spread DV01",hazard?pct(state.recovery):dollars((b.value(z-1)-b.value(z+1))/2),hazard?"Of principal":"Per basis point");
  return `<div class="cards">${cards}</div>`+panel("Corporate cash flows",`<p class="caption">Hypothetical USD bullet with regular semiannual coupons and 30E/360 accrual. ${hazard?"Flat hazard with recovery of par at the next coupon date.":"Constant spread added to each continuous zero rate."} Treasury clean benchmark ${fmt(b.dirty-b.accrued,4)}.</p>`+table(csv[0],rows.map(([d,...r])=>[dateLabel(d),...r.map(usd)])),tag("Illustrative"));
}
function parseQuotes(text){
  // RFC-style escaped quotes. Multiline fields are intentionally unsupported.
  const lines=text.replace(/^\uFEFF/,"").trim().split(/\r?\n/);
  const split=line=>{
    const fields=[];let part="",quoted=false;
    for(let i=0;i<line.length;i++){
      const x=line[i];
      if(x==='"'&&quoted&&line[i+1]==='"'){part+='"';i++}
      else if(x==='"')quoted=!quoted;
      else if(x===","&&!quoted){fields.push(part.trim());part=""}
      else part+=x;
    }
    if(quoted)throw Error("Unclosed CSV quote.");
    return fields.concat(part.trim());
  };
  const cols=split(lines.shift());
  if(!["as_of","cusip","bid_clean","ask_clean","source"].every(k=>cols.includes(k))||new Set(cols).size!==cols.length)
    throw Error("Missing or duplicate quote columns.");
  if(!lines.length)throw Error("No quotes supplied.");
  const seen=new Set();
  return lines.map(line=>{
    const values=split(line);
    if(values.length!==cols.length)throw Error("Malformed quote row.");
    const row=Object.fromEntries(cols.map((k,i)=>[k,values[i]]));
    const id=row.cusip.toUpperCase(),n=db.notes[id],bid=Number(row.bid_clean),ask=Number(row.ask_clean);
    if(row.as_of!==now.day)throw Error("Every quote must be dated "+now.day+".");
    if(!/^[A-Z0-9]{9}$/.test(id)||!n||n[0]>now.day||n[1]<=now.day||seen.has(id))throw Error("Duplicate or unavailable CUSIP.");
    seen.add(id);
    if(!(bid>0&&ask>=bid&&Number.isFinite(ask))||!row.source||/^(unknown|none|synthetic)$/i.test(row.source))throw Error("Invalid bid, ask or source.");
    const b=flows(n[1],n[2]),mid=(bid+ask)/2,price=y=>b.sum(c=>c.cash/(1+y/200)**c.period);
    const y=solve(price,mid+b.accrued,-199,150),dv=(price(y-.01)-price(y+.01))/2;
    const clean=b.dirty-b.accrued,gap=clean-Math.min(ask,Math.max(bid,clean));
    return {cusip:id,maturity:n[1],bid_clean:bid,ask_clean:ask,model_clean:clean,residual_bp_dv01:(clean-mid)/dv,
      outside_spread_bp_dv01:gap/dv,relative_to_model:gap>0?"cheap":gap<0?"rich":"inside spread",source:row.source};
  }).sort((a,b)=>Math.abs(b.residual_bp_dv01)-Math.abs(a.residual_bp_dv01)||a.cusip.localeCompare(b.cusip));
}
let imported=null;
document.addEventListener("change",async e=>{
  if(e.target.id!=="file")return;
  const file=e.target.files[0];if(!file)return;
  const day=now.day,source=state.source;
  try{
    if(file.size>2000000)throw Error("Maximum file size is 2 MB.");
    const text=await file.text();
    if(day!==now.day||source!==state.source||state.tab!==3)return;
    imported={day,source,rows:parseQuotes(text)};
    state.demo=false;state.filter="all";render();
  }catch(error){if($("fileError"))$("fileError").textContent=error.message}
});
function relative(){
  const available=state.source==="cmt"&&now.day===db.meta.dates.cmt&&db.quotes.length;
  const rows=state.demo?(db.demo||[]):imported?.day===now.day&&imported.source===state.source?imported.rows:available?db.quotes:[];
  const btn=db.demo?`<button id="demo">${state.demo?"Return to snapshot":"View practice scan"}</button>`:"";
  const tip=state.demo?`<div class="notice">Practice only · Invented CUSIPs and quotes valued on the October 23, 2026 Treasury curve. Independent of the observation above.</div>`:"";
  if(!rows.length)return panel("Relative value scanner",`<p style="margin:16px 0">No matching quotes for this observation.</p><p class="caption">${db.quotes.length?"Select the latest US Treasury date to see your quote file.":"Import a clean bid/ask CSV for "+dateLabel(now.day)+". The scanner requires exact dates and known CUSIPs."}</p><p class="caption">CSV fields &nbsp; as_of, cusip, bid_clean, ask_clean, source</p>`,btn);
  const shown=rows.filter(r=>state.filter==="all"||state.filter===r.relative_to_model);
  const h=["CUSIP","Maturity","Bid","Ask","Model","Gap (bp)","Outside (bp)","Relative value","Source"];
  csv=[h,...shown.map(r=>[r.cusip,r.maturity,r.bid_clean,r.ask_clean,r.model_clean,r.residual_bp_dv01,r.outside_spread_bp_dv01,r.relative_to_model,r.source])];
  return tip+panel("Relative value scanner",`<div class="row" style="margin-top:12px">${select("filter","Show",["all","cheap","rich","inside spread"].map(v=>[v,v]),state.filter)}<small>${shown.length} securities</small></div>`+table(h,shown.map(r=>[esc(r.cusip),r.maturity,fmt(r.bid_clean,3),fmt(r.ask_clean,3),fmt(r.model_clean,3),delta(r.residual_bp_dv01),delta(r.outside_spread_bp_dv01),r.relative_to_model,esc(r.source)]))+`<p class="caption">Ranked by absolute model minus midpoint, divided by DV01. Outside measures the residual beyond bid or ask. Liquidity and financing can explain differences.</p>`,btn);
}
function draw(){
  csv=[];
  try{
    const invalid=[...$("controls").querySelectorAll("input")].some(el=>el.type!=="file"&&(!el.checkValidity()||!el.value));
    if(invalid)throw Error("Check the highlighted input and enter a value within its allowed range.");
    $("output").innerHTML=[overview,()=>pricing(analytics()),()=>scenario(analytics()),relative,credit][state.tab]();
    if(!state.tab)chart();
  }catch(e){$("output").innerHTML=`<div class="notice" role="alert">${esc(e.message)}</div>`}
  $("export").disabled=csv.length===0;
}
function render(){
  $("title").textContent=["Treasury yield curve","Treasury pricing","Scenario analysis","Relative value","Corporate credit"][state.tab];
  $("tabs").innerHTML=views.map((v,i)=>`<button data-view="${i}" class="${i===state.tab?"on":""}" aria-pressed="${i===state.tab}" aria-label="${v}"><span>${v}</span><span>${["Curve","Bonds","Shocks","Value","Credit"][i]}</span></button>`).join("");
  let html="";
  const numeric=(k,n,min,max)=>field(k,n,"number",state[k],`min="${min}" max="${max}" step="any" required`);
  const face=numeric("face","Face value (USD)",.01,1e12);
  if([1,2].includes(state.tab)){
    const menu=Object.entries(db.notes).filter(([,v])=>v[0]<=now.day&&v[1]>now.day).sort((a,b)=>a[1][1].localeCompare(b[1][1])).map(([k,v])=>[k,`${k}   ·   ${v[2]}%   ·   ${dateLabel(v[1])}`]);
    if(!menu.some(([k])=>k===state.note))state.note=menu[0]?.[0];
    html=select("note","Treasury note · "+menu.length+" available",menu,state.note)+face;
    if(state.tab===2)html+=field("shock",`<span>Shift size &nbsp; <b id="size">${state.shock} bp</b></span>`,"range",state.shock,'min="1" max="200" step="1"');
  }
  if(state.tab===3){
    html='<label>Import quotes for '+dateLabel(now.day)+'<input type="file" id="file" accept=".csv,text/csv" style="width:min(270px,72vw)"></label><small>Processed locally. Reload to clear.</small><span class="negative" role="alert" id="fileError"></span>';
    if(imported?.day===now.day&&imported.source===state.source)html+='<button id="clear">Clear imported quotes</button>';
  }
  if(state.tab===4){
    html=select("mode","Pricing method",[["z","Price from Z-spread"],["price","Solve Z-spread"],["hazard","Flat hazard"]],state.mode)+
      field("maturity","Maturity","date",state.maturity,"required")+numeric("coupon","Coupon (%)",0,99)+face+
      (state.mode==="z"?numeric("z","Z-spread (bp)",-10000,10000):state.mode==="price"?numeric("price","Clean per $100",.01,500):numeric("hazard","Hazard (% / yr)",0,1000)+numeric("recovery","Recovery (%)",0,100));
  }
  $("controls").innerHTML=html?`<div class="settings filters">${html}</div>`:"";
  draw();
}
document.addEventListener("click",e=>{
  const b=e.target.closest("button");if(!b)return;
  if(b.dataset.view!==undefined){state.tab=+b.dataset.view;state.demo=false;render()}
  if(b.dataset.mode){state.metric=b.dataset.mode;draw()}
  if(b.id==="clear"){imported=null;state.filter="all";render()}
  if(b.id==="demo"){state.demo=!state.demo;state.filter="all";draw()}
  if(b.id==="export"){
    const encode=v=>'"'+(typeof v==="string"&&/^[\s=+@-]/.test(v)?"'":"")+String(v).replaceAll('"','""')+'"';
    const url=URL.createObjectURL(new Blob([csv.map(r=>r.map(encode).join(",")).join("\r\n")],{type:"text/csv"}));
    const a=document.createElement("a");a.href=url;a.download=`Tenor-${views[state.tab].replaceAll(" ","-")}-${state.demo?"practice-2026-10-23":state.source+"-"+now.day}.csv`;a.click();setTimeout(()=>URL.revokeObjectURL(url),2000);
  }
});
document.addEventListener("change",e=>{
  const {id,value}=e.target;
  if(e.target.tagName!=="SELECT")return;
  if(id==="source"||id==="date"){
    state.demo=false;
    if(id==="source"){state.source=value;state.metric=value==="fed"?"zero":"par";setDate("")}
    else setDate(value);
    render();
  }else{
    state[id]=id==="lag"?Number(value):value;
    if(id==="mode")render();else draw();
  }
});
$("controls").oninput=e=>{
  const {id,value,type}=e.target;
  if(e.target.tagName!=="INPUT"||type==="file")return;
  state[id]=type==="date"?value:Number(value);
  if(id==="shock")$("size").textContent=value+" bp";
  draw();
};
window.addEventListener("resize",()=>{if(!state.tab)chart()});
const meta=db.meta;
$("sources").innerHTML=`<p><b>Daily Treasury</b> · ${meta.dates.cmt} · <a href="https://home.treasury.gov/treasury-daily-interest-rate-xml-feed">Official par rates</a>. Semiannual bootstrap with linearly interpolated par coupons, log-linear discounts and a flat zero below six months. The chart spaces tenors equally. The simple 7Y fly equals twice the 7Y rate minus the 5Y and 10Y rates, in bp. It has no PCA hedge.</p><p><b>Fed GSW</b> · ${meta.dates.fed} · <a href="https://www.federalreserve.gov/data/nominal-yield-curve.htm">Fitted off-the-run zero curve</a>. Observations can be revised and are generally released weekly. These dates do not establish publication time.</p><p><b>TreasuryDirect</b> · Last issue ${meta.dates.notes} · ${meta.active_notes} active notes at the daily snapshot. Regular semiannual cash flows, same-day settlement and ACT/365.25 discount times. Pricing and PCA always use zero rates. Model estimates only. No broker connection.</p><p>Daily changes compare adjacent available observations. Sparklines cover 30 observations. The chart and tenor table use the comparison interval shown. Export saves the current table. This portable file stays fixed until you rebuild and reopen it.</p>`;
$("vintage").textContent="Snapshot built from data retrieved "+new Date(meta.retrieved_utc).toLocaleString("en-US",{timeZone:"America/New_York",dateStyle:"medium",timeStyle:"short"})+" ET";
setDate("");render();

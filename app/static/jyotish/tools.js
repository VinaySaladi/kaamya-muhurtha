// Kundli, Matching and Pandit check tabs. Charts come from the server (POST /v1/jyotish/chart and /match); nothing is stored.
(function(){
window.KJ={};
document.querySelectorAll(".brand img").forEach(i=>{const gone=()=>i.remove();if(i.complete&&!i.naturalWidth)gone();else i.addEventListener("error",gone)});
const $=i=>document.getElementById(i),TZ="Asia/Kolkata",esc=s=>String(s??"").replace(/[&<>"']/g,c=>"&#"+c.charCodeAt(0)+";");
const GRAHAS=["Sun","Moon","Mars","Mercury","Jupiter","Venus","Saturn","Rahu","Ketu"];
const GN={en:GRAHAS,te:["సూర్యుడు","చంద్రుడు","కుజుడు","బుధుడు","గురుడు","శుక్రుడు","శని","రాహువు","కేతువు"],hi:["सूर्य","चंद्र","मंगल","बुध","गुरु","शुक्र","शनि","राहु","केतु"],mr:["सूर्य","चंद्र","मंगळ","बुध","गुरू","शुक्र","शनी","राहू","केतू"]};
const AB={en:["Su","Mo","Ma","Me","Ju","Ve","Sa","Ra","Ke"],te:["సూ","చం","కు","బు","గు","శు","శ","రా","కే"],hi:["सू","चं","मं","बु","गु","शु","श","रा","के"],mr:["सू","चं","मं","बु","गु","शु","श","रा","के"]},LG={en:"Lagna",te:"లగ్నం",hi:"लग्न",mr:"लग्न"};
let L=null;
const flds=(p,d)=>`<label>Name<input id="${p}n" value="${d[0]}" maxlength="60"></label><label>Date of birth<input id="${p}d" type="date" min="1900-01-01" max="2099-12-31" value="${d[1]}"></label><label>Time of birth<input id="${p}t" type="time" value="${d[2]}"></label><label>Birth city<input id="${p}c" list="cities" value="${d[3]}"></label>`;
$("fk").innerHTML=flds("k",["Sample person","1994-01-05","22:10","Hyderabad"])+`<label>Names in<select id="lang"><option value="en">English<option value="te">Telugu<option value="hi">Hindi<option value="mr">Marathi</select></label><label>Chart style<select id="sty"><option value="s">South Indian<option value="n">North Indian</select></label>`;
$("fg").innerHTML=flds("g",["Sample groom","1994-01-05","22:10","Hyderabad"]);$("fb").innerHTML=flds("b",["Sample bride","1998-03-14","09:20","Mumbai"]);
const date=t=>new Date(t).toLocaleDateString("en-IN",{day:"numeric",month:"short",year:"numeric",timeZone:TZ}),yr=t=>new Date(t).toLocaleDateString("en-IN",{month:"short",year:"numeric",timeZone:TZ});
const deg=d=>{const m=Math.floor(d*60);return Math.floor(m/60)+"° "+String(m%60).padStart(2,"0")+"′"};
const person=p=>({name:$(p+"n").value,dob:$(p+"d").value,tob:$(p+"t").value,city:$(p+"c").value});
const SP=[[0,1],[0,2],[0,3],[1,3],[2,3],[3,3],[3,2],[3,1],[3,0],[2,0],[1,0],[0,0]];// row,col for Mesha..Meena
const NP=[[200,90],[100,42],[42,100],[100,200],[42,300],[100,358],[200,310],[300,358],[358,300],[300,200],[358,100],[300,42]];
function draw(el,lag,pos,l){const by=Array.from({length:12},()=>[]);GRAHAS.forEach((g,i)=>by[pos(g)].push(AB[l][i]));
 const items=(a,x,y,n)=>{let o="";for(let i=0;i<a.length;i+=n)o+=`<text x="${x}" y="${y+i/n*19}" text-anchor="middle" font-size="16">${a.slice(i,i+n).join(" ")}</text>`;return o};let h="";
 if($("sty").value==="s"){SP.forEach(([r,c],s)=>{h+=`<rect x="${c*100+1}" y="${r*100+1}" width="98" height="98" class="${s===lag?"lg":""}"/><text class="s" x="${c*100+50}" y="${r*100+17}" text-anchor="middle">${L.rashi[l][s]}</text>`+items(s===lag?[`<tspan font-weight="600">${LG[l]}</tspan>`]:[],c*100+50,r*100+36,1)+items(by[s],c*100+50,r*100+(s===lag?56:44),3)})}
 else{h='<path class="lg" d="M200 2L300 100L200 200L100 100Z"/><path d="M2 2H398V398H2ZM2 2L398 398M398 2L2 398M200 2L398 200L200 398L2 200Z"/>';NP.forEach(([x,y],k)=>{const s=(lag+k)%12;h+=`<text class="s" x="${x}" y="${y-16}" text-anchor="middle">${s+1}</text>`+items(by[s],x,y+2,k%3===0?3:2)})}
 el.innerHTML=h}
const bars=(a,now)=>{const m=Math.max(...a.map(x=>x.years)),l=$("lang").value;return a.map(x=>`<div class="d ${now>=x.start&&now<x.end?"now":""}"><span>${GN[l][GRAHAS.indexOf(x.lord)]}</span><div><i style="width:${x.years/m*100}%"></i></div><span>${yr(x.start)} – ${yr(x.end)}</span></div>`).join("")};
let kv=null,kj=0,mj=0;
function showK(){const c=kv;if(!c)return;const l=$("lang").value,g=c.grahas,R=L.rashi[l],N=L.nakshatra[l],gn=x=>GN[l][GRAHAS.indexOf(x)];
 $("sum").innerHTML=[["Lagna",R[c.lagna.sign]],["Janma rashi",R[g.Moon.sign]],["Nakshatra",`${N[g.Moon.nak]}, pada ${g.Moon.pada}`],["Running dasha",c.running?gn(c.running[0])+" / "+gn(c.running[1]):"Outside the 120-year cycle"]].map(([a,b])=>`<div><span>${a}</span><b>${b}</b></div>`).join("");
 const nm={lagna:"lagna",navamsa:"navamsa lagna",star:"birth star",moon:"Moon sign"};$("sens").hidden=!c.sensitivity.length;$("sens").textContent=`Check the birth time. If it is off by 5 minutes, the ${c.sensitivity.map(x=>nm[x]).join(" and ")} would change.`;
 draw($("d1"),c.lagna.sign,x=>g[x].sign,l);draw($("d9"),c.lagna.navamsa,x=>g[x].navamsa,l);
 $("gr").innerHTML=[[LG[l],c.lagna],...GRAHAS.map((x,i)=>[GN[l][i],g[x],x])].map(([n,p,x])=>`<tr><td><b>${n}</b><td>${R[p.sign]}<td>${deg(p.deg)}<td>${N[p.nak]} ${p.pada}<td>${p.house}<td>${[p.dignity,p.retro&&x!=="Rahu"&&x!=="Ketu"?"Retrograde":"",p.combust?"Combust":""].filter(Boolean).join(", ")}</tr>`).join("");
 $("md").innerHTML=bars(c.maha,c.now);$("ad").innerHTML=c.antar.length?bars(c.antar,c.now):"";$("adh").textContent=c.running?`Antardashas in ${gn(c.running[0])}`:"Antardashas";
 $("ss").innerHTML=c.sade_sati.map(x=>`<tr><td>${["12th from Moon","Over the Moon","2nd from Moon"][x.phase]}<td>${x.start<=c.now?"<b>Running now</b>, until ":date(x.start)+" – "}${date(x.end)}</tr>`).join("")||"<tr><td>None in the next 30 years</tr>";
 const k=c.kuja;$("ku").textContent=`Mars is in house ${k.houses.lagna} from lagna, ${k.houses.moon} from the Moon and ${k.houses.venus} from Venus. `+(k.hits.length?`Counted as a Kuja placement from ${k.hits.map(x=>({lagna:"lagna",moon:"the Moon",venus:"Venus"})[x]).join(" and ")}.`:"Not a Kuja placement from any of the three.")+(k.soft.length?` Possible cancellation: ${k.soft.join("; ")}.`:"")}
async function kundli(){const j=++kj;try{const c=await KJ.api("/v1/jyotish/chart",person("k"));if(j!==kj)return;kv=c;$("ek").hidden=true;$("outk").hidden=false;showK()}catch(e){if(j!==kj)return;$("ek").textContent=e.message;$("ek").hidden=false;$("outk").hidden=true}}
async function match(){const j=++mj;try{const m=await KJ.api("/v1/jyotish/match",{groom:person("g"),bride:person("b")});if(j!==mj)return;$("em").hidden=true;$("outm").hidden=false;$("tot").textContent=m.total;$("krows").innerHTML=m.rows.map(r=>`<tr><td><b>${esc(r.key)}</b><td>${r.got} / ${r.max}<td><div class="k"><i style="width:${r.got/r.max*100}%"></i></div><td>${esc(r.groom)}<td>${esc(r.bride)}<td>${esc(r.meaning)}</tr>`).join("");$("nt").innerHTML=m.notes.map(n=>`<p>${esc(n)}</p>`).join("")}catch(e){if(j!==mj)return;$("em").textContent=e.message;$("em").hidden=false;$("outm").hidden=true}}
const later=(fn,ms=350)=>{let t;return()=>{clearTimeout(t);t=setTimeout(fn,ms)}};
const Q=[["Rahu and Ketu","Mean node is used now. The two differ by up to about 1.7 degrees.",["Mean node","True node"]],["Length of a dasha year","365.25 days is used now. A 360-day year moves dates by years in later life.",["365.25 days","360 days"]],["Houses that count for Kuja dosha","1, 2, 4, 7, 8 and 12 are used now. Some leave out the 2nd, others the 1st.",["1, 2, 4, 7, 8, 12","1, 4, 7, 8, 12","2, 4, 7, 8, 12"]],["Kuja dosha counted from","Lagna, Moon and Venus are used now.",["Lagna, Moon and Venus","Lagna and Moon","Lagna only"]],["Gana points: groom Deva, bride Manushya","6 is used now, and 5 for the reverse. Some tables swap them.",["6","5"]],["Yoni points: Horse with Deer","3 is used now. Another published table gives 1.",["3","1"]],["Vashya points","Published tables disagree widely.",["Use the engine's table","I will give ours"]],["Kaal sarpa","Not shown now, because the older classical texts don't describe it.",["Leave it out","Show it"]],["Marriage matching method","36-guna Ashtakoota is used now. Some South Indian families use the 10 poruthams.",["Ashtakoota only","Both"]]];
$("rl").innerHTML=Q.map(([t,d,o],i)=>`<fieldset><legend>${t}</legend><p class="mut">${d}</p>${o.map((x,j)=>`<label><input type="radio" name="q${i}" id="q${i}-${j}">${x}</label>`).join("")}</fieldset>`).join("");
let sv={};try{sv=JSON.parse(localStorage.kjr||"{}")}catch{}for(const k in sv)if(k==="note")$("rnote").value=sv[k];else if($(k))$(k).checked=true;
$("rules").addEventListener("input",()=>{const o={note:$("rnote").value};document.querySelectorAll("#rl input:checked").forEach(x=>o[x.id]=1);try{localStorage.kjr=JSON.stringify(o)}catch{}});
$("copy").onclick=async()=>{const a=Q.map(([q,,o],i)=>({q,a:o.find((_,j)=>$(`q${i}-${j}`).checked)||"not answered"}));try{await KJ.api("/v1/jyotish/feedback/rules",{answers:a,comment:$("rnote").value});$("cp").textContent="Sent. Thank you."}catch(e){$("cp").textContent=e.message}};
const kl=later(kundli),ml=later(match);
$("kundli").addEventListener("input",e=>{if(e.target.id==="lang"||e.target.id==="sty")showK();else kl()});$("match").addEventListener("input",ml);
document.querySelectorAll("nav button").forEach(b=>b.onclick=()=>{document.querySelectorAll("nav button").forEach(x=>{x.setAttribute("aria-selected",x===b);$(x.dataset.t).hidden=x!==b})});
window.KJ.tab=t=>document.querySelector(`nav [data-t=${t}]`).click();
// Called by app.js after sign-in.
window.KJ.ready=async()=>{try{L=await KJ.api("/v1/jyotish/labels");$("cities").innerHTML=L.cities.map(c=>`<option value="${esc(c)}">`).join("");kundli();match()}catch(e){}};
})();

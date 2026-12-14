'use strict'
const $=s=>document.querySelector(s), root=$('#root'), modal=$('#modal')
const site='https://github.com/tchatchoualionel30/meridien-powerbi-looker'
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const list=(a,k)=>[...new Set(a.map(v=>v[k]))].filter(s=>s!=='*')
const W=raw.web.cases,R=raw.retail.cases,markets=list(W,1),months=list(W,0),sectors=list(R,1),years=list(R,0).filter(s=>s.length===4)
const retailDefault='Vêtements et chaussures'
let tab='web',market='*',month='*',year='2025',sector=retailDefault,rm='*',chart=2,page=0,sortBy=2,desc=true
let mode='all',problem='none',metric='*',csvBody=[]
const monthNames=['Jan','Fév','Mar','Avr','Mai','Juin','Juil','Août','Sep','Oct','Nov','Déc']
const monthsLong=['janvier','février','mars','avril','mai','juin','juillet','août','septembre','octobre','novembre','décembre']
const fmt=(n,d=0)=>n==null?'—':Number(n).toLocaleString('fr-FR',{minimumFractionDigits:d,maximumFractionDigits:d})
const money=(n,d=2)=>n==null?'—':fmt(n,d)+' £'
const pct=(n,plus=false)=>n==null?'—':(plus&&n>0?'+':'')+fmt(100*n,2)+' %'
const report=(t,i,v)=>v==null?'—':t==='web'?i===3?fmt(v):i===5?pct(v):money(v):i===2?pct(v,true):fmt(v,2)
const when=p=>p==='*'?'Toute la période':p.length===4?p:monthsLong[+p.slice(5)-1]+' '+p.slice(0,4)
const mean=a=>a.length?a.reduce((s,n)=>s+n,0)/a.length:null
function fetchCase(t,p,s){return raw[t].cases.find(x=>x[0]===p&&x[1]===s)}
const allW=fetchCase('web','*','*')[2],overall=fetchCase('retail','2025',retailDefault)[2]
function average(p,axis='s'){
 return mean(W.filter(([d,s])=>axis==='s'?d===p&&s!=='*':axis==='m'?s==='*'&&d!=='*':s!=='*'&&d!=='*').map(x=>x[2][4]).filter(n=>n!=null))
}
function go(t){
 tab=t;page=0;sortBy=t==='web'?2:0;desc=true
 if(t==='audit'){problem='none';mode='all';metric='*'}
 draw(); window.scrollTo(0,0)
}
document.querySelectorAll('nav button').forEach(el=>el.onclick=()=>go(el.dataset.t))
function select(id,label,opts,val,fn) {
 return `<label class="label">${esc(label)}<select id="${id}" onchange="${esc(fn)};page=0;draw()">${opts.map(([k,t])=>`<option value="${esc(k)}" ${val===k?'selected':''}>${esc(t)}</option>`).join('')}</select></label>`
}
function draw(){
 document.querySelectorAll('nav button').forEach(el=>{el.classList.toggle('active',el.dataset.t===tab);el.setAttribute('aria-pressed',el.dataset.t===tab)})
 if(tab==='audit')return audit()
 const web=tab==='web',d=web?month:rm==='*'?year:rm,s=web?market:sector
 const sel=fetchCase(tab,d,s)
 const point=sel?sel[2]:Array(web?6:3).fill(null)
 const dates=web?months:list(R,0).filter(m=>m.startsWith(year+'-'))
 const seq=dates.map(key=>fetchCase(tab,key,s)?.[2]||[])
 const controls=web?
 select('market','Marché',[['*','Tous les marchés'],...markets.map(k=>[k,k])],market,'market=this.value')+
 select('month','Période',[['*','Les 12 mois'],...months.map(k=>[k,when(k)])],month,'month=this.value'):
 select('sector','Série OFS',sectors.map(k=>[k,k]),sector,'sector=this.value')+
 select('year','Année',years.map(k=>[k,k]),year,'year=this.value;rm="*"')
 const heading=web?'Ventes en ligne':'Commerce de détail suisse'
 const sub=web?'Déc. 2010 – nov. 2011 · Ventes et avoirs en livres sterling · UCI Online Retail':'Indices mensuels nominaux, sans correction saisonnière · Suisse · Base 2021 = 100'
 const prefix=web?'01 &nbsp; / &nbsp; E-commerce':'02 &nbsp; / &nbsp; Retail suisse'
 const [a,b,c,n,u,p]=point
 const metricCard=(label,num,hint,i)=>`<button class="card" onclick="explain('${tab}',${i},'${d}',${web?'market':'sector'})"><span class="label">${label} &nbsp;↗</span><div class="num">${num}</div><div class="hint">${hint}</div></button>`
 const cards=web?
 metricCard('Ventes nettes',money(c),`Brut · ${money(a)}`,2)+
 metricCard('Commandes',fmt(n),'Hors pièces d’avoir',3)+
 metricCard('Panier moyen',money(u),'Brut par commande',4)+
 metricCard('Taux d’avoirs',pct(p),money(b)+' d’avoirs',5):
 metricCard('Indice moyen',fmt(a,2),when(d),0)+
 metricCard('Période N−1',fmt(b,2),b==null?'Historique indisponible':'Mêmes mois, un an avant',1)+
 metricCard('Évolution',pct(c,true),'Rapport des indices',2)+
 metricCard('Écart en points',b==null?'—':(a>b?'+':'')+fmt(a-b,2),`Par rapport à ${Number(year)-1}`,2)
 const chartTitle=web?['Ventes brutes','Avoirs','Ventes nettes','Commandes','Panier moyen'][chart]:'Indice mensuel'
 const range=web?[[2,'Net'],[4,'Panier'],[3,'Volume']].map(([i,k])=>`<button class="${i===chart?'sel':''}" onclick="chart=${i};draw()">${k}</button>`).join(''):''
 const trend=web?`<div class="choice">${range}</div>`:`<div class="tiny legend"><i class="dash"></i> ${year} ${year===years[0]?'<span>· N−1 indisponible</span>':`<i class="dash2"></i> ${Number(year)-1}`}</div>`
 const pie=web?`<div class="tag">Cas de migration &nbsp; / &nbsp; 01</div><h2>Pourquoi deux paniers moyens&nbsp;?</h2>
  <div class="duo"><div>Moyenne par pays<b>${money(average('*'))}</b></div><i>→</i><div>Par commande<b>${money(allW[4])}</b></div></div>
  <p>Sur les 12 mois, donner le même poids aux 38 marchés surestime le panier de <strong>${pct(average('*')/allW[4]-1)}</strong>. Le Royaume-Uni représente à lui seul 17 272 des 19 140 ventes.</p>
  <button class="light" onclick="basket('s')">Comparer les calculs &nbsp; →</button>`:
 `<div class="tag">Cas de migration &nbsp; / &nbsp; 02</div><h2>Un bon mois peut cacher une année en recul.</h2>
  <div class="duo"><div>Déc. 2025 sur un an<b>${pct(fetchCase('retail','2025-12',retailDefault)[2][2],true)}</b></div><i>/</i><div>2025 sur 2024<b>${pct(overall[2],true)}</b></div></div>
  <p>Pour les vêtements et chaussures, décembre progresse. Sur douze mois, l’indice moyen recule. La comparaison doit porter sur les mêmes mois de la même série.</p>
  <button class="light" onclick="retailCase()">Vérifier la comparaison &nbsp; →</button>`
 const detail=web?(sel?market==='*'?'Tous les marchés':market:'Aucune pièce sur cette sélection'):sector
 root.innerHTML=`<div class="heading"><div><div class="over">${prefix}</div><h1>${heading}</h1><p class="sub">${sub}</p></div><div class="filters">${controls}</div></div>
 <div class="cards">${cards}</div>
 <div class="grid"><section class="box chart"><div class="row"><h2>${chartTitle}</h2>${trend}</div><div class="sub">${esc(detail)} · ${web?chart===3?'pièces de vente':'GBP':'base 100 en 2021'}</div>
 ${plot(dates,seq,web?month:rm,web)}
 <div class="foot"><strong id="tip" aria-live="polite"></strong><button class="link" id="reset" onclick="month='*';rm='*';page=0;draw()">${(web?month:rm)==='*'?'Les 12 mois':'Réinitialiser la période ↺'}</button></div></section>
 <aside class="story">${pie}</aside></div>
 <section class="box" id="records">${dataTable(web,d)}</section>
 <div class="notice">${web?'Une commande correspond à une facture de vente. Les avoirs sont comptés à leur date d’émission. Les libellés de marché reprennent le fichier UCI, y compris « Unspecified ».':'Les séries OFS comprennent des branches et des groupes de produits qui peuvent se recouper. Elles ne s’additionnent pas. Les observations récentes de cette édition sont susceptibles d’être révisées.'} <button class="link" onclick="go('audit')">Consulter la recette BI →</button></div>`
 const say=i=>{$('#tip').textContent=when(dates[i])+' · '+report(tab,web?chart:0,seq[i][web?chart:0])}
 const first=dates.indexOf(web?month:rm)
 say(first<0?seq.reduce((a,f,i)=>f[web?chart:0]!=null?i:a,0):first)
 document.querySelectorAll('.hover').forEach((el,i)=>{
   el.onmouseenter=el.onfocus=()=>say(i)
   el.onclick=()=>{if(web)month=month===dates[i]?'*':dates[i];else rm=rm===dates[i]?'*':dates[i];page=0;draw()}
   el.onkeydown=e=>{if(['Enter',' '].includes(e.key)){e.preventDefault();el.onclick()}}
 })
}
function plot(dates,seq,sel,web){
 let small=innerWidth<560,w=small?357:700,h=small?226:237,left=small?47:67,base=h-29,step=(w-left-3)/12
 const vals=seq.map(r=>r[web?chart:0]),prior=web?[]:seq.map(r=>r[1])
 const nums=vals.concat(prior).filter(n=>n!=null)
 const lowest=Math.min(...nums),highest=Math.max(...nums)
 const interval=(highest-(web?Math.min(0,lowest):lowest))/4||1
 const pow=10**Math.floor(Math.log10(interval))
 const gap=[1,1.5,2,2.5,3,4,5,6,8,10].find(n=>n*pow>=interval)*pow||interval
 const low=web?Math.floor(Math.min(0,lowest)/gap)*gap:Math.floor(lowest/gap)*gap
 const high=Math.max(gap,Math.ceil(highest/gap)*gap,low+gap)
 const X=i=>left+step*(i+.5),Y=v=>base-(base-16)*(v-low)/(high-low)
 const axis=v=>Math.abs(v)>=1e6?fmt(v/1e6,v%1e6?1:0)+' M':Math.abs(v)>=1e4?fmt(v/1e3,v%1e3?1:0)+' k':fmt(v,gap<1?1:0)
 let svg=`<svg class="plot" viewBox="0 0 ${w} ${h}" role="group" aria-label="Évolution mensuelle. Sélectionnez un mois pour le filtrer.">`
 for(let v=low;v<=high+.00001;v+=gap)svg+=`<line class="axis" x1="${left}" x2="${w}" y1="${Y(v)}" y2="${Y(v)}"/><text x="${left-8}" y="${Y(v)+4}" text-anchor="end">${axis(v)}</text>`
 if(web){
 vals.forEach((v,i)=>{if(v==null)return
 const fill=dates[i]===sel?'#ae7834':v<0?'#ab5035':sel!=='*'?'#adc9c0':i===vals.indexOf(highest)?'#0b4746':'#248075'
 svg+=`<rect x="${X(i)-step*.29}" y="${Math.min(Y(v),Y(0))}" rx="2" width="${step*.58}" height="${Math.max(1,Math.abs(Y(0)-Y(v)))}" fill="${fill}"/>`})
 }else{
 for(const [arr,color,dash] of [[prior,'#ab7630','6 4'],[vals,'#08675f','none']]){
 const pts=arr.flatMap((v,i)=>v==null?[]:[X(i)+','+Y(v)]).join(' ')
 if(pts)svg+=`<polyline points="${pts}" stroke="${color}" fill="none" stroke-width="2.7" stroke-dasharray="${dash}"/>`
 arr.forEach((v,i)=>{if(v!=null)svg+=`<circle cx="${X(i)}" cy="${Y(v)}" r="${sel===dates[i]?5:3.3}" fill="${color}"/>`})
 }
 }
 dates.forEach((d,i)=>{const label=when(d)+' · '+report(tab,web?chart:0,vals[i])
 svg+=`<g class="hover" tabindex="0" role="button" aria-label="${label}"><rect fill="transparent" x="${X(i)-step/2}" y="0" width="${step}" height="${base+9}"/><text x="${X(i)}" y="${base+20}" text-anchor="middle" style="font-size:${small?10:12}px">${monthNames[+d.slice(5)-1]}</text><title>${label}</title></g>`})
 return svg+'</svg>'
}
function order(i){desc=i===sortBy?!desc:true;sortBy=i;page=0;draw()}
function pick(i){if(tab==='web')market=markets[i];else sector=sectors[i];page=0;draw();window.scrollTo(0,0)}
function pager(n,size){
 return `<div class="pager"><button class="btn" aria-label="Page précédente" ${page?'':'disabled'} onclick="page--;draw()">←</button><span>Page ${page+1} sur ${Math.max(1,Math.ceil(n/size))}</span><button class="btn" aria-label="Page suivante" ${(page+1)*size>=n?'disabled':''} onclick="page++;draw()">→</button></div>`
}
function dataTable(web,d){
 const titles=web?['Marché','Ventes brutes','Avoirs','Net','Commandes','Panier moyen','Taux d’avoirs']:['Série OFS','Indice moyen','Indice N−1','Variation']
 const all=web?markets:sectors
 const items=(web?W:R).filter(([p,s])=>p===d&&s!=='*')
 items.sort((a,b)=>{let x=sortBy===-1?a[1]:a[2][sortBy],y=sortBy===-1?b[1]:b[2][sortBy]
 if(x==null||y==null)return x==null?(y==null?0:1):-1
 return (desc?-1:1)*(typeof x==='string'?x.localeCompare(y,'fr'):x-y)})
 const size=7
 csvBody=[['Période',...titles],...items.map(([p,s,v])=>[when(p),s,...v])]
 return `<div class="row listhead"><div><h2>${web?'Comparer les marchés':'Comparer les séries'}</h2><p class="sub">${when(d)} · ${items.length} ${web?'marchés avec pièces':'séries'} · Sélectionner un libellé pour explorer</p></div><button class="btn" onclick="download()">Exporter CSV ↓</button></div>
 <div class="scroller"><table><thead><tr>${titles.map((t,i)=>`<th><button onclick="order(${i-1})">${t}${sortBy===i-1?(desc?' ↓':' ↑'):''}</button></th>`).join('')}</tr></thead><tbody>
 ${items.slice(page*size,(page+1)*size).map(([p,s,v])=>`<tr><td><button class="link" onclick="pick(${all.indexOf(s)})">${esc(s)} ↗</button></td>${v.map((n,i)=>`<td class="${!web&&i===2&&n!=null?n>0?'accent':'down':''}">${report(tab,i,n)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>
 <div class="row tail tiny"><span>Les chiffres de ce tableau conservent ${web?'tous les marchés':'toutes les séries'} de la période.</span>${items.length>size?pager(items.length,size):''}</div>`
}


function popup(title,body){
 modal.innerHTML=`<div class="inside"><div class="row"><div class="over">Méridien &nbsp; / &nbsp; Power BI → Looker</div><button class="close" aria-label="Fermer" onclick="modal.close()">×</button></div><h2 id="modalName">${title}</h2>${body}</div>`
 if(!modal.open)modal.showModal()
 modal.scrollTop=0
}
function guide(){
 popup('Visite guidée',`<p>Deux rapports indépendants permettent de vérifier une migration d’indicateurs. Les données sont publiques. Aucun résultat n’est attribué à une maison de luxe.</p>
 <h3>01 &nbsp; E-commerce · pondérer les paniers</h3><p>Comparer le calcul par commande à une moyenne simple par marché. Choisir ensuite un mois et ouvrir une carte pour retrouver la mesure DAX et sa traduction en LookML.</p>
 <button class="btn" onclick="basket('s')">Comparer les calculs →</button>
 <h3>02 &nbsp; Retail suisse · retrouver la bonne période</h3><p>Comparer le mois de décembre à l’année entière. Sélectionner 2021 pour voir ce qui se passe quand la période précédente manque.</p>
 <button class="btn" onclick="retailCase()">Voir les indices →</button>
 <h3>03 &nbsp; Recette BI · simuler une régression</h3><p>Introduire volontairement une erreur, isoler les valeurs touchées et relire le SQL de la mesure. L’expérience reste locale à cet onglet.</p>
 <button class="dark" onclick="modal.close();go('audit')">Consulter la recette BI →</button>
 <div class="notice">Cette interface autonome reprend les calculs du projet. Les deux tableaux de bord LookML sont fournis en code source. Le rendu dans Looker reste à valider sur une instance connectée. <a target="_blank" rel="noopener" href="${site}/blob/main/docs/lookml.md">Guide Looker ↗</a></div>`)
}
function basket(axis){
 const bad=average('*',axis),weighted=allW[4]
 const n=W.filter(([p,s,v])=>v[4]!=null&&(axis==='s'?p==='*'&&s!=='*':axis==='m'?p!=='*'&&s==='*':p!=='*'&&s!=='*')).length
 popup('Faut-il moyenner des paniers moyens ?',`<p>Sur les douze mois du fichier UCI, changez le niveau de regroupement avant de calculer la moyenne simple.</p>
 <div class="choice">${[['s','Marché'],['m','Mois'],['both','Mois × marché']].map(([k,t])=>`<button class="${axis===k?'sel':''}" onclick="basket('${k}')">${t}</button>`).join('')}</div>
 <div class="duo space"><div>Moyenne de ${n} groupes<b id="naive">${money(bad)}</b></div><i>→</i><div>Par commande<b>${money(weighted)}</b></div></div>
 <div class="notice bad">Écart de ${money(bad-weighted)} par commande, soit ${pct(bad/weighted-1,true)}.</div>
 <p>Une moyenne simple donne la même influence à des groupes de tailles différentes. Le Brésil compte une commande, le Royaume-Uni 17 272. Les groupes sans vente sont exclus de la moyenne.</p>
 <h3>Formule à conserver dans les deux rapports</h3><p>${money(allW[0])} de ventes brutes ÷ ${fmt(allW[3])} commandes = <b>${money(weighted)}</b>. Le calcul repart des sommes à chaque changement de filtre.</p>
 <button class="dark" onclick="explain('web',4,'*','*')">Voir les mesures DAX et LookML →</button>`)
}
function retailCase(){
 const a=fetchCase('retail','2025-12',retailDefault)[2]
 popup('Vêtements et chaussures en Suisse',`<p>La série publiée par l’OFS mesure le chiffre d’affaires nominal de la catégorie, toutes gammes confondues. Base 100 en 2021.</p>
 <h3>Décembre 2025 face à décembre 2024</h3><p>De ${fmt(a[1],1)} à ${fmt(a[0],1)}, soit <b>${pct(a[2],true)}</b> en un an.</p>
 <h3>Moyenne des 12 mois de 2025 face à 2024</h3><p>De ${fmt(overall[1],2)} à ${fmt(overall[0],2)}, soit <b>${pct(overall[2],true)}</b>. Les variations sont calculées avant tout arrondi.</p>
 <div class="notice">Le modèle rapproche chaque mois de la même série un an plus tôt avant de filtrer. Si un mois antérieur est absent, la comparaison entière reste vide.</div>
 <div class="row"><button class="btn" onclick="year='2025';sector=retailDefault;rm='2025-12';modal.close();go('retail')">Explorer décembre</button><button class="dark" onclick="explain('retail',1,'2025',retailDefault)">Vérifier le calcul N−1 →</button></div>`)
}
function explain(t,index,p,s){
 const [id,m]=Object.entries(raw[t].metrics)[index], data=fetchCase(t,p,s)
 const v=data?report(t,index,data[2][index]):'—'
 const k=data?report(t,index,data[3][index]):'—'
 const details=`measure: ${id} {\n  type: ${m.type}\n  sql: ${m.sql} ;;\n}`
 popup(esc(m.label),`<p class="muted">${when(p)} &nbsp; / &nbsp; ${s==='*'?t==='web'?'Tous les marchés':'Toutes les séries':esc(s)}</p>
 ${data?`<div class="duo"><div>Power BI Desktop<b>${v}</b></div><i>≈</i><div>SQL de la cible<b>${k}</b></div></div>`:'<p>Aucune pièce pour ces filtres. Ce groupe est absent de la recette.</p>'}
 <h3>Power BI · DAX</h3><pre>${esc(m.label+' =\n'+m.dax)}</pre>
 <h3>Looker · extrait LookML</h3><pre>${esc(details)}</pre>
 <details><summary>Développer le SQL des mesures liées</summary><pre>${esc(m.expanded)}</pre></details>
 <p class="tiny">Référence DAX exportée de Power BI Desktop. Les valeurs SQL proviennent des règles du modèle cible. Un tiret correspond à une valeur non définie.</p>
 <div class="row"><a class="link" href="${site}/blob/main/views/${t}.view.lkml" target="_blank" rel="noopener">Ouvrir la vue complète ↗</a><button class="dark" onclick="modal.close();go('audit');metric='${id}';draw()">Contrôler cette mesure →</button></div>`)
}
function compare(){
 const rows=[]
 for(let [t,{cases,metrics}] of Object.entries(raw)){
  const fields=Object.entries(metrics)
  for(const [p,s,a,b] of cases){
   fields.forEach(([key,meta],idx)=>{
    const x=a[idx]
    let y=b[idx]
    if(problem==='basket'&&key==='basket'&&s==='*')y=average(p)
    if(problem==='sign'&&key==='net')y=a[0]+a[1]
    if(problem==='add'&&key==='current_index'&&s==='*')y=R.filter(r=>r[0]===p&&r[1]!=='*').reduce((n,r)=>n+r[2][0],0)
    const ok=x==null||y==null?x===y:Math.abs(x-y)<1e-8
    rows.push({t,p,s,idx,key,title:meta.label,x,y,ok})
   })
  }
 }
 return rows.sort((a,b)=>a.ok-b.ok)
}
function inspect(index){
 let {t,p,s,idx}=compare()[index]
 explain(t,idx,p,s)
}
function audit(){
 const rows=compare(),fail=rows.filter(v=>!v.ok).length
 const filters=[['*','Toutes les mesures'],...Object.values(raw).flatMap(d=>Object.entries(d.metrics).map(([k,m])=>[k,m.label]))]
 const selected=rows.map((r,i)=>({...r,i})).filter(r=>(metric==='*'||r.key===metric)&&(mode==='all'||(mode==='bad'?!r.ok:r.x==null)))
 const options=[['none','Modèle de référence'],['basket','Panier non pondéré'],['sign','Avoirs ajoutés au brut'],['add','Indices cumulés entre séries']]
 const footers={none:'Aucune erreur introduite. Un tiret des deux côtés est le résultat attendu si le calcul est indéfini.',basket:'La simulation fait une moyenne simple des paniers par marché. Le panier pondéré utilise les ventes brutes et le nombre de commandes.',sign:'La simulation ajoute les avoirs aux ventes brutes. Il faut retrancher les montants des avoirs, enregistrés en valeur absolue.',add:'La simulation additionne les sept indices. Les séries se recoupent, le total doit rester vide.'}
 const stat=(l,n,h)=>`<div class="card"><span class="label">${l}</span><div class="num">${n}</div><div class="hint">${h}</div></div>`
 csvBody=[['Rapport','Indicateur','Période','Segment','Référence','SQL ou simulation','État','Scénario'],...selected.map(v=>[v.t,v.title,v.p,v.s,v.x,v.y,v.ok?'OK':'Écart',problem])]
 root.innerHTML=`<div class="heading"><div><div class="over">03 &nbsp; / &nbsp; Power BI → Looker</div><h1>Recette des indicateurs</h1><p class="sub">Les résultats DAX exportés de Power BI Desktop sont comparés au SQL extrait des mesures LookML et exécuté hors de Looker. Python fournit un troisième calcul indépendant.</p></div><button class="btn" onclick="download()">Exporter la sélection ↓</button></div>
 <div class="cards">${stat('Indicateurs','9','6 e-commerce · 3 retail')}${stat('Périmètres',fmt(W.length+R.length),'Périodes et segments')}${stat('Comparaisons',fmt(rows.length),'Dont '+fmt(rows.filter(x=>x.x==null).length)+' blancs attendus')}${stat('Écarts',`<span id="fail" class="${fail?'down':'accent'}">${fmt(fail)}</span>`,problem==='none'?'Mesures du projet':'Scénario simulé')}</div>
 <div class="box auditbar"><div class="row"><div class="filters">
 ${select('fault','Simuler une erreur',options,problem,`problem=this.value;mode=problem==='none'?'all':'bad';metric='*'`)}
 ${select('metric','Indicateur',filters,metric,'metric=this.value')}
 ${select('mode','Afficher',[['all','Tous les résultats'],['bad','Écarts uniquement'],['empty','Blancs attendus']],mode,'mode=this.value')}
 </div><button class="btn" onclick="go('audit')">Rétablir le modèle ↺</button></div></div>
 <div class="notice ${fail?'bad':''}">${footers[problem]} Les fiches DAX et LookML présentent toujours le code d’origine.</div>
 <section class="box"><div class="row listhead"><h2>${fmt(selected.length)} résultats</h2><span class="tiny">Sélectionner un indicateur pour lire les formules</span></div>
 <div class="scroller"><table><thead><tr><th>Mesure</th><th>Période</th><th>Segment</th><th>Power BI</th><th>${fail?'Simulation':'SQL LookML'}</th><th>État</th></tr></thead><tbody>
 ${selected.slice(page*10,(page+1)*10).map(v=>`<tr><td><button class="link" onclick="inspect(${v.i})">${esc(v.title)} ↗</button></td><td>${when(v.p)}</td><td>${esc(v.s==='*'?'Ensemble':v.s)}</td><td>${report(v.t,v.idx,v.x)}</td><td>${report(v.t,v.idx,v.y)}</td><td><span class="badge ${v.ok?'':'err'}">${v.ok?'Conforme':'Écart'}</span></td></tr>`).join('')}
 </tbody></table></div><div class="row tail tiny"><span>Ratios en décimal dans le CSV · Tolérance absolue 10⁻⁸, exacte pour les volumes</span>${pager(selected.length,10)}</div></section>
 <div class="notice">Contrôles SQL locaux dans DuckDB et PostgreSQL. <a href="${site}/blob/main/docs/powerbi.md" target="_blank" rel="noopener">Vérifications natives Power BI ↗</a> &nbsp; / &nbsp; <a href="${site}/blob/main/docs/lookml.md" target="_blank" rel="noopener">Étapes restantes dans Looker ↗</a></div>`
}
function download(){
 const line=arr=>arr.map(x=>'"'+String(x??'').replaceAll('"','""')+'"').join(';')
 const link=document.createElement('a')
 link.href=URL.createObjectURL(new Blob(['\uFEFF',csvBody.map(line).join('\r\n')],{type:'text/csv;charset=utf-8'}))
 link.download='meridien-'+tab+(tab==='audit'?'-'+problem:'')+'.csv'
 link.click();setTimeout(()=>URL.revokeObjectURL(link.href),4000)
}
let narrow=innerWidth<560
window.addEventListener('resize',()=>{if(narrow!==(innerWidth<560)){narrow=!narrow;draw()}})
modal.addEventListener('click',e=>{if(e.target===modal)modal.close()})
draw()

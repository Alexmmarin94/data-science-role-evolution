function drawAtlas(root, db) {
  const el = key => root.querySelector("#at"+key);
  const latest = db.days.at(-1), first = db.days[0];
  const fmt = n => n.toLocaleString("en-US");
  const pct = (n,total) => total ? (100*n/total).toFixed(1)+"%" : "—";
  const date = stamp => new Date(stamp+"T00:00:00Z").toLocaleDateString("en-US",{month:"short",day:"numeric",year:"numeric",timeZone:"UTC"});
  const rank = counts => Object.keys(counts).filter(k=>counts[k]).sort((a,b)=>counts[b]-counts[a] || a.localeCompare(b,"en"));
  const colors = {"Modeling & prediction":"#6250dc","Model evaluation":"#4284df","Experimentation & causality":"#00a49c","Statistical analysis":"#88b74b","Product & business analysis":"#eda345","Dashboards & reporting":"#dc688c"};
  const sum = xs => xs.reduce((a,b)=>a+b,0);
  const arrow = '<svg viewBox="0 0 16 16" stroke="currentColor" fill="none" stroke-width="1.7"><path d="m3 6 5 5 5-5"/></svg>';
  const track = x => '<div class="track"><span style="width:'+x+'%"></span></div>';
  const dot = color => '<span class="dot" style="background:'+color+'"></span>';
  let level="all", showTitles=false, showSkills=false;
  el("date").textContent=date(latest.date);
  el("method").textContent="We reviewed "+fmt(latest.text)+" US job descriptions on "+fmt(latest.active)+" hiring boards. Greenhouse, Ashby and Lever provide text without a title filter. SmartRecruiters is excluded because its text was collected for selected titles only. Technology employers are overrepresented.";
  el("foot").textContent=fmt(latest.text)+" US descriptions · "+fmt(latest.active)+" of "+fmt(db.panel)+" boards with descriptions · "+(db.days.length===1 ? "First observation" : db.days.length+" daily observations");
  const fact = (n,label,cls="") => '<div class="fact '+cls+'"><b>'+n+'</b><small>'+label+'</small></div>';
  const highlight = (label,color,v) => '<div class="hlrow">'+dot(color)+label+'<span class="value">'+v+'</span></div>';
  const toggle = (id,label) => '<button class="link" id="at'+id+'" aria-expanded="false">'+label+arrow+'</button>';

  function connections(g) {
    const areas=Object.keys(colors).filter(a=>g.areas[a]);
    const named=rank(g.titles).filter(t=>t!=="Other titles");
    const top=named.slice(0,6);
    const roles=top.map(t=>({name:t,keys:[t],count:g.titles[t]}));
    if (named.length>6) {
      const remaining=named.slice(6);
      roles.push({name:remaining.length===1?remaining[0]:remaining.length+" more named titles",keys:remaining,count:sum(remaining.map(t=>g.titles[t])),muted:true});
    }
    if (g.titles["Other titles"]) roles.push({name:"Other titles",keys:["Other titles"],count:g.titles["Other titles"],muted:true});
    const links=areas.map(a=>roles.map(r=>sum(r.keys.map(t=>g.links[a+"|"+t]||0))));
    const H=345, W=480, unit=Math.min(143/sum(Object.values(g.areas)), 72/Math.max(...Object.values(g.areas)));
    function layout(counts) {
      const heights=counts.map(n=>n*unit);
      const gap=(H-sum(heights))/Math.max(1,counts.length-1);
      let offset=counts.length===1 ? gap/2 : 0;
      return heights.map((h,i)=>{
        const entry={y:offset,h,middle:Math.min(H-9,Math.max(9,offset+h/2)),head:offset};
        offset+=h+gap;
        return entry;
      });
    }
    const left=layout(areas.map(a=>g.areas[a])), right=layout(roles.map((_,j)=>sum(links.map(row=>row[j]))));
    const label=(d,i,n,v,muted)=>'<button class="node '+(muted?'muted':'')+'" data-index="'+i+'" style="top:'+(d.middle*100/H)+'%" aria-pressed="false"><span>'+n+'</span><span class="number">'+fmt(v)+'</span></button>';
    let svg='<svg class="flowchart" aria-hidden="true" viewBox="0 0 '+W+' '+H+'" preserveAspectRatio="none">';
    areas.forEach((a,i)=>roles.forEach((r,j)=>{
      const count=links[i][j];
      if (!count) return;
      const l=left[i], d=right[j], y=l.head, z=d.head, w=count*unit;
      l.head+=w;
      d.head+=w;
      const path="M6 "+y+" C225 "+y+" 255 "+z+" 474 "+z+" v"+w+" C255 "+(z+w)+" 225 "+(y+w)+" 6 "+(y+w)+" Z";
      svg+='<path d="'+path+'" data-i="'+i+'" data-j="'+j+'" fill="'+colors[a]+'" opacity=".37"><title>'+a+' · '+r.name+' · '+fmt(count)+'</title></path>';
    }));
    [left,right].forEach((side,s)=>side.forEach((d,i)=>{
      svg+='<rect x="'+(s?473:0)+'" y="'+d.y+'" height="'+Math.max(2,d.h)+'" width="7" rx="2" fill="'+(s?"#64718c":colors[areas[i]])+'"/>';
    }));
    const mobile=roles.map((r,j)=>'<details><summary><span>'+fmt(r.count)+'</span>'+r.name+'</summary>'+areas.map((a,i)=>links[i][j]?highlight(a,colors[a],fmt(links[i][j])):"").join("")+'</details>').join("");
    return {areas,roles,links,html:'<div class="charthead"><span>Responsibilities</span><span>Job titles <b>Jobs</b></span></div>'+
      '<div class="flow"><div class="side start">'+areas.map((a,i)=>label(left[i],i,a,g.areas[a])).join("")+'</div>'+svg+'</svg><div class="side end">'+roles.map((r,i)=>label(right[i],i,r.name,r.count,r.muted)).join("")+'</div></div>'+
      '<div class="mapnote"><svg viewBox="0 0 18 18" fill="none" stroke="currentColor" stroke-width="1.4"><circle cx="9" cy="9" r="7.5"/><path d="M9 8v5M9 5v1.5"/></svg><span id="atnote"></span></div>'+
      '<div class="mobile">'+mobile+'<p class="sub">Expand a title to see the work. A job may include several responsibilities.</p></div>'};
  }

  function wireMap(g,{areas,roles,links}) {
    const src=[...root.querySelectorAll(".start .node")], dst=[...root.querySelectorAll(".end .node")];
    const paths=root.querySelectorAll(".flowchart path");
    let lock=null;
    function trace(i=-1,j=-1) {
      paths.forEach(p=>{
        const hit=(i<0 || i===+p.dataset.i) && (j<0 || j===+p.dataset.j);
        p.setAttribute("opacity",i<0 && j<0?".37":hit?".85":".068");
      });
      [src,dst].forEach((nodes,s)=>nodes.forEach((node,k)=>{
        const v=s ? (i>=0 ? links[i][k] : roles[k].count) : (j>=0 ? links[k][j] : g.areas[areas[k]]);
        node.querySelector(".number").textContent=fmt(v);
        node.classList.toggle("on",k===(s?j:i));
        node.setAttribute("aria-pressed",!!lock && lock[s]===k);
      }));
      el("note").textContent=i>=0 && j>=0 ? fmt(links[i][j])+" listings connect "+areas[i].toLowerCase()+" with "+roles[j].name+"." :
        i>=0 ? "Showing titles for "+fmt(g.areas[areas[i]])+" jobs involving "+areas[i].toLowerCase()+". Select again to reset." :
        j>=0 ? "Showing responsibilities in "+fmt(roles[j].count)+" listings under "+roles[j].name+". Select again to reset." :
        "Hover or select a label to trace its connections. A job can include several responsibilities.";
    }
    function reset(){trace(...(lock||[]));}
    function bind(node,i,j){
      node.onmouseenter=()=>trace(i,j);
      node.onmouseleave=reset;
      node.onclick=()=>{lock=lock && lock[0]===i && lock[1]===j ? null : [i,j];reset();};
      node.onkeydown=e=>{if(e.key==="Escape"){lock=null;reset();}};
    }
    src.forEach((n,i)=>bind(n,i,-1));
    dst.forEach((n,j)=>bind(n,-1,j));
    paths.forEach(p=>{p.onmouseenter=()=>trace(+p.dataset.i,+p.dataset.j);p.onmouseleave=reset;});
    reset();
  }

  function table(g) {
    return '<div class="table"><div class="tr th"><span>Normalized title</span><span></span><span class="value">Jobs</span><span class="value">Share</span></div>'+
      rank(g.titles).map(t=>'<div class="tr"><span>'+t+'</span>'+track(100*g.titles[t]/g.n)+'<span class="value">'+fmt(g.titles[t])+'</span><span class="value">'+pct(g.titles[t],g.n)+'</span></div>').join("")+'</div>';
  }
  function skills(g) {
    const names=rank(g.requested).concat(rank(g.preferred).filter(k=>!g.requested[k]));
    return names.slice(0,showSkills?names.length:8).map(k=>{
      const a=g.requested[k]||0,b=g.preferred[k]||0;
      const help=fmt(a)+" requested · "+fmt(b)+" preferred ("+pct(b,g.n)+")";
      return '<div class="ranking" title="'+help+'"><span>'+k+'</span><div class="track" aria-label="'+help+'"><span style="background:#6655dc;width:'+100*a/g.n+'%"></span><span style="background:#c9c4fc;width:'+100*b/g.n+'%"></span></div><span class="value">'+pct(a,g.n)+'</span></div>';
    }).join("") || '<p class="sub">No identified skills for these listings.</p>';
  }
  function drawVolume(){
    const container=el("volume");
    const header='<section class="box volume"><h2>Open jobs over time</h2>';
    const counts='<details class="counts"><summary>Daily counts</summary>'+
      '<p>Common boards responded on every date. The full count includes every board that responded on that date, even if it missed another day. A board can report zero jobs.</p>'+
      '<div class="scroll"><table><thead><tr><th scope="col">Date (UTC)</th><th scope="col">Open jobs<br>Common boards</th><th scope="col">Open jobs<br>All reporting boards</th><th scope="col">Reporting<br>boards</th></tr></thead><tbody>'+
      db.days.slice().reverse().map(d=>'<tr><th scope="row">'+date(d.date)+'</th><td>'+fmt(d[level].n)+'</td><td>'+(d.observed?fmt(d.observed[level]):"—")+'</td><td>'+(d.observed?fmt(d.observed.boards):"—")+'</td></tr>').join("")+
      '</tbody></table></div></details>';
    if(db.days.length===1){
      container.innerHTML=header+'<p class="sub">On '+date(first.date)+', we found <strong>'+fmt(first[level].n)+' open '+(first[level].n===1?'job':'jobs')+'</strong> across '+fmt(db.panel)+' reporting boards. The next comparable count will show how the total changes. Each listing counts once per day while open.</p>'+counts+'</section>';
      return;
    }

    const start=Date.parse(first.date), span=Date.parse(latest.date)-start;
    const values=db.days.map(d=>d[level].n);
    const min=Math.min(...values), max=Math.max(...values);
    const step=Math.max(1,Math.ceil((max-min)/2),Math.ceil(max*.01));
    const low=Math.max(0,Math.floor((min+max)/2)-step), high=low+step*2;
    const points=db.days.map((d,i)=>({
      x:100*(Date.parse(d.date)-start)/span,
      y:100*(high-values[i])/(high-low),
      // Do not connect observations across unobserved days.
      gap:i>0 && Date.parse(d.date)-Date.parse(db.days[i-1].date)>86400000
    }));
    const line=points.map(({x,y,gap},i)=>(!i||gap?"M":"L")+x+","+y).join(" ");
    const marks=points.map(({x,y,gap},i)=>points.length<40||!i||i===points.length-1||gap||points[i+1].gap?
      '<i style="left:'+x+'%;top:'+y+'%"></i>':"").join("");
    const axis=[high,low+step,low].map((n,i)=>'<div class="gridline" style="top:'+i*50+'%"><span>'+fmt(n)+'</span></div>').join("");
    container.innerHTML=header+'<p class="sub">Each listing counts once per day while open, across the same '+fmt(db.panel)+' hiring boards. All job titles qualify if the work matches.</p>'+
      '<div class="history"><div class="reading"><div class="smallcaps" id="atwhen"></div><strong id="atnumber"></strong> <span id="atunit"></span>'+
      '<div id="atchange"></div><span id="atsince">Since '+date(first.date)+'</span></div>'+
      '<div class="graph" id="atplot" role="slider" tabindex="0" aria-label="Open jobs by observation date" aria-valuemin="1" aria-valuemax="'+points.length+'">'+axis+
      '<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><path d="'+line+'" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linejoin="round" vector-effect="non-scaling-stroke"/></svg>'+marks+
      '<div class="cursor" id="atcursor"><i></i></div><div class="row between dates"><span>'+date(first.date)+'</span><span>'+date(latest.date)+'</span></div></div></div>'+
      counts+'</section>';
    wireVolume(points);
  }
  function wireVolume(points){
    const plot=el("plot");
    const days=db.days, base=first[level].n, last=days.length-1;
    let index=last;
    function show(i){
      index=Math.max(0,Math.min(last,i));
      const d=days[index], n=d[level].n, diff=n-base;
      const sign=diff>0?"+":"";
      const change=sign+fmt(diff)+(base?" ("+sign+pct(diff,base)+")":"");
      el("when").textContent=date(d.date);
      el("number").textContent=fmt(n);
      el("unit").textContent=n===1?"open job":"open jobs";
      el("change").textContent=!index?"First observation":change;
      el("since").hidden=!index;
      el("change").className=diff<0?"neg":diff>0?"gain":"";
      el("cursor").style.left=points[index].x+"%";
      el("cursor").firstChild.style.top=points[index].y+"%";
      plot.setAttribute("aria-valuenow",index+1);
      plot.setAttribute("aria-valuetext",date(d.date)+", "+fmt(n)+" "+el("unit").textContent);
    }
    function inspect(event){
      const box=plot.getBoundingClientRect();
      const t=100*(event.clientX-box.left)/box.width;
      show(points.reduce((best,p,i)=>Math.abs(p.x-t)<Math.abs(points[best].x-t)?i:best,0));
    }
    plot.onpointerdown=inspect;
    plot.onpointermove=inspect;
    plot.onpointerleave=e=>{if(e.pointerType==="mouse")show(last);};
    plot.onkeydown=e=>{
      const target={ArrowLeft:index-1,ArrowRight:index+1,ArrowDown:index-1,ArrowUp:index+1,Home:0,End:last}[e.key];
      if(target!==undefined){e.preventDefault();show(target);}
    };
    show(last);
  }

  function drawArchive(){
    if(!db.federal||level!=="all")return;
    const target=document.createElement("div");
    el("results").appendChild(target);
    const years=db.federal.years;
    const options=(key,label)=>{
      const terms=new Set([...years,latest.all].flatMap(d=>Object.keys(d[key])));
      terms.delete("Other titles");
      return '<optgroup label="'+label+'">'+[...terms].sort().map(term=>
        '<option value="'+key+'|'+term+'">'+term+'</option>').join("")+'</optgroup>';
    };
    target.innerHTML='<section class="box archive">'+
      '<div class="row between archivehead"><div><h2>Before daily tracking</h2>'+
      '<p class="sub">Choose a requested skill or job title to see its share of matching US federal postings.</p></div>'+
      '<select aria-label="Requested skill or job title" id="atterm">'+options("requested","Requested skills")+options("titles","Job titles")+'</select></div>'+
      '<div class="epochs"><div class="earlier"><div class="smallcaps">USAJOBS · Annual postings</div>'+
      '<div id="atannual" class="annual"></div></div>'+
      '<div class="current"><div class="smallcaps">Role Atlas · Open jobs</div>'+
      '<div class="cut">Daily tracking began '+date(first.date)+'</div><div id="attoday"></div></div></div>'+
      '<p class="sub">* 2026 covers January through November. USAJOBS includes federal ads opened each year in data science, statistics and operations research. The dashed line marks a change of source. Role Atlas measures open jobs across employers. A difference across the line cannot establish a market trend.</p>'+
      '<div class="row between sources"><a href="https://developer.usajobs.gov/api-reference/get-api-announcementtext" target="_blank" rel="noopener">USAJOBS archive</a>'+
      '<button class="link" id="atpastcsv">Download annual counts ↓</button></div></section>';
    const select=el("term");
    select.value="requested|Machine learning";
    function render(){
      const [key,name]=select.value.split("|");
      const values=years.map(row=>row[key][name]||0);
      const peak=Math.max(0.01,...years.map((row,i)=>values[i]/row.n));
      const label=key==="requested"?"Requested skill":"Job title";
      el("annual").setAttribute("role","group");
      el("annual").setAttribute("aria-label",label+" · "+name);
      el("annual").innerHTML=years.map((row,i)=>{
        const n=values[i];
        return '<div class="period"><div class="column"><span style="height:'+100*n/row.n/peak+'%"><b>'+pct(n,row.n)+'</b></span></div>'+
          '<strong>'+row.year+(row===years.at(-1)?"*":"")+'</strong><small>'+fmt(n)+' of '+fmt(row.n)+'</small></div>';
      }).join("");
      const n=latest.all[key][name]||0;
      el("today").innerHTML='<div class="todaypct">'+pct(n,latest.all.n)+'</div>'+
        '<div>'+fmt(n)+' of '+fmt(latest.all.n)+' open jobs</div><div class="sub">'+date(latest.date)+'</div>';
    }
    if(select.selectedIndex<0)select.selectedIndex=0;
    select.onchange=render;
    render();
    el("pastcsv").onclick=()=>{
      const rows=[["source","opened_from","opened_through","matched_ads","measure","label","ads","share_percent"]];
      for(const row of years){
        const end=row.year===years.at(-1).year?db.federal.through:row.year+"-12-31";
        for(const option of select.options){
          const [key,name]=option.value.split("|"), n=row[key][name]||0;
          rows.push(["USAJOBS",row.year+"-01-01",end,row.n,key,name,n,(100*n/row.n).toFixed(3)]);
        }
      }
      download(rows,"usajobs-annual-"+db.federal.through+".csv");
    };
  }
  function trend(g){
    if (db.days.length===1) return "";
    const start=first[level];
    if (Math.min(start.n,g.n)<20) return '<div class="box"><h2>Changes in titles and skills</h2><p class="sub">Share changes are hidden when fewer than 20 jobs match on either endpoint.</p></div>';
    const t0=Date.parse(first.date), span=Date.parse(latest.date)-t0;
    const block=key=>{
      const keys=[...new Set([...rank(g[key]),...rank(start[key])])].filter(k=>k!=="Other titles");
      const items=keys.map(k=>{
        const pts=db.days.map(d=>[100*(Date.parse(d.date)-t0)/span,d[level].n<20?null:100*(d[level][key][k]||0)/d[level].n]);
        const end=pts.at(-1)[1],diff=end-pts[0][1];
        const max=Math.max(1,...pts.map(p=>p[1]));
        const line=pts.map(([x,y],i)=>y===null?"":(i && pts[i-1][1]!==null?"L":"M")+x+","+(26-y/max*22)).join(" ");
        return {k,line,end,diff};
      }).sort((a,b)=>Math.abs(b.diff)-Math.abs(a.diff));
      return '<div><div class="smallcaps">'+(key==="titles"?"Job titles":"Requested skills")+'</div>'+items.map((s,i)=>'<div class="series" '+(i>=6?'style="display:none"':'')+'><span>'+s.k+'</span><svg viewBox="0 0 100 30" preserveAspectRatio="none"><path d="'+s.line+'" stroke="#6250dc" vector-effect="non-scaling-stroke" stroke-width="2" fill="none"/></svg><span class="value">'+s.end.toFixed(1)+'%</span><span class="delta '+(s.diff<0?'neg':'')+'">'+(s.diff>0?"+":"")+s.diff.toFixed(1)+' pp</span></div>').join("")+'</div>';
    };
    return '<div class="box"><h2>Changes in titles and skills</h2><p class="sub">'+date(first.date)+' – '+date(latest.date)+' · Latest share and change in percentage points on '+fmt(db.panel)+' common boards. Each trend line has its own scale.</p><div class="trend">'+block("titles")+block("requested")+'</div>'+toggle("trends","View all changes")+'</div>';
  }
  function disclosure(name,yes,no,opened,update){
    const button=el(name);
    if(!button)return;
    const show=()=>{button.innerHTML=(opened?no:yes)+arrow;button.setAttribute("aria-expanded",opened);update(opened);};
    button.onclick=()=>{opened=!opened;show();};show();
  }
  function draw(){
    const g=latest[level];
    for(const id of ["all","junior"])el(id).setAttribute("aria-pressed",id===level);
    const target=el("results");
    if(!g.n){
      target.innerHTML='<div class="box empty">No matching '+(level==="junior"?"junior ":"")+'jobs were identified in this observation.</div><div id="atvolume"></div>';
      drawVolume();
      drawArchive();
      return;
    }
    const conventional=g.titles["Data Scientist"]||0;
    const named=rank(g.titles).filter(t=>t!=="Other titles");
    const duties=rank(g.areas);
    const map=connections(g);
    const allText="View all titles";
    target.innerHTML='<div class="box facts">'+fact(fmt(g.n),level==="all"?"Open jobs involving data science":"Open junior or entry-level jobs")+
      fact(pct(g.n-conventional,g.n),"Use a title other than Data Scientist","primary")+fact(fmt(named.length),"Recognized title labels")+'</div>'+
      (level==="junior"?'<div class="notice">Only explicit early-career titles are included. '+(g.n<20?'This sample is small. A single listing can change the percentages substantially.':'Internships are excluded.')+'</div>':'')+
      (db.days.length>1?'<div id="atvolume"></div>':"")+
      '<div class="box"><div class="row between maptitle"><div><h2>From responsibilities to job titles</h2><p class="sub">We identify the work first, then read the job title. <span class="desktop-hint">Ribbon width shows how many jobs connect the two.</span></p></div>'+
      toggle("titles",allText)+'</div>'+map.html+'<div id="attable"></div></div>'+
      (db.days.length===1?'<div id="atvolume"></div>':trend(g))+
      '<div class="lists"><div class="box"><h2>Skills employers ask for</h2><p class="sub">Share of matching jobs listing each skill as a qualification.</p>'+
      '<div class="legend"><span><i style="background:#6655dc"></i>Requested</span><span><i style="background:#c9c4fc"></i>Preferred only</span></div><div id="atskills"></div>'+
      (new Set([...rank(g.requested),...rank(g.preferred)]).size>8?toggle("more","View all skills"):"")+
      '</div><div class="box insights"><div class="inner"><h2>What the work involves</h2><p class="sub">Share of jobs with each responsibility. Activities overlap.</p><div style="height:8px"></div>'+
      duties.map(a=>highlight(a,colors[a],pct(g.areas[a],g.n))).join("")+'</div><div class="highlights"><b>'+fmt(g.areas[duties[0]]-(g.links[duties[0]+"|Data Scientist"]||0))+' of '+fmt(g.areas[duties[0]])+'</b> jobs involving '+duties[0].toLowerCase()+' use a title other than Data Scientist.</div></div></div>';
    drawArchive();
    drawVolume();
    wireMap(g,map);
    disclosure("titles",allText,"Hide title list",showTitles,v=>{showTitles=v;el("table").innerHTML=v?table(g):"";});
    disclosure("more","View all skills","Show fewer skills",showSkills,v=>{showSkills=v;el("skills").innerHTML=skills(g);});
    if(!el("more"))el("skills").innerHTML=skills(g);
    disclosure("trends","View all changes","Show biggest changes",false,v=>root.querySelectorAll(".trend .series:nth-child(n+8)").forEach(r=>r.style.display=v?"grid":"none"));
  }
  for(const id of ["all","junior"])el(id).onclick=()=>{level=id;draw();};
  el("csv").onclick=()=>{
    const rows=[["date","level","descriptions","matched_jobs","measure","label","jobs","share_percent","common_boards","reporting_boards","all_reporting_jobs"]];
    for(const d of db.days){
      const g=d[level];
      rows.push([d.date,level,d.text,g.n,"volume","Open jobs",g.n,"",db.panel,d.observed?.boards??"",d.observed?.[level]??""]);
      for(const field of ["titles","areas","requested","preferred"])
        for(const [name,n] of Object.entries(g[field]))rows.push([d.date,level,d.text,g.n,field,name,n,(100*n/g.n).toFixed(3),"","",""]);
    }
    download(rows,"data-science-"+level+"-"+latest.date+".csv");
  };
  function download(rows,name){
    const csv=rows.map(row=>row.map(v=>'"'+String(v).replaceAll('"','""')+'"').join(",")).join("\r\n");
    const blob=URL.createObjectURL(new Blob([csv],{type:"text/csv;charset=utf-8"}));
    const a=document.createElement("a");
    a.href=blob;a.download=name;a.click();
    setTimeout(()=>URL.revokeObjectURL(blob),1000);
  }
  draw();
}

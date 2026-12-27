function drawAtlas(root, db) {
  const el = key => root.querySelector("#at"+key);
  const latest = db.days.at(-1), first = db.days[0];
  const fmt = n => n.toLocaleString("en-US");
  const pct = (n,total) => total ? (100*n/total).toFixed(1)+"%" : "—";
  const date = stamp => new Date(stamp+"T00:00:00Z").toLocaleDateString("en-US",{month:"short",day:"numeric",year:"numeric",timeZone:"UTC"});
  const rank = counts => Object.keys(counts).filter(k=>counts[k]).sort((a,b)=>counts[b]-counts[a] || a.localeCompare(b,"en"));
  const groupsByTopic=db.topicGroups;
  const members=new Set(Object.values(groupsByTopic).flat());
  // Show tools by name in skills rankings and as families in the topic view.
  // Experimentation is a single skill everywhere, with methods in its detail.
  const skillLabel=k=>k==="Experimentation"||(!groupsByTopic[k]&&!groupsByTopic.Experimentation.includes(k));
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

  // Preserve the published keys for CSVs and for joining title links.
  const activity={
    "Modeling & prediction":["Build predictive models","#6250dc","Train a classifier, forecast demand or build recommendations."],
    "Model evaluation":["Test model quality & safety","#397fd1","Evaluate accuracy, benchmark models or check AI responses for errors."],
    "Model deployment":["Deploy & monitor models","#459ecb","Serve models in production, track drift or improve inference performance."],
    "Experimentation & causality":["Run experiments & estimate impact","#009c91","Design an A/B test or estimate how an intervention changes outcomes."],
    "Statistical analysis":["Fit statistical models & test hypotheses","#80a545","Apply regression, quantify uncertainty or test a statistical hypothesis."],
    "Product & business analysis":["Analyze product & business trends","#dd9027","Investigate user behavior, conversion, retention or business performance."],
    "Dashboards & reporting":["Build dashboards & track KPIs","#d55987","Maintain dashboards, define metrics or automate recurring reports."],
    "Data pipelines":["Build data pipelines","#aa63bd","Ingest, transform and prepare data for analysis or modeling."]
  };
  const topLimit=10, minimumJobs=5;
  function splitTitles(g){
    const named=rank(g.titles).filter(t=>t!=="Other titles");
    const role=t=>({name:t,keys:[t],count:g.titles[t]});
    const combine=(name,keys,kind)=>({name,keys,kind,count:sum(keys.map(t=>g.titles[t]))});
    const primary=named.slice(0,topLimit).map(role);
    const rest=named.slice(topLimit);
    const more=rest.filter(t=>g.titles[t]>=minimumJobs);
    const rare=rest.filter(t=>g.titles[t]<minimumJobs);
    if(more.length===1)primary.push(role(more.pop()));
    if(more.length)primary.push(combine(more.length+" more titles",more,"more"));
    const residual=g.titles["Other titles"]?[...rare,"Other titles"]:rare;
    if(residual.length)primary.push(combine(rare.length?"Other & rare titles":"Other titles",residual,"residual"));
    // Keep the main ranking by volume. In the drill-down, group nearby
    // titles by their weighted mean position on the responsibility axis.
    const position=name=>{
      const weights=Object.keys(activity).map(a=>g.links[a+"|"+name]||0);
      return sum(weights.map((n,i)=>n*i))/sum(weights);
    };
    const secondary=more.map(name=>({...role(name),position:position(name)}));
    secondary.sort((a,b)=>a.position-b.position);
    return {primary,more:secondary,rare};
  }

  function profileArchive(title){
    if(level!=="all"||!db.federal)return "";
    const years=db.federal.years;
    const total=sum(years.map(r=>r.n));
    const hits=sum(years.map(r=>r.titles[title]||0));
    if(!hits)return '<p class="archive-note">USAJOBS · This title did not appear in the '+fmt(total)+' selected federal postings from Jan 2022 through Nov 2026.</p>';
    return '<details class="archive-note"><summary>Earlier federal postings · USAJOBS</summary>'+
      '<p>Counts and shares of selected federal announcements with this title each year. This sample covers three occupations through November 2026 and cannot be compared directly with daily open jobs.</p>'+
      '<div class="archive-years">'+years.map(r=>{
        const n=r.titles[title]||0;
        return '<div><span>'+r.year+'</span><b>'+fmt(n)+'</b><span>'+pct(n,r.n)+'</span></div>';
      }).join("")+'</div></details>';
  }

  function showProfile(title,opener,onClose){
    const dialog=el("profile"), g=latest[level], total=g.titles[title];
    const counts=db.days.map(d=>d[level].titles[title]||0);
    const duties=Object.entries(activity).map(([key,[name,color]])=>({
      name,color,n:g.links[key+"|"+title]||0
    })).filter(r=>r.n).sort((a,b)=>b.n-a.n);
    const jobs=fmt(total)+(total===1?" open job":" open jobs");
    const bars=duties.map(({name,color,n})=>
      '<div class="duty"><span>'+name+'</span><span class="duty-value">'+fmt(n)+' <b>'+pct(n,total)+'</b></span>'+
      '<div class="track"><span style="width:'+100*n/total+'%;background:'+color+'"></span></div></div>'
    ).join("");
    dialog.innerHTML='<header class="profile-head"><div><div class="smallcaps">Role profile · United States · '+(level==="junior"?"Junior":"All levels")+'</div>'+
      '<h2 id="atprofiletitle"></h2></div><button id="atdismiss" aria-label="Close role profile" autofocus>'+
      '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M4 4l12 12M4 16L16 4"/></svg></button></header>'+
      '<div class="profile-body"><p id="atdescription"></p>'+
      '<div class="profile-grid"><section class="profile-trend"><h3>Open jobs over time</h3>'+
      '<div class="row between"><div><strong>'+fmt(total)+'</strong><span> on '+date(latest.date)+'</span></div>'+
      '<span class="share">'+pct(total,g.n)+' of '+fmt(g.n)+' jobs</span></div>'+
      '<div id="atroleplot"></div></section>'+
      '<section class="profile-work"><h3>Responsibilities</h3><p class="sub">'+jobs+' · '+date(latest.date)+'</p>'+
      bars+'<p class="profile-note">A job can include several responsibilities.'+
      (total<20?' This small sample can shift with a single listing.':'')+'</p></section></div>'+
      profileArchive(title)+'</div>';
    el("profiletitle").textContent=title;
    el("description").textContent=db.roleDescriptions?.[title]||"These jobs involve data science work. The breakdown shows the activities employers describe for this title.";
    const plot=el("roleplot");
    if(counts.length===1){
      plot.innerHTML='<p class="profile-note">First observation. The trend will appear after the next capture.</p>';
    }else{
      const change=total-counts[0];
      const delta=change===0?"Same count as ":(change>0?"+":"")+fmt(change)+(Math.abs(change)===1?" job":" jobs")+" since ";
      plot.innerHTML='<div class="profile-change">'+delta+date(first.date)+'</div>'+
        '<div class="graph" role="slider" tabindex="0" aria-label="Daily open jobs for this title"></div>'+
        '<div class="row between profile-reading"><span></span><b></b></div>';
      const reading=plot.querySelector(".profile-reading");
      countChart(plot.querySelector(".graph"),counts,(i,n)=>{
        reading.firstChild.textContent=date(db.days[i].date);
        reading.lastChild.textContent=fmt(n)+(n===1?" open job":" open jobs");
      });
    }
    el("dismiss").onclick=()=>dialog.close();
    dialog.onclick=e=>{
      if(e.target!==dialog)return;
      const rect=dialog.getBoundingClientRect();
      if(e.clientX<rect.left||e.clientX>rect.right||e.clientY<rect.top||e.clientY>rect.bottom)dialog.close();
    };
    dialog.onclose=()=>{
      dialog.replaceChildren();
      if(onClose)onClose();
      opener.focus({preventScroll:true});
    };
    dialog.showModal();
    dialog.scrollTop=0;
  }

  function drawMap(mount,g,roles){
    // Recompute the left column within each chart. A title can have several
    // duties, so ribbon totals differ from the unique jobs printed on the right.
    const areas=Object.keys(activity).map(key=>{
      const links=roles.map(r=>sum(r.keys.map(t=>g.links[key+"|"+t]||0)));
      const [name,color,example]=activity[key];
      return {name,color,example,links,count:sum(links)};
    }).filter(a=>a.count);
    const totals=roles.map((_,j)=>sum(areas.map(a=>a.links[j])));
    const rows=Math.max(areas.length,roles.length);
    const H=Math.max(300,rows*30+174), W=480;
    const unit=Math.min(176/sum(totals),90/Math.max(...totals,...areas.map(a=>a.count)));
    function layout(counts){
      const heights=counts.map(n=>Math.max(2,n*unit));
      const gap=(H-36-sum(heights))/Math.max(1,counts.length-1);
      let offset=counts.length===1?(H-heights[0])/2:18;
      return heights.map((h,i)=>{
        const entry={y:offset,h,middle:offset+h/2,head:offset+(h-counts[i]*unit)/2};
        offset+=h+gap;
        return entry;
      });
    }
    const left=layout(areas.map(a=>a.count)), right=layout(totals);
    function label(d,item){
      const expand=item.kind==="more";
      const attr=expand?'aria-controls="atadditional" aria-expanded="false"':'aria-pressed="false"';
      const text=expand?item.name+arrow:item.name;
      return '<button class="node '+(item.kind||"")+'" style="top:'+(d.middle*100/H)+'%" '+attr+'><span>'+text+'</span><span class="number">'+fmt(item.count)+'</span></button>';
    }
    let svg='<svg class="flowchart" aria-hidden="true" viewBox="0 0 '+W+' '+H+'" preserveAspectRatio="none">';
    areas.forEach((a,i)=>roles.forEach((r,j)=>{
      const count=a.links[j];
      if(!count)return;
      const l=left[i], d=right[j], y=l.head, z=d.head, w=count*unit;
      l.head+=w;
      d.head+=w;
      const path="M6 "+y+" C225 "+y+" 255 "+z+" 474 "+z+" v"+w+" C255 "+(z+w)+" 225 "+(y+w)+" 6 "+(y+w)+" Z";
      svg+='<path d="'+path+'" data-i="'+i+'" data-j="'+j+'" fill="'+a.color+'" opacity=".41"><title>'+a.name+' · '+r.name+' · '+fmt(count)+'</title></path>';
    }));
    [left,right].forEach((side,s)=>side.forEach((d,i)=>{
      svg+='<rect data-side="'+s+'" data-index="'+i+'" x="'+(s?473:0)+'" y="'+d.y+'" height="'+d.h+'" width="7" rx="2" fill="'+(s?"#64718c":areas[i].color)+'"/>';
    }));
    mount.innerHTML='<div class="charthead"><span>Responsibilities</span><span>Job titles <b>Jobs</b></span></div>'+
      '<div class="flow" style="--height:'+H+'px"><div class="side start">'+areas.map((a,i)=>label(left[i],a)).join("")+'</div>'+svg+'</svg><div class="side end">'+roles.map((r,j)=>label(right[j],r)).join("")+'</div></div>'+
      '<div class="mapnote"><svg viewBox="0 0 18 18" fill="none" stroke="currentColor" stroke-width="1.4"><circle cx="9" cy="9" r="7.5"/><path d="M9 8v5M9 5v1.5"/></svg><span role="status"></span></div>';
    const src=[...mount.querySelectorAll(".start .node")], dst=[...mount.querySelectorAll(".end .node")];
    const paths=mount.querySelectorAll(".flowchart path");
    const note=mount.querySelector(".mapnote span");
    let lock=null;
    function trace(i=-1,j=-1){
      paths.forEach(p=>{
        const hit=(i<0||i===+p.dataset.i)&&(j<0||j===+p.dataset.j);
        p.setAttribute("opacity",i<0&&j<0?".41":hit?".9":".055");
      });
      [src,dst].forEach((nodes,s)=>nodes.forEach((node,k)=>{
        const v=s?(i>=0?areas[i].links[k]:roles[k].count):(j>=0?areas[k].links[j]:areas[k].count);
        node.querySelector(".number").textContent=fmt(v);
        node.classList.toggle("on",k===(s?j:i));
        if(node.hasAttribute("aria-pressed"))node.setAttribute("aria-pressed",!!lock&&lock[s]===k);
      }));
      note.textContent=i>=0&&j>=0 ? fmt(areas[i].links[j])+" jobs · "+areas[i].name+" · "+roles[j].name :
        i>=0 ? fmt(areas[i].count)+" jobs · "+areas[i].example :
        j>=0 ? fmt(roles[j].count)+" jobs · "+roles[j].name+". Counts on the left show their responsibilities." :
        "Wider ribbons connect more jobs. Select a responsibility to trace its connections. Activities can overlap.";
    }
    const reset=()=>trace(...(lock||[]));
    function hover(node,i,j){
      // Scrolling into the second chart can put a different title under a
      // stationary pointer. Trace only after the pointer actually moves.
      node.onpointermove=e=>{
        if(e.pointerType==="mouse"&&(e.movementX||e.movementY))trace(i,j);
      };
      node.onpointerleave=reset;
    }
    function bind(node,i,j){
      hover(node,i,j);
      if(j>=0&&!roles[j].kind){
        node.removeAttribute("aria-pressed");
        node.setAttribute("aria-haspopup","dialog");
        node.onclick=()=>{
          const previous=lock;
          lock=[-1,j];
          reset();
          showProfile(roles[j].name,node,()=>{lock=previous;reset();});
        };
      }else if(!node.classList.contains("more")){
        node.onclick=()=>{lock=lock&&lock[0]===i&&lock[1]===j?null:[i,j];reset();};
      }
      node.onkeydown=e=>{if(e.key==="Escape"&&lock){e.preventDefault();lock=null;reset();}};
    }
    src.forEach((n,i)=>bind(n,i,-1));
    dst.forEach((n,j)=>bind(n,-1,j));
    mount.querySelectorAll(".flowchart rect").forEach(bar=>{
      const right=bar.dataset.side==="1", k=+bar.dataset.index;
      hover(bar,right?-1:k,right?k:-1);
      bar.onclick=()=>(right?dst:src)[k].click();
    });
    paths.forEach(p=>hover(p,+p.dataset.i,+p.dataset.j));
    reset();
    return ()=>{lock=null;reset();};
  }

  function drawMaps(g){
    const {primary,more,rare}=splitTitles(g);
    const clear=drawMap(el("mainmap"),g,primary);
    const details=el("additional"),trigger=el("mainmap").querySelector(".more");
    const info=el("mapinfo");
    if(rare.length)info.textContent="“Other & rare titles” combines unclassified jobs with "+rare.length+" additional "+(rare.length===1?"title":"titles")+" below "+minimumJobs+" jobs each. View all titles for exact counts.";
    if(!trigger)return;
    el("maphelp").textContent+=" Select “more titles” to explore the next "+more.length+" titles.";
    const total=sum(more.map(r=>r.count));
    function toggleMap(open){
      clear();
      trigger.setAttribute("aria-expanded",open);
      details.hidden=!open;
      if(open){
        details.innerHTML='<div class="row between maptitle"><div><div class="smallcaps">Additional titles · '+fmt(total)+' jobs</div>'+
          '<h3 tabindex="-1">'+more.length+' more job titles</h3></div><button class="link" id="atclosemap">Close chart '+arrow+'</button></div>'+
          '<p class="sub">Outside the top '+topLimit+', these titles have at least '+minimumJobs+' jobs each. Select a title to open its profile. Counts cover only these '+fmt(total)+' jobs.</p><div id="atdetailmap"></div>'+
          '<button class="link" id="atbackmap">Back to the main chart '+arrow+'</button>';
        drawMap(el("detailmap"),g,more);
        el("closemap").onclick=el("backmap").onclick=()=>toggleMap(false);
        details.querySelector("h3").focus({preventScroll:true});
        details.scrollIntoView({block:"start"});
      }else{
        details.replaceChildren();
        trigger.focus({preventScroll:true});
        trigger.scrollIntoView({block:"center"});
      }
    }
    trigger.onclick=()=>toggleMap(details.hidden);
    details.onkeydown=e=>{
      if(e.key==="Escape"&&!e.defaultPrevented)toggleMap(false);
    };
  }
  function table(g) {
    return '<div class="table"><div class="tr th"><span>Normalized title</span><span></span><span class="value">Jobs</span><span class="value">Share</span></div>'+
      rank(g.titles).map(t=>{
        const label=t==="Other titles"?"<span>"+t+"</span>":'<button aria-haspopup="dialog">'+t+'</button>';
        return '<div class="tr">'+label+track(100*g.titles[t]/g.n)+'<span class="value">'+fmt(g.titles[t])+'</span><span class="value">'+pct(g.titles[t],g.n)+'</span></div>';
      }).join("")+'</div>';
  }
  function skills(g) {
    const names=rank(g.requested).concat(rank(g.preferred).filter(k=>!g.requested[k])).filter(skillLabel);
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

    container.innerHTML=header+'<p class="sub">Each listing counts once per day while open, across the same '+fmt(db.panel)+' hiring boards. All job titles qualify if the work matches.</p>'+
      '<div class="history"><div class="reading"><div class="smallcaps" id="atwhen"></div><strong id="atnumber"></strong> <span id="atunit"></span>'+
      '<div id="atchange"></div><span id="atsince">Since '+date(first.date)+'</span></div>'+
      '<div class="graph" id="atplot" role="slider" tabindex="0" aria-label="Open jobs by observation date"></div></div>'+
      counts+'</section>';
    countChart(el("plot"),db.days.map(d=>d[level].n),(index,n)=>{
      const base=first[level].n, diff=n-base, sign=diff>0?"+":"";
      const change=sign+fmt(diff)+(base?" ("+sign+pct(diff,base)+")":"");
      el("when").textContent=date(db.days[index].date);
      el("number").textContent=fmt(n);
      el("unit").textContent=n===1?"open job":"open jobs";
      el("change").textContent=!index?"First observation":change;
      el("since").hidden=!index;
      el("change").className=diff<0?"neg":diff>0?"gain":"";
    });
  }

  // Both the full panel and a title profile use actual observation dates.
  function countChart(plot,values,read){
    const start=Date.parse(first.date), span=Date.parse(latest.date)-start;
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
    plot.innerHTML=axis+
      '<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><path d="'+line+'" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linejoin="round" vector-effect="non-scaling-stroke"/></svg>'+marks+
      '<div class="cursor"><i></i></div><div class="row between dates"><span>'+date(first.date)+'</span><span>'+date(latest.date)+'</span></div>';
    plot.setAttribute("aria-valuemin",1);
    plot.setAttribute("aria-valuemax",points.length);
    const cursor=plot.querySelector(".cursor"), last=values.length-1;
    let index=last;
    function show(i){
      index=Math.max(0,Math.min(last,i));
      const n=values[index];
      read(index,n);
      cursor.style.left=points[index].x+"%";
      cursor.firstChild.style.top=points[index].y+"%";
      plot.setAttribute("aria-valuenow",index+1);
      plot.setAttribute("aria-valuetext",date(db.days[index].date)+", "+fmt(n)+(n===1?" open job":" open jobs"));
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

  // Only unnamed cases can be added by the model.
  const semanticTopics=["Experimentation","Machine learning","LLMs","Causal inference"];
  const count=(row,field,name)=>field==="topics"
    ? (row.mentions[name]||0)+(row.inferred[name]||0) : row[field][name]||0;
  function dailySeries(key,k){
    const t0=Date.parse(first.date), span=Date.parse(latest.date)-t0;
    const pts=db.days.map(d=>{
      const g=d[level], time=Date.parse(d.date);
      return {time,x:100*(time-t0)/span,y:g.n<20?null:100*count(g,key,k)/g.n};
    });
    const max=Math.max(1,...pts.map(p=>p.y));
    const line=pts.map(({time,x,y},i)=>{
      if(y===null)return "";
      const join=i && pts[i-1].y!==null && time-pts[i-1].time===86400000;
      return (join?"L":"M")+x+","+(26-y/max*22);
    }).join(" ");
    const start=pts[0].y,end=pts.at(-1).y;
    return {k,line,start,end,diff:end-start};
  }
  const definitions={
    "Experimentation":"A/B tests compare variants. They are one type of experiment. This topic also covers split tests, experimental design, controlled trials and the word “experimentation” itself. A general reference alone cannot establish that the job involves A/B testing. The model also looks for comparisons between treatment and control groups.",
    "BI tools":"Jobs naming Power BI or Tableau for business intelligence.",
    "ML frameworks":"Jobs naming PyTorch, TensorFlow or scikit-learn. The machine learning topic separately tracks the practice, regardless of software.",
    "Cloud platforms":"Jobs naming AWS, Azure or Google Cloud.",
    "Causal inference":"Includes causal analysis, difference-in-differences, instrumental variables, synthetic controls, propensity score matching and regression discontinuity. The model also looks for descriptions of treatment effects and incremental lift.",
    "Machine learning":"Includes “ML”, machine learning and deep learning. The model also looks for work such as training predictive models with gradient boosting.",
    "LLMs":"Includes LLM, LLMs and large language models. The model also looks for work such as fine-tuning a transformer for text generation.",
    "Generative AI":"Includes generative AI, generative artificial intelligence and GenAI.",
    "SQL":"Includes SQL, T-SQL, PostgreSQL and MySQL.",
    "Statistics":"Includes statistics, statistical models, statistical analysis and statistical methods.",
    "Retrieval augmented generation":"Includes retrieval-augmented generation and RAG.",
    "Natural language processing":"Includes natural language processing and NLP."
  };
  const searchTerms={
    "Experimentation":"A/B testing AB tests A/B experiments split tests experimental design controlled trials",
    "Machine learning":"ML deep learning",
    "LLMs":"large language models",
    "ML frameworks":"machine learning libraries sklearn",
    "BI tools":"business intelligence",
    "Cloud platforms":"Google Cloud Amazon Web Services",
    "Causal inference":"difference-in-differences synthetic controls propensity score matching",
    "Retrieval augmented generation":"RAG",
    "Generative AI":"GenAI",
    "Natural language processing":"NLP"
  };

  function drawArchive(){
    if(!db.federal||level!=="all")return;
    const target=document.createElement("section");
    target.className="box archive";
    el("results").insertBefore(target,root.querySelector(".lists"));
    const years=db.federal.years, groups=[...years,latest.all];
    const names=key=>[...new Set([...years,...db.days.map(d=>d.all)].flatMap(g=>Object.keys(g[key])))].filter(k=>k!=="Other titles");
    const allTerms=[...new Set([...semanticTopics,"Generative AI","BI tools","Cloud platforms",...names("mentions"),...members])];
    const skills=allTerms.filter(k=>!members.has(k));
    const titles=names("titles");
    const categories={topics:"Topics",requested:"Qualifications",titles:"Job titles"};
    let mode="topics", expanded=false, selected="";
    target.innerHTML='<div class="row between archivehead"><h2>Skills &amp; titles over time</h2>'+
      '<div class="switch" role="group" aria-label="Measure">'+Object.entries(categories).map(([id,label])=>
        '<button data-mode="'+id+'">'+label+'</button>').join("")+'</div></div>'+
      '<div class="sourcechange"><b>Daily tracking began '+date(first.date)+'.</b> Through November 2026, USAJOBS covers new federal postings in three occupations. Role Atlas counts open jobs daily across employers and titles. Daily changes and junior breakdowns are unavailable for the earlier period. Compare trends within each source.</div>'+
      '<div class="row between controls"><p id="atscope" class="sub"></p>'+
      '<label id="atinference"><input type="checkbox" id="atai" checked> Include AI estimates</label>'+
      '<input type="search" id="atsearch" aria-label="Filter rows" placeholder="Find a topic"></div>'+
      '<div class="origins"><span>'+dot("#088984")+'USAJOBS · New federal postings by year</span>'+
      '<span>'+dot("#6551d9")+'Role Atlas · Open jobs on '+date(latest.date)+'</span></div>'+
      '<div class="matrix years"><span>Select a row for counts</span><span>Federal trend</span>'+
      years.map(r=>'<span>'+r.year+(r===years.at(-1)?"*":"")+'<small>n='+fmt(r.n)+'</small></span>').join("")+
      '<span class="live">Latest<small>n='+fmt(latest.all.n)+'</small></span></div>'+
      '<div id="atmatrix"></div><button class="link" id="atshow"></button>'+
      '<p class="sub caveat">* January–November 2026. Each line uses its own scale. The small 2025 sample makes its percentages less stable. Zero means no matches in the selected ads.</p>'+
      '<p class="sub">The dashed line separates two samples. Differences across it may reflect the change in employers and collection method.</p>'+
      '<div class="row between sources"><a href="https://developer.usajobs.gov/api-reference/get-api-announcementtext" target="_blank" rel="noopener">USAJOBS archive</a>'+
      '<button class="link" id="atpastcsv">Download annual counts ↓</button></div>';
    const search=el("search"), ai=el("ai"), more=el("show");
    const buttons=target.querySelectorAll("[data-mode]");
    function spark(values){
      const peak=Math.max(...values);
      if(!peak)return '<span class="nomatches">No federal matches</span>';
      const points=values.map((v,i)=>[5+i*35,32-26*v/peak]);
      const path="M"+points.map(p=>p.join(",")).join(" L");
      return '<svg class="spark" viewBox="0 0 150 38" aria-hidden="true">'+
        '<path d="'+path+' V34 H5 Z" fill="#e1f4f2"/><path d="'+path+'" stroke="#0c8986" stroke-width="2.2" fill="none"/>'+
        points.map(([x,y])=>'<circle cx="'+x+'" cy="'+y+'" r="3" fill="white" stroke="#0c8986" stroke-width="1.8"/>').join("")+'</svg>';
    }
    function dailyDetail(name){
      if(db.days.length<2 || Math.min(first.all.n,latest.all.n)<20)return "";
      const {start,end,line,diff}=dailySeries(measure(),name);
      return '<div class="dailyDetail"><b>Daily share · Role Atlas</b>'+
        '<span>'+date(first.date)+' · '+start.toFixed(1)+'%</span>'+
        '<svg viewBox="0 0 100 30" preserveAspectRatio="none" aria-hidden="true"><path d="'+line+'" stroke="currentColor" vector-effect="non-scaling-stroke" stroke-width="2" fill="none"/></svg>'+
        '<span>'+date(latest.date)+' · '+end.toFixed(1)+'%</span><b>'+(diff>0?"+":"")+diff.toFixed(1)+' pp</b></div>';
    }
    function detail(name){
      const isTitle=mode==="titles", modeled=semanticTopics.includes(name);
      const children=isTitle?[]:groupsByTopic[name]||[];
      const childKey=mode==="requested"?"requested":"mentions";
      const note=isTitle?"Each job counts once under its normalized title.":
        (definitions[name]||"Counts the named skill and its recognized spelling variants.")+
        (modeled?" MiniLM compares passages with examples and counterexamples. AI-only matches are estimates and never count as qualifications.":" Only direct wording counts here.");
      const metrics=isTitle?[["titles","Matching jobs"]]:[["mentions","Named in the ad"],
        ...(modeled?[["inferred","AI only"],["topics","Named or inferred"]]:[]),["requested","As a qualification"]];
      const period=(g,i)=>i===years.length?"Latest":g.year;
      const breakdown=children.length?'<p class="subgroup">'+(mode==="requested"?"Qualifications":"Direct mentions")+' within '+name+' · A job can appear in several rows below. It counts once in the group.</p>'+
        children.map(child=>'<div class="matrix specific"><span>'+child+'</span>'+
          groups.map(g=>'<span>'+fmt(count(g,childKey,child))+'</span>').join("")+'</div>').join(""):"";
      return '<div class="evidence"><p>'+note+'</p><div class="breakdown">'+
        '<div class="matrix"><span>Job counts</span>'+groups.map((g,i)=>'<span>'+period(g,i)+'</span>').join("")+'</div>'+
        metrics.map(([key,label])=>'<div class="matrix '+(key===measure()?"readingnow":"")+'"><span>'+label+'</span>'+
          groups.map(g=>'<span>'+fmt(count(g,key,name))+'</span>').join("")+'</div>').join("")+breakdown+'</div>'+dailyDetail(name)+'</div>';
    }
    function measure(){return mode==="topics"&&!ai.checked?"mentions":mode;}
    function render(){
      const key=measure(), query=search.value.trim().toLowerCase();
      const labels=(mode==="titles"?titles:skills).slice();
      if(mode!=="topics")labels.sort((a,b)=>count(latest.all,key,b)-count(latest.all,key,a)||a.localeCompare(b,"en"));
      const matches=k=>[k,...(mode==="titles"?[]:[...(groupsByTopic[k]||[]),searchTerms[k]||""])].some(s=>s.toLowerCase().includes(query));
      const visible=query?labels.filter(matches):labels.slice(0,expanded?labels.length:7);
      const matrix=el("matrix");
      matrix.innerHTML=visible.map((name,i)=>{
        const open=name===selected;
        const shares=years.map(row=>count(row,key,name)/row.n);
        const cells=groups.map((g,j)=>{
          const n=count(g,key,name), daily=j===years.length;
          const help=(daily?date(latest.date):g.year)+" · "+fmt(n)+" of "+fmt(g.n);
          const shade=n ? (0.08+0.38*Math.sqrt(n/g.n)) : 0;
          return '<span class="'+(daily?"live":"")+'" title="'+help+'" aria-label="'+help+'"><b style="background:rgba('+
            (daily?"151,130,255":"24,176,168")+','+shade+')">'+pct(n,g.n)+'</b></span>';
        }).join("");
        return '<button class="matrix concept" aria-expanded="'+open+'" data-row="'+i+'"><span class="term">'+arrow+name+'</span>'+
          spark(shares)+cells+'</button>'+(open?detail(name):"");
      }).join("")||'<p class="sub">No rows match this search.</p>';
      matrix.querySelectorAll("button").forEach(button=>button.onclick=()=>{
        const i=button.dataset.row;
        selected=selected===visible[i]?"":visible[i];
        render();
        matrix.querySelectorAll("button")[i].focus({preventScroll:true});
      });
      more.style.display=query||labels.length<=7?"none":"inline-flex";
      more.setAttribute("aria-expanded",expanded);
      more.innerHTML=(expanded?"Show fewer":"View all "+labels.length+" "+categories[mode].toLowerCase())+arrow;
      el("scope").textContent={
        topics:"Share of ads naming a topic or method, plus AI estimates for experimentation, causal inference, ML and LLMs. Topics overlap.",
        mentions:"Share of ads naming a topic or method anywhere in the description. Each ad counts once per topic. Topics overlap.",
        requested:"Share listing the skill as a qualification. Preferred-only mentions and AI estimates are excluded.",
        titles:"Share of matching jobs under each normalized title, including seniority variants."
      }[key];
    }
    function setMode(next){
      mode=next;selected="";search.value="";expanded=false;
      search.placeholder=mode==="titles"?"Find a title":mode==="topics"?"Find a topic":"Find a skill";
      buttons.forEach(b=>b.setAttribute("aria-pressed",b.dataset.mode===mode));
      el("inference").hidden=mode!=="topics";
      render();
    }
    buttons.forEach(b=>b.onclick=()=>setMode(b.dataset.mode));
    search.oninput=()=>{selected="";render();};
    ai.onchange=render;
    more.onclick=()=>{expanded=!expanded;render();};
    setMode(mode);
    el("pastcsv").onclick=()=>{
      const rows=[["source","opened_from","opened_through","matched_ads","measure","label","ads","share_percent"]];
      for(const row of years){
        const end=row.year===years.at(-1).year?db.federal.through:row.year+"-12-31";
        for(const key of ["titles","mentions","inferred","topics","requested"]){
          const terms=key==="titles"?titles:key==="inferred"?semanticTopics:allTerms;
          for(const name of terms){
            const n=count(row,key,name);
            rows.push(["USAJOBS",row.year+"-01-01",end,row.n,key,name,n,(100*n/row.n).toFixed(3)]);
          }
        }
      }
      download(rows,"usajobs-annual-"+db.federal.through+".csv");
    };
  }
  function trend(g){
    if (db.days.length===1) return "";
    const start=first[level];
    if (Math.min(start.n,g.n)<20) return '<div class="box"><h2>Changes in titles and skills</h2><p class="sub">Share changes are hidden when fewer than 20 jobs match on either endpoint.</p></div>';
    const keys=key=>[...new Set(db.days.flatMap(d=>rank(d[level][key])))].filter(k=>key==="titles"?k!=="Other titles":skillLabel(k));
    const unchanged=key=>keys(key).every(k=>db.days.every(d=>
      d[level].n>=20 && count(d[level],key,k)*start.n===count(start,key,k)*d[level].n
    ));
    if(unchanged("titles")&&unchanged("requested")){
      return '<div class="box steady"><b>Daily comparison</b> · '+date(first.date)+' – '+date(latest.date)+' · Job title and qualification shares were unchanged across '+fmt(db.days.length)+' observations.</div>';
    }
    const block=key=>{
      const items=keys(key).map(k=>dailySeries(key,k)).sort((a,b)=>Math.abs(b.diff)-Math.abs(a.diff));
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
    const allText="View all titles";
    target.innerHTML='<div class="box facts">'+fact(fmt(g.n),level==="all"?"Open jobs involving data science":"Open junior or entry-level jobs")+
      fact(pct(g.n-conventional,g.n),"Use a title other than Data Scientist","primary")+fact(fmt(named.length),"Recognized title labels")+'</div>'+
      (level==="junior"?'<div class="notice">Only explicit early-career titles are included. '+(g.n<20?'This sample is small. A single listing can change the percentages substantially.':'Internships are excluded.')+'</div>':'')+
      (db.days.length>1?'<div id="atvolume"></div>':"")+
      '<div class="box"><div class="row between maptitle"><div><h2>From responsibilities to job titles</h2><p class="sub" id="atmaphelp">Select a job title to see open jobs over time and the responsibilities employers list.</p></div>'+
      toggle("titles",allText)+'</div><div id="atmainmap"></div><p class="mapinfo" id="atmapinfo"></p><section id="atadditional" hidden></section><div id="attable"></div></div>'+
      (db.days.length===1?'<div id="atvolume"></div>':trend(g))+
      '<div class="lists"><div class="box"><h2>Skills employers ask for</h2><p class="sub">Share of matching jobs listing each skill as a qualification.</p>'+
      '<div class="legend"><span><i style="background:#6655dc"></i>Requested</span><span><i style="background:#c9c4fc"></i>Preferred only</span></div><div id="atskills"></div>'+
      (new Set([...rank(g.requested),...rank(g.preferred)].filter(skillLabel)).size>8?toggle("more","View all skills"):"")+
      '</div><div class="box insights"><div class="inner"><h2>What the work involves</h2><p class="sub">Share of jobs with each responsibility. Activities overlap.</p><div style="height:8px"></div>'+
      duties.map(a=>highlight(activity[a][0],activity[a][1],pct(g.areas[a],g.n))).join("")+'</div><div class="highlights">Among jobs that involve “'+activity[duties[0]][0]+'”, <b>'+fmt(g.areas[duties[0]]-(g.links[duties[0]+"|Data Scientist"]||0))+' of '+fmt(g.areas[duties[0]])+'</b> use a title other than Data Scientist.</div></div></div>';
    drawArchive();
    drawVolume();
    drawMaps(g);
    el("table").onclick=e=>{
      const button=e.target.closest("button");
      if(button)showProfile(button.textContent,button);
    };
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
      for(const field of ["titles","areas","requested","preferred","mentions","inferred","topics"])
        for(const name of (field==="topics"?new Set([...rank(g.mentions),...rank(g.inferred)]):Object.keys(g[field]))){
          const n=count(g,field,name);
          rows.push([d.date,level,d.text,g.n,field,name,n,(100*n/g.n).toFixed(3),"","",""]);
        }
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

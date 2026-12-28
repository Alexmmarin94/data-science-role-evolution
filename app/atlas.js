function drawAtlas(root, db, initialView=new URLSearchParams(location.search).get("view")) {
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
  const dailyFoot=fmt(latest.text)+" US descriptions · "+fmt(latest.active)+" of "+fmt(db.panel)+" boards with descriptions · "+(db.days.length===1 ? "First observation" : db.days.length+" daily observations");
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
  const shift = (stamp,n)=>new Date(Date.parse(stamp)+n*86400000).toISOString().slice(0,10);
  const fields=["titles","areas","links","requested","preferred","mentions","inferred","titleSkills"];
  const hasIntake = Object.hasOwn(first,"new");
  const views=["roles","yearly","trends"];
  el("yearly").hidden=!db.federal;
  let view=db.federal&&initialView==="yearly"?"yearly":"roles", mix="titles";
  let days, arrivals, sample, period, onlyNew=false, preset=30, focusArea="";
  const from=el("from"), to=el("to");
  for(const field of [from,to]){
    field.min=first.date;field.max=latest.date;
    field.onchange=()=>{
      if(!field.value||!field.validity.valid){
        field.value=field===from?days[0]?.date||first.date:days.at(-1)?.date||latest.date;
        return;
      }
      if(from.value>to.value)(field===from?to:from).value=field.value;
      preset=-1;
      draw();
    };
  }
  function setRange(span){
    preset=span;
    to.value=latest.date;
    const start=span?shift(latest.date,1-span):first.date;
    from.value=start<first.date?first.date:start;
    draw();
  }

  function combine(groups){
    const g={n:0};
    for(const key of fields)g[key]={};
    for(const row of groups){
      g.n+=row.n;
      for(const field of fields)for(const [k,v] of Object.entries(row[field]||{}))
        g[field][k]=(g[field][k]||0)+v;
    }
    return g;
  }
  const jobsLabel=(n,kind="")=>fmt(n)+" "+kind+(n===1?"job":"jobs");
  function selection(){
    spanControl.value=String(preset);
    days=db.days.filter(d=>d.date>=from.value&&d.date<=to.value);
    period=periodName(from.value,to.value);
    arrivals=days.filter(d=>d.new);
    if(!days.length)return;
    const entrants=arrivals.filter(d=>onlyNew||d.date!==days[0].date).map(d=>d.new[level]);
    sample=onlyNew?combine(entrants):combine([days[0][level],...entrants]);
  }
  function periodName(start,end){
    if(start===end)return date(start);
    if(start.slice(0,7)===end.slice(0,7))return date(start).replace(",", "–"+Number(end.slice(8))+",");
    if(start.slice(0,4)===end.slice(0,4))return date(start).split(",")[0]+" – "+date(end);
    return date(start)+" – "+date(end);
  }
  function scopeLabel(){
    return (onlyNew?"New only":"All listings")+" · "+(level==="junior"?"Junior":"All levels")+" · "+period;
  }
  function scopeExplanation(){
    if(!hasIntake)return "Open on "+date(days[0].date)+". Earlier appearance dates are unavailable.";
    if(onlyNew)return "Only jobs first seen during these dates."+(days[0]===first?" "+date(first.date)+" is the starting snapshot and is excluded.":"");
    if(days.length===1)return "Jobs open on "+date(days[0].date)+". Each listing counts once.";
    return fmt(days[0][level].n)+" open on "+date(days[0].date)+" + "+fmt(sample.n-days[0][level].n)+" first seen through "+date(days.at(-1).date)+". Each listing counts once.";
  }
  function sampleCaption(n=sample.n){
    return '<div class="sample-caption">'+dot("#6250dc")+'<b>'+(n===sample.n?jobsLabel(n):fmt(n)+" of "+jobsLabel(sample.n))+'</b> · '+scopeLabel()+'</div>';
  }
  const spanControl=el("span");
  const calendarDays=1+(Date.parse(latest.date)-Date.parse(first.date))/86400000;
  for(const option of spanControl.options){
    if(+option.value>0)option.disabled=+option.value>calendarDays;
  }
  spanControl.onchange=()=>setRange(+spanControl.value);
  const canChart=values=>values.length>=7&&sum(values)>1;
  function dailyTable(role){
    const value=group=>role?group.titles[role]||0:group.n;
    const rows=days.slice().reverse().map(d=>{
      const observed=d.new&&d.new[level];
      const fresh=observed?fmt(value(observed)):d===first?"Baseline":"—";
      return '<tr><th scope="row">'+date(d.date)+'</th><td>'+fmt(value(d[level]))+'</td><td>'+fresh+'</td></tr>';
    }).join("");
    return '<div class="scroll"><table aria-label="Daily open and newly seen listings"><thead><tr><th scope="col">Date (UTC)</th><th scope="col">Open that day</th><th scope="col">First seen</th></tr></thead><tbody>'+rows+'</tbody></table></div>';
  }
  function searchGuide(g){
    const select=el("task");
    if(!select)return;
    const keys=Object.keys(activity).filter(k=>g.areas[k]);
    if(!keys.includes(focusArea))focusArea="";
    select.innerHTML='<option value="">All responsibilities</option>'+keys.map(k=>'<option value="'+k+'">'+activity[k][0]+'</option>').join("");
    select.value=focusArea;
    function suggest(){
      const counts={};
      for(const title of Object.keys(g.titles)){
        if(title==="Other titles"||title==="Data Scientist")continue;
        counts[title]=focusArea?g.links[focusArea+"|"+title]||0:g.titles[title];
      }
      const top=rank(counts).slice(0,5);
      el("suggestions").innerHTML=top.map((name,i)=>'<button data-idx="'+i+'" aria-haspopup="dialog">'+name+' <b>'+fmt(counts[name])+'</b></button>').join("")||
        '<span class="sub">No other recognized title for this selection.</span>';
      el("suggestions").querySelectorAll("button").forEach(button=>{
        button.onclick=()=>showProfile(top[button.dataset.idx],button);
      });
    }
    select.onchange=()=>{focusArea=select.value;suggest();};
    suggest();
  }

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
    const dialog=el("profile"), g=sample, total=g.titles[title];
    const counts=arrivals.map(d=>d.new[level].titles[title]||0);
    const duties=Object.entries(activity).map(([key,[name,color]])=>({
      name,color,n:g.links[key+"|"+title]||0
    })).filter(r=>r.n).sort((a,b)=>b.n-a.n);
    const jobs=jobsLabel(total);
    const bars=duties.map(({name,color,n})=>
      '<div class="duty"><span>'+name+'</span><span class="duty-value">'+fmt(n)+' <b>'+pct(n,total)+'</b></span>'+
      '<div class="track"><span style="width:'+100*n/total+'%;background:'+color+'"></span></div></div>'
    ).join("");
    const requested={};
    for(const [pair,n] of Object.entries(g.titleSkills)){
      const [skill,role]=pair.split("|");
      if(role===title&&skillLabel(skill))requested[skill]=n;
    }
    const names=rank(requested);
    const chips=names.map(skill=>'<span>'+skill+' <b>'+fmt(requested[skill])+'/'+fmt(total)+'</b></span>');
    const qualifications='<section class="role-skills"><h3>Skills requested for this title</h3>'+
      (names.length?'<div class="chips">'+chips.slice(0,6).join("")+'</div>':'<p class="sub">No tracked qualifications for this selection.</p>')+
      (names.length>6?'<details><summary>Show '+(names.length-6)+' more skills</summary><div class="chips">'+chips.slice(6).join("")+'</div></details>':"")+'</section>';
    const query=encodeURIComponent('"'+title+'"');
    const link='<a class="jobsearch" href="https://www.linkedin.com/jobs/search/?keywords='+query+'&amp;location=United%20States" target="_blank" rel="noopener noreferrer">Search this title on LinkedIn <svg width="12" height="12" viewBox="0 0 16 16" stroke="currentColor" fill="none" stroke-width="1.7" aria-hidden="true"><path d="M3 13 13 3M4 3h9v9"/></svg></a>';
    dialog.innerHTML='<header class="profile-head"><div><div class="smallcaps">Role profile · United States · '+(level==="junior"?"Junior":"All levels")+'</div>'+
      '<h2 id="atprofiletitle"></h2></div><button id="atdismiss" aria-label="Close role profile" autofocus>'+
      '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M4 4l12 12M4 16L16 4"/></svg></button></header>'+
      '<div class="profile-body"><p id="atdescription"></p>'+
      '<div class="profile-grid"><section class="profile-trend"><h3>Listings in this period</h3>'+
      '<div class="row between"><div><strong>'+fmt(total)+'</strong><span> of '+jobsLabel(g.n)+'</span></div><span class="share">'+pct(total,g.n)+'</span></div>'+
      '<div class="profile-label">'+(onlyNew?'New only':'All listings')+' · '+period+'</div>'+
      '<div class="profile-note">'+(canChart(counts)?'New jobs by day':'Daily counts · First seen is a subset of open jobs.')+'</div>'+
      '<div id="atroleplot"></div></section>'+
      '<section class="profile-work"><h3>Responsibilities</h3><p class="sub">'+jobs+' · '+pct(total,g.n)+' of the selected sample'+'</p>'+
      bars+'<p class="profile-note">A job can include several responsibilities.'+
      (total<20?' This small sample can shift with a single listing.':'')+'</p></section></div>'+
      qualifications+link+profileArchive(title)+'</div>';
    el("profiletitle").textContent=title;
    el("description").textContent=db.roleDescriptions?.[title]||"These jobs involve data science work. The breakdown shows the activities employers describe for this title.";
    const plot=el("roleplot");
    if(canChart(counts)){
      plot.innerHTML='<div class="graph" role="slider" tabindex="0" aria-label="Daily new jobs for this title"></div>'+
        '<div class="row between profile-reading"><span></span><b></b></div>';
      const reading=plot.querySelector(".profile-reading");
      countChart(plot.querySelector(".graph"),counts,(i,n)=>{
        reading.firstChild.textContent=date(arrivals[i].date);
        reading.lastChild.textContent=jobsLabel(n,"new ");
      });
    }else{
      plot.innerHTML='<div class="counts">'+dailyTable(title)+'</div>';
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

    const total=sum(more.map(r=>r.count));
    function toggleMap(open){
      clear();
      trigger.setAttribute("aria-expanded",open);
      details.hidden=!open;
      if(open){
        details.innerHTML='<div class="row between maptitle"><div><div class="smallcaps">Additional titles</div>'+
          '<h3 tabindex="-1">'+more.length+' more job titles</h3>'+sampleCaption(total)+'</div><button class="link" id="atclosemap">Close chart '+arrow+'</button></div>'+
          '<p class="sub">Outside the top '+topLimit+', these titles have at least '+minimumJobs+' jobs each. Select a title to open its profile. </p><div id="atdetailmap"></div>'+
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
  // On the Trends page each column has its own denominator, the open jobs that day.
  function drawSnapshots(){
    const modes={titles:"Job titles",requested:"Skills",areas:"Duties",topics:"Topics"};
    const help={
      titles:"Each job has one normalized title.",
      requested:"Skills listed as qualifications. Preferred skills are excluded.",
      areas:"A job can have several responsibilities.",
      topics:"Topics include mentions anywhere in the listing. AI estimates apply to experimentation, causal inference, ML and LLMs."
    };
    const recent=days.at(-1)[level];
    const limit=root.clientWidth<540?3:5;
    const dates=days.length<=limit?days:Array.from({length:limit},(_,i)=>days[Math.round(i*(days.length-1)/(limit-1))]);
    const panel=el("snapshots");
    panel.innerHTML='<div class="row between mixhead"><h2>What employers are looking for</h2>'+
      '<div class="switch" role="group" aria-label="Compare over time">'+Object.entries(modes).map(([key,title])=>
        '<button data-mix="'+key+'">'+title+'</button>').join("")+'</div></div>'+
      '<p class="sub">Each column shows the share of jobs open that day across the same '+fmt(db.panel)+' US hiring boards. '+(level==="junior"?"Junior listings only. ":"")+
      (dates.length<days.length?"Select a row to see all "+fmt(days.length)+" daily observations.":"")+'</p>'+
      '<div class="row between mixcontrols"><div><p id="atmixhelp"></p><label id="atestimates"><input type="checkbox" checked> Include AI estimates</label></div>'+
      '<input id="atfindterm" type="search" aria-label="Search trends"></div>'+
      '<div id="atgrid"></div><button id="atmoreterms" class="link"></button>';
    const grid=el("grid"), search=el("findterm"), more=el("moreterms"), ai=el("estimates").querySelector("input");
    const buttons=panel.querySelectorAll("[data-mix]");
    let expanded=false, selected="";
    function evidence(day){
      if(mix!=="topics"&&mix!=="requested")return "";
      const field=mix==="requested"?"requested":"mentions";
      const g=day[level], items=[];
      if(mix==="topics"&&semanticTopics.includes(selected)){
        items.push(fmt(count(g,"mentions",selected))+" direct mentions");
        if(ai.checked)items.push(fmt(count(g,"inferred",selected))+" AI estimates");
      }
      const methods=groupsByTopic[selected]||[];
      if(methods.length){
        const parts=methods.map(name=>name+" ("+fmt(count(g,field,name))+")");
        items.push((field==="requested"?"Requested skills":"Direct mentions")+" within this group can overlap. "+parts.join(" · "));
      }
      return items.length?'<p class="mix-evidence"><b>'+date(day.date)+'</b> · '+items.join(" · ")+'</p>':"";
    }
    function render(){
      const key=mix==="topics"&&!ai.checked?"mentions":mix;
      const label=k=>mix==="areas"?activity[k][0]:k;
      const fields=mix==="topics"?["mentions","inferred"]:[key];
      const names=[...new Set(days.flatMap(d=>fields.flatMap(f=>Object.keys(d[level][f]))))]
        .filter(k=>mix==="areas"?!!activity[k]:mix==="requested"?skillLabel(k):mix==="topics"?!members.has(k):k!=="Other titles");
      const query=search.value.toLowerCase().trim();
      const namesShown=names.filter(k=>[label(k),k,searchTerms[k]||"",...(groupsByTopic[k]||[])].some(s=>s.toLowerCase().includes(query)))
        .sort((a,b)=>count(recent,key,b)-count(recent,key,a)||a.localeCompare(b,"en"));
      const visible=expanded||query?namesShown:namesShown.slice(0,7);
      const heading=dates.map(d=>'<span>'+date(d.date)+'<small>'+fmt(d[level].n)+' open</small></span>').join("");
      const rows=visible.map((k,i)=>{
        const open=selected===k;
        const cells=dates.map(d=>{
          const g=d[level], n=count(g,key,k);
          const shade=n?0.07+0.29*Math.sqrt(n/g.n):0;
          return '<span class="mixcell" style="background:rgba(132,114,252,'+shade+')">'+pct(n,g.n)+'<small>'+jobsLabel(n)+'</small></span>';
        }).join("");
        return '<button class="mixrow" aria-expanded="'+open+'" data-term="'+i+'"><span>'+arrow+label(k)+'</span>'+cells+'</button>'+
          (open?'<div class="mixdetail"><p>'+((mix==="areas"?activity[k][2]:definitions[k])||help[mix])+'</p><div id="attermhistory"></div></div>':"");
      });
      grid.style.setProperty("--columns",dates.length);
      grid.innerHTML=rows.length?'<div class="mixrow mixlabels"><span>'+modes[mix]+'</span>'+heading+'</div>'+rows.join(""):'<p class="sub">No matches for this selection.</p>';
      grid.querySelectorAll("button").forEach(button=>button.onclick=()=>{
        const i=button.dataset.term;
        selected=selected===visible[i]?"":visible[i];
        render();
        grid.querySelectorAll("button")[i].focus({preventScroll:true});
      });
      if(el("termhistory")){
        const holder=el("termhistory");
        const values=days.map(d=>count(d[level],key,selected));
        if(canChart(values)){
          holder.innerHTML='<div class="dailyDetail"><b>Open jobs · '+label(selected)+'</b><span></span></div><div class="graph" tabindex="0" role="slider" aria-label="Open jobs per day"></div><div id="atevidence"></div>';
          countChart(holder.querySelector(".graph"),values,(i,n)=>{
            holder.querySelector(".dailyDetail span").textContent=date(days[i].date)+" · "+fmt(n)+" of "+jobsLabel(days[i][level].n,"open ")+" ("+pct(n,days[i][level].n)+")";
            el("evidence").innerHTML=evidence(days[i]);
          },days,"open ");
        }else if(days.length>dates.length){
          holder.innerHTML='<div class="minidays">'+days.map((d,i)=>'<span>'+date(d.date)+' · '+jobsLabel(values[i])+'</span>').join("")+'</div>'+evidence(days.at(-1));
        }else{
          holder.innerHTML=evidence(days.at(-1))||'<p>'+dates.map((d,i)=>date(d.date)+" · "+fmt(values[i])+" of "+jobsLabel(d[level].n,"open ")).join(" &nbsp; / &nbsp; ")+'</p>';
        }
      }
      more.hidden=!!query||namesShown.length<=7;
      more.innerHTML=(expanded?"Show fewer":"View all "+fmt(namesShown.length)+" "+modes[mix].toLowerCase())+arrow;
      more.setAttribute("aria-expanded",expanded);
    }
    function choose(mode){
      mix=mode;
      buttons.forEach(b=>b.setAttribute("aria-pressed",b.dataset.mix===mix));
      search.placeholder="Search "+modes[mix].toLowerCase();
      el("mixhelp").textContent=help[mix];
      el("estimates").hidden=mix!=="topics";
      search.value="";selected="";expanded=false;render();
    }
    buttons.forEach(b=>b.onclick=()=>choose(b.dataset.mix));
    search.oninput=()=>{selected="";render();};
    more.onclick=()=>{expanded=!expanded;render();};
    ai.onchange=render;
    choose(mix);
  }

  function drawVolume(){
    const container=el("volume");
    const counts=arrivals.map(d=>d.new[level].n);
    const total=sum(counts);
    const note=(days[0]===first?"The first day is our baseline. ":"")+
      "A listing counts as new when we first see it, which can be later than its publication date. New jobs are included in that day’s open total.";
    const chart=canChart(counts)?'<div class="dailyDetail"><b>New jobs by day</b><span id="atreading"></span></div>'+
        '<div class="graph" id="atplot" role="slider" tabindex="0" aria-label="New jobs by first observation"></div>':"";
    const boards=days.some(d=>d.observed&&d.observed.boards!==db.panel)?
      '<details class="coverage"><summary>Coverage on all reporting boards</summary><div class="scroll"><table><thead><tr><th>Date</th><th>Open jobs</th><th>Boards</th></tr></thead><tbody>'+
      days.slice().reverse().map(d=>'<tr><th>'+date(d.date)+'</th><td>'+(d.observed?fmt(d.observed[level]):"—")+'</td><td>'+(d.observed?fmt(d.observed.boards):"—")+'</td></tr>').join("")+'</tbody></table></div></details>':"";
    container.innerHTML='<section class="box counts volume"><div class="row between"><h2 tabindex="-1">Daily counts</h2><span class="smallcaps">'+(level==="junior"?"Junior · ":"")+period+'</span></div>'+
      '<p class="sub">'+note+(days.length<1+(Date.parse(to.value)-Date.parse(from.value))/86400000?" Days without a capture are omitted.":"")+'</p>'+
      chart+dailyTable()+boards+'</section>';
    if(chart)countChart(el("plot"),counts,(i,n)=>{
      el("reading").textContent=date(arrivals[i].date)+" · "+jobsLabel(n,"new ")+" · "+fmt(total)+" in this period";
    });
  }

  // Both the full panel and a title profile use actual observation dates.
  function countChart(plot,values,read,timeline=arrivals,kind="new "){
    const start=Date.parse(timeline[0].date), span=Date.parse(timeline.at(-1).date)-start;
    const max=Math.max(...values);
    const step=Math.max(1,Math.ceil(max/2));
    const low=0, high=step*2;
    const points=timeline.map((d,i)=>({
      x:100*(Date.parse(d.date)-start)/span,
      y:100*(high-values[i])/(high-low),
      // Do not connect observations across unobserved days.
      gap:i>0 && Date.parse(d.date)-Date.parse(timeline[i-1].date)>86400000
    }));
    const line=points.map(({x,y,gap},i)=>(!i||gap?"M":"L")+x+","+y).join(" ");
    const marks=points.map(({x,y,gap},i)=>points.length<40||!i||i===points.length-1||gap||points[i+1].gap?
      '<i style="left:'+x+'%;top:'+y+'%"></i>':"").join("");
    const axis=[high,low+step,low].map((n,i)=>'<div class="gridline" style="top:'+i*50+'%"><span>'+fmt(n)+'</span></div>').join("");
    plot.innerHTML=axis+
      '<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><path d="'+line+'" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linejoin="round" vector-effect="non-scaling-stroke"/></svg>'+marks+
      '<div class="cursor"><i></i></div><div class="row between dates"><span>'+date(timeline[0].date)+'</span><span>'+date(timeline.at(-1).date)+'</span></div>';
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
      plot.setAttribute("aria-valuetext",date(timeline[index].date)+", "+jobsLabel(n,kind));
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
    const target=el("yearpanel");
    const years=db.federal.years, groups=years;
    const total=fmt(sum(years.map(row=>row.n)));
    el("headline").innerHTML='Skills &amp; titles <em>over time.</em>';
    el("subtitle").textContent="Explore "+total+" US federal job postings from January 2022 through November 2026.";
    el("foot").textContent=total+" matching postings · "+fmt(sum(years.map(row=>row.unique)))+" unique US descriptions · USAJOBS";
    // Keep the selected measure, search and expanded row when switching views.
    if(target.childElementCount)return;
    const names=key=>[...new Set(years.flatMap(g=>Object.keys(g[key])))].filter(k=>k!=="Other titles");
    const allTerms=[...new Set([...semanticTopics,"Generative AI","BI tools","Cloud platforms",...names("mentions"),...members])];
    const skills=allTerms.filter(k=>!members.has(k));
    const titles=names("titles").sort((a,b)=>count(years.at(-1),"titles",b)-count(years.at(-1),"titles",a)||a.localeCompare(b,"en"));
    const categories={topics:"Topics",requested:"Skills",titles:"Job titles"};
    let mode="topics", expanded=false, selected="";
    target.innerHTML='<div class="row between archivehead"><h2>Share of postings by year</h2>'+
      '<div class="switch" role="group" aria-label="Measure">'+Object.entries(categories).map(([id,label])=>
        '<button data-mode="'+id+'">'+label+'</button>').join("")+'</div></div>'+
      '<div class="sourcechange"><b>USAJOBS · All levels</b> · This sample covers three federal occupations. Daily tracking began '+date(first.date)+' with a different set of employers.</div>'+
      '<div class="row between controls"><p id="atscope" class="sub"></p>'+
      '<label id="atinference"><input type="checkbox" id="atai" checked> Include AI estimates</label>'+
      '<input type="search" id="atsearch" aria-label="Filter rows" placeholder="Find a topic"></div>'+
      '<div class="matrix years"><span>Select a row for counts</span><span>Federal trend</span>'+
      years.map(r=>'<span>'+r.year+(r===years.at(-1)?"*":"")+'<small>n='+fmt(r.n)+'</small></span>').join("")+
      '</div>'+
      '<div id="atmatrix"></div><button class="link" id="atshow"></button>'+
      '<p class="sub caveat">* January–November 2026. Each line uses its own scale. The small 2025 sample makes its percentages less stable. Zero means no matches in the selected ads.</p>'+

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
    function detail(name){
      const isTitle=mode==="titles", modeled=semanticTopics.includes(name);
      const children=isTitle?[]:groupsByTopic[name]||[];
      const childKey=mode==="requested"?"requested":"mentions";
      const note=isTitle?"Each job counts once under its normalized title.":
        (definitions[name]||"Counts the named skill and its recognized spelling variants.")+
        (modeled?" MiniLM compares passages with examples and counterexamples. AI-only matches are estimates and never count as qualifications.":" Only direct wording counts here.");
      const metrics=isTitle?[["titles","Matching jobs"]]:[["mentions","Named in the ad"],
        ...(modeled?[["inferred","AI only"],["topics","Named or inferred"]]:[]),["requested","As a qualification"]];

      const breakdown=children.length?'<p class="subgroup">'+(mode==="requested"?"Qualifications":"Direct mentions")+' within '+name+' · A job can appear in several rows below. It counts once in the group.</p>'+
        children.map(child=>'<div class="matrix specific"><span>'+child+'</span>'+
          groups.map(g=>'<span>'+fmt(count(g,childKey,child))+'</span>').join("")+'</div>').join(""):"";
      return '<div class="evidence"><p>'+note+'</p><div class="breakdown">'+
        '<div class="matrix"><span>Job counts</span>'+groups.map(g=>'<span>'+g.year+'</span>').join("")+'</div>'+
        metrics.map(([key,label])=>'<div class="matrix '+(key===measure()?"readingnow":"")+'"><span>'+label+'</span>'+
          groups.map(g=>'<span>'+fmt(count(g,key,name))+'</span>').join("")+'</div>').join("")+breakdown+'</div></div>';
    }
    function measure(){return mode==="topics"&&!ai.checked?"mentions":mode;}
    function render(){
      const key=measure(), query=search.value.trim().toLowerCase();
      const labels=(mode==="titles"?titles:skills).slice();
      if(mode!=="topics")labels.sort((a,b)=>count(years.at(-1),key,b)-count(years.at(-1),key,a)||a.localeCompare(b,"en"));
      const matches=k=>[k,...(mode==="titles"?[]:[...(groupsByTopic[k]||[]),searchTerms[k]||""])].some(s=>s.toLowerCase().includes(query));
      const visible=query?labels.filter(matches):labels.slice(0,expanded?labels.length:7);
      const matrix=el("matrix");
      matrix.innerHTML=visible.map((name,i)=>{
        const open=name===selected;
        const shares=years.map(row=>count(row,key,name)/row.n);
        const cells=groups.map(g=>{
          const n=count(g,key,name);
          const help=g.year+" · "+fmt(n)+" of "+fmt(g.n);
          const shade=n?(0.08+0.38*Math.sqrt(n/g.n)):0;
          return '<span title="'+help+'" aria-label="'+help+'"><b style="background:rgba(24,176,168,'+shade+')">'+pct(n,g.n)+'</b></span>';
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
  function comparison(){
    const length=1+(Date.parse(to.value)-Date.parse(from.value))/86400000;
    const prior=db.days.filter(d=>d.new&&d.date>=shift(from.value,-length)&&d.date<from.value);
    const a=combine(prior.map(d=>d.new[level])), b=combine(arrivals.map(d=>d.new[level]));
    const header='<section class="box"><h2>What changed in new jobs?</h2>';
    if(prior.length!==length||arrivals.length!==length||Math.min(a.n,b.n)<20)
      return "";
    const block=key=>{
      const terms=[...new Set([...rank(a[key]),...rank(b[key])])].filter(k=>key==="titles"?k!=="Other titles":skillLabel(k));
      const change=k=>100*(count(b,key,k)/b.n-count(a,key,k)/a.n);
      const rows=terms.sort((x,y)=>Math.abs(change(y))-Math.abs(change(x))).slice(0,6);
      return '<div><div class="smallcaps">'+(key==="titles"?"Job titles":"Requested skills")+'</div>'+rows.map(k=>{
        const diff=change(k);
        return '<div class="shift"><span>'+k+'</span><span>'+pct(count(a,key,k),a.n)+' → '+pct(count(b,key,k),b.n)+'</span><b class="'+(diff<0?'neg':'gain')+'">'+(diff>0?"+":"")+diff.toFixed(1)+' pp</b></div>';
      }).join("")+'</div>';
    };
    return header+'<p class="sub">Largest shifts in percentage points · '+date(prior[0].date)+' – '+date(prior.at(-1).date)+' ('+fmt(a.n)+' new) vs. '+period+' ('+fmt(b.n)+' new)</p><div class="trend">'+block("titles")+block("requested")+'</div></section>';
  }
  function disclosure(name,yes,no,opened,update){
    const button=el(name);
    if(!button)return;
    const show=()=>{button.innerHTML=(opened?no:yes)+arrow;button.setAttribute("aria-expanded",opened);update(opened);};
    button.onclick=()=>{opened=!opened;show();};show();
  }
  function draw(){
    for(const id of views)el(id).setAttribute("aria-pressed",id===view);
    const yearly=view==="yearly";
    for(const id of ["range","results","updated","dailymethod"])el(id).hidden=yearly;
    for(const id of ["years","yearpanel","annualmethod"])el(id).hidden=!yearly;
    const csvLabel=yearly?"Download annual USAJOBS counts as CSV":"Download daily aggregate counts as CSV";
    el("csv").title=csvLabel;
    el("csv").setAttribute("aria-label",csvLabel);
    if(yearly){
      drawArchive();
      return;
    }
    el("foot").textContent=dailyFoot;
    selection();
    for(const id of ["all","junior"])el(id).setAttribute("aria-pressed",id===level);
    const trends=view==="trends";
    el("headline").innerHTML=trends?'Data science <em>day by day.</em>':'Data science, <em>by any name.</em>';
    el("subtitle").textContent=trends?"Compare the titles and skills in open jobs across dates.":"Explore the job titles behind data science work and the skills employers ask for.";
    el("sample").hidden=trends||!hasIntake;
    el("pool").setAttribute("aria-pressed",!onlyNew);
    el("fresh").setAttribute("aria-pressed",onlyNew);
    const target=el("results");
    if(!days.length){
      target.innerHTML='<div class="box empty">No observations in this range. Select different dates.</div>';
      return;
    }
    if(trends){
      target.innerHTML='<section id="atsnapshots" class="box"></section><div id="atvolume"></div>'+comparison();
      drawSnapshots();
      drawVolume();
      return;
    }
    const g=sample;
    if(!g.n){
      const message=onlyNew&&!arrivals.length?"The first observation is a baseline. New listings can only be counted from the next observation.":
        'No '+(onlyNew?"new ":"")+(level==="junior"?"junior ":"")+'jobs matched during '+period+'.';
      target.innerHTML='<div class="box empty">'+message+' Try a longer period or a broader selection.</div>';
      return;
    }
    const conventional=g.titles["Data Scientist"]||0;
    const named=rank(g.titles).filter(t=>t!=="Other titles");
    const duties=rank(g.areas);
    const allText="View all titles";
    const caption=sampleCaption();
    target.innerHTML='<section class="box overview"><div class="facts">'+
      fact(fmt(g.n),onlyNew?"New listings":"Distinct listings","primary")+
      fact(pct(g.n-conventional,g.n),"With a title other than Data Scientist")+
      fact(fmt(named.length),"Recognized job titles")+'</div>'+
      '<p class="basis">'+scopeExplanation()+' <button class="link" id="atdaily">See daily counts →</button></p></section>'+
      (g.n<20?'<div class="notice">Small sample · '+jobsLabel(g.n)+'. Each listing can shift the percentages substantially.</div>':'')+
      '<section class="box mapbox"><div class="row between maptitle"><div><h2>From responsibilities to job titles</h2>'+caption+'</div>'+
      toggle("titles",allText)+'</div><p class="sub" id="atmaphelp">A job can have several responsibilities. Select one to trace its connections or choose a title to see its skills.</p>'+
      '<div id="atmainmap"></div><p class="mapinfo" id="atmapinfo"></p><section id="atadditional" hidden></section><div id="attable"></div></section>'+
      '<section class="box searchguide"><div class="row between"><div><h2>Other titles to search for</h2><p class="sub">Find alternatives to Data Scientist for the work you do.</p></div><select id="attask" aria-label="Find titles by responsibility"></select></div><div class="chips" id="atsuggestions"></div></section>'+
      '<div class="lists"><div class="box"><h2>Skills employers ask for</h2>'+caption+
      '<div class="legend"><span><i style="background:#6655dc"></i>Requested</span><span><i style="background:#c9c4fc"></i>Preferred only</span></div><div id="atskills"></div>'+
      (new Set([...rank(g.requested),...rank(g.preferred)].filter(skillLabel)).size>8?toggle("more","View all skills"):"")+
      '</div><div class="box insights"><div class="inner"><h2>What the work involves</h2>'+caption+'<div style="height:8px"></div>'+
      duties.map(a=>highlight(activity[a][0],activity[a][1],pct(g.areas[a],g.n))).join("")+'</div><div class="highlights">Among jobs that involve “'+activity[duties[0]][0]+'”, <b>'+fmt(g.areas[duties[0]]-(g.links[duties[0]+"|Data Scientist"]||0))+' of '+fmt(g.areas[duties[0]])+'</b> use a title other than Data Scientist.</div></div></div>';
    el("daily").onclick=()=>{
      view="trends";
      draw();
      el("volume").querySelector("h2").focus({preventScroll:true});
      el("volume").scrollIntoView({block:"start"});
    };
    searchGuide(g);
    drawMaps(g);
    el("table").onclick=e=>{
      const button=e.target.closest("button");
      if(button)showProfile(button.textContent,button);
    };
    disclosure("titles",allText,"Hide title list",showTitles,v=>{showTitles=v;el("table").innerHTML=v?table(g):"";});
    disclosure("more","View all skills","Show fewer skills",showSkills,v=>{showSkills=v;el("skills").innerHTML=skills(g);});
    if(!el("more"))el("skills").innerHTML=skills(g);
  }
  for(const id of ["all","junior"])el(id).onclick=()=>{level=id;draw();};
  for(const id of ["pool","fresh"])el(id).onclick=()=>{onlyNew=id==="fresh";draw();};
  for(const id of views)el(id).onclick=()=>{view=id;draw();};
  el("csv").onclick=()=>{
    if(view==="yearly")return el("pastcsv").click();
    const rows=[["from","to","level","sample","measure","label","jobs","share_percent","common_boards"]];
    function append(start,end,kind,g){
      rows.push([start,end,level,kind,"volume","Jobs",g?.n??"","",db.panel]);
      if(!g)return;
      for(const field of [...fields,"topics"])
        for(const name of (field==="topics"?new Set([...rank(g.mentions),...rank(g.inferred)]):rank(g[field]))){
          const n=count(g,field,name);
          rows.push([start,end,level,kind,field,name,n,(100*n/g.n).toFixed(3),db.panel]);
        }
    }
    for(const d of days){
      append(d.date,d.date,"open",d[level]);
      append(d.date,d.date,d.new?"new":"baseline",d.new?.[level]);
    }
    if(days.length&&view==="roles")append(from.value,to.value,onlyNew?"period_new":"period_open_plus_new",sample);
    download(rows,"data-science-"+level+"-"+from.value+"-"+to.value+".csv");
  }
  function download(rows,name){
    const csv=rows.map(row=>row.map(v=>'"'+String(v).replaceAll('"','""')+'"').join(",")).join("\r\n");
    const blob=URL.createObjectURL(new Blob([csv],{type:"text/csv;charset=utf-8"}));
    const a=document.createElement("a");
    a.href=blob;a.download=name;a.click();
    setTimeout(()=>URL.revokeObjectURL(blob),1000);
  }
  setRange(calendarDays<=30?0:30);
}

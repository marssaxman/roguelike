const $ = id => document.getElementById(id);
const {levels,samples,pitch} = data;
const modes = {art:"Artwork", prestige:"Prestige", activity:"Dominant activity", grade:"Wall construction", family:"Flooring family"};
const grades = {rough:"Rough stone", dressed:"Dressed stone", paneling:"Wooden paneling", paper:"Decorative wallpaper"};
const families = {paving:"Stone paving", boards:"Wooden boards"};
const craftsmanship = ["plain","comfortable","extravagant"];
const colors = {
  activity:{cooking:"#d37345", eating:"#ecc15a", reading:"#4f9cc4", writing:"#7066ae",
            sleeping:"#375783", bathing:"#5bcdbd", lounging:"#ce6b93", storage:"#888e61"},
  grade:{rough:"#415cbb", dressed:"#279d96", paneling:"#de7154", paper:"#ffda70"},
  family:{paving:"#6194b6", boards:"#e5a05f"}
};
const ramp = ["#192e62","#235689","#187e92","#2ba590","#8fca88","#e4de89","#fff2b4"];
const chip = color=>`<i class="chip" style="background:${color}"></i>`;
const fmt = n=>n.toFixed(2);
const num = n=>n==null?"—":n.toFixed(3);
const rate = (v,n=1)=>n?(100*v/n).toFixed(1)+"%":"—";
const sum = xs=>xs.reduce((a,b)=>a+b,0);
const mean = xs=>xs.length?sum(xs)/xs.length:null;
const area = r=>r.w*r.h;
const storyName = l=>"Story "+String(l.number).padStart(2,"0");
const cap = s=>s[0].toUpperCase()+s.slice(1);
$("seed").textContent=`Seed ${data.seed}  ·  Decoration variant ${data.variant}`;

for (const l of levels) {
  l.list=Object.values(l.rooms);
  l.mean=mean(l.list.map(r=>r.prestige));
  for (const r of l.list) {
    r.activity=Object.keys(r.mix).reduce((a,b)=>r.mix[a]>=r.mix[b]?a:b);
    r.grade=samples[r.wall].grade;
    r.family=samples[r.floor].family;
    r.links=[];
  }
  for (const {a,b,kind} of l.edges) {
    l.rooms[a].links.push({room:l.rooms[b],kind});
    l.rooms[b].links.push({room:l.rooms[a],kind});
  }
}
const rooms=levels.flatMap(l=>l.list);
let level=null, selected=null, comparing=false, overviewMode="art";
let center, zoom, fitting=true;

function prestigeColor(v) {
  const t=v*(ramp.length-1), i=Math.min(Math.floor(t),ramp.length-2);
  const rgb=[1,3,5].map(k=>{
    const a=parseInt(ramp[i].slice(k,k+2),16), b=parseInt(ramp[i+1].slice(k,k+2),16);
    return Math.round(a+(b-a)*(t-i));
  });
  return `rgb(${rgb})`;
}
function legend(mode) {
  if (mode==="art") return "";
  if (mode==="prestige") return `<span class="key">Prestige <span class="ramp" style="background:linear-gradient(90deg,${ramp})">
    <small>0</small><small>0.25</small><small>0.50</small><small>0.75</small><small>1</small></span></span>`;
  return Object.entries(colors[mode]).map(([k,c])=>`<span>${chip(c)}${grades[k]||families[k]||cap(k)}</span>`).join("");
}

function layers(stage,l) {
  stage.innerHTML=`<img alt="Architecture" src="${l.image}"><img alt="Furniture">
    <svg viewBox="0 0 ${l.size[0]/pitch} ${l.size[1]/pitch}" aria-hidden="true"></svg>`;
}
function draw(stage,l,mode,appearance) {
  const [map,furniture,svg]=stage.children;
  map.hidden=mode!=="art";
  furniture.hidden=map.hidden||!$("furniture").checked;
  if (!furniture.hidden && furniture.dataset.appearance!==appearance) {
    furniture.src=l.furniture[appearance];
    furniture.dataset.appearance=appearance;
  }
  const rect=(r,d,attrs)=>`<rect x="${r.x-d}" y="${r.y-d}" width="${r.w+2*d}" height="${r.h+2*d}" ${attrs}/>`;
  const fill=r=>mode==="prestige"?prestigeColor(r.prestige):colors[mode][r[mode]];
  let art="";
  if (map.hidden) {
    // Tile-wide walls surround the rooms. An open threshold joins both room colors.
    art=`<g fill="#404951">${l.list.map(r=>rect(r,1,"")).join("")}</g>`;
    for (const r of l.list) art+=rect(r,.14,`fill="${fill(r)}"`);
    for (const {a,b,at:[x,y],side,kind} of l.edges) {
      const angle={east:0,south:90,west:180,north:270}[side];
      const mark=kind==="door" ? '<rect x="-.31" y="-.55" width=".62" height="1.1" fill="#ffd079" stroke="#332d28" stroke-width=".1"/>' :
        `<rect x="-.45" y="-.57" width=".48" height="1.14" fill="${fill(l.rooms[a])}"/>
         <rect y="-.57" width=".45" height="1.14" fill="${fill(l.rooms[b])}"/>`;
      art+=`<g transform="translate(${x+.5} ${y+.5}) rotate(${angle})">${mark}</g>`;
    }
  }
  if ($("values").checked) {
    const scale=svg.getScreenCTM().a;
    for (const r of l.list) {
      const size=Math.min(14/scale,r.w/2.7,r.h*.57);
      if (size*scale<10) continue;
      art+=`<text x="${r.x+r.w/2}" y="${r.y+r.h/2}" dy=".34em" text-anchor="middle" font-weight="bold"
        font-size="${size}" fill="white" stroke="#101722" stroke-width="${size*.25}" paint-order="stroke">${fmt(r.prestige)}</text>`;
    }
  }
  if (selected) {
    for (const [w,c] of [[5,"#161622"],[2.5,"#fff1bc"]])
      art+=rect(selected,0,`fill="none" stroke="${c}" stroke-width="${w}" vector-effect="non-scaling-stroke"`);
  }
  svg.innerHTML=art;
}

const pressed=(b,state)=>b.setAttribute("aria-pressed",state);
const previews=levels.map(l=>{
  $("story").add(new Option(storyName(l),l.number));
  const b=document.createElement("button");
  b.className="story";
  b.innerHTML=`<div class="heading"><strong>${storyName(l)}</strong>
    <small>${chip(prestigeColor(l.mean))}Mean ${num(l.mean)}</small></div><div class="mini"></div>`;
  b.title=`${l.list.length} rooms · Mean prestige ${num(l.mean)} · Open story`;
  b.onclick=()=>changeFloor(l);
  $("overview").append(b);
  layers(b.lastElementChild,l);
  return b.lastElementChild;
});

function changeFloor(l) {
  level=l;
  selected=null;
  $("inspector").hidden=true;
  $("overview").hidden=$("modes").hidden=!!l;
  $("work").hidden=$("storyTools").hidden=$("camera").hidden=!l;
  if (l) {
    $("story").value=l.number;
    $("prev").disabled=l===levels[0];
    $("next").disabled=l===levels.at(-1);
    $("storyStats").textContent=`${l.list.length} rooms · Mean ${num(l.mean)}`;
    for (const p of panes) layers(p.stage,l);
    fitting=true;
  }
  render();
}
function layout() {
  if (level) position();
  maps();
}
$("prev").onclick=()=>changeFloor(levels[level.number-2]);
$("next").onclick=()=>changeFloor(levels[level.number]);
$("story").onchange=()=>changeFloor(levels[+$("story").value-1]);
$("back").onclick=()=>changeFloor(null);
$("furniture").onchange=render;
$("values").onchange=maps;
$("plus").onclick=()=>zoomBy(1);
$("minus").onclick=()=>zoomBy(-1);
$("fit").onclick=()=>{fitting=true; layout();};
// Both panes use one camera in native artwork pixels.
function position() {
  const [l,t,r,b]=level.bounds;
  const w=panes[0].viewport.clientWidth, h=panes[0].viewport.clientHeight;
  if (fitting) {
    const fit=Math.min((w-12)/(r-l),(h-12)/(b-t));
    zoom=fit>=1?Math.min(8,Math.floor(fit)):Math.max(.05,fit);
    center=[(l+r)/2,(t+b)/2];
  }
  pressed($("fit"),fitting);
  $("minus").disabled=zoom<=1;
  $("plus").disabled=zoom>=8;
  $("zoom").textContent=zoom>=1?zoom+"×":Math.round(zoom*100)+"%";
  center[0]=Math.max(l,Math.min(r,center[0]));
  center[1]=Math.max(t,Math.min(b,center[1]));
  for (const {stage,viewport} of panes) {
    stage.classList.toggle("reduced",zoom<1);
    const style=stage.style;
    style.left=Math.round(viewport.clientWidth/2-center[0]*zoom)+"px";
    style.top=Math.round(viewport.clientHeight/2-center[1]*zoom)+"px";
    style.width=level.size[0]*zoom+"px";
    style.height=level.size[1]*zoom+"px";
  }
}
function watchSize() {
  const observer=new ResizeObserver(layout);
  observer.observe(panes[0].viewport);
  observer.observe(previews[0]);
}
function zoomBy(direction, x=0, y=0) {
  const next = Math.max(1,Math.min(8,Math.floor(zoom)+direction));
  if ((direction<0 && zoom<=1) || next===zoom) return;
  center = [center[0]+x*(1/zoom-1/next), center[1]+y*(1/zoom-1/next)];
  fitting = false;
  zoom = next;
  layout();
}
function gestures(viewport) {
  viewport.onwheel = e=>{
    if (e.ctrlKey || !e.deltaY) return;
    e.preventDefault();
    const rect = viewport.getBoundingClientRect();
    zoomBy(-Math.sign(e.deltaY),e.clientX-rect.left-rect.width/2,e.clientY-rect.top-rect.height/2);
  };
  let start;
  viewport.onpointerdown = e=>{
    if (e.button!==0) return;
    viewport.setPointerCapture(e.pointerId);
    start = {x:e.clientX,y:e.clientY,center:[...center],moved:false};
  };
  viewport.onpointermove = e=>{
    if (!start) return;
    const dx=e.clientX-start.x, dy=e.clientY-start.y;
    if (!start.moved && Math.hypot(dx,dy)<4) return;
    start.moved=true;
    fitting=false;
    center = [start.center[0]-dx/zoom,start.center[1]-dy/zoom];
    position();
  };
  viewport.onpointerup = e=>{
    if (start && !start.moved) {
      const rect = viewport.firstElementChild.getBoundingClientRect();
      const x=Math.floor((e.clientX-rect.left)/zoom/data.pitch), y=Math.floor((e.clientY-rect.top)/zoom/data.pitch);
      const room=level.list.find(r=>x>=r.x && y>=r.y && x<r.x+r.w && y<r.y+r.h);
      selectRoom(room);
    }
    start=null;
  };
  viewport.onpointercancel = ()=>{ start=null; };
}

function table(head,rows) {
  return "<table><thead><tr>"+head.map(h=>"<th>"+h+"</th>").join("")+"</tr></thead><tbody>"+
    rows.map(row=>"<tr>"+row.map(x=>"<td>"+x+"</td>").join("")+"</tr>").join("")+"</tbody></table>";
}
function sample(key) {
  const s=samples[key];
  return `<div class="finish"><img src="${s.image}" alt="${key}"><div><small>${families[s.family]||grades[s.grade]}</small>
    <strong>${s.name}</strong><small>${key}</small></div></div>`;
}
function craftCounts(groups,byObject) {
  return craftsmanship.map(grade=>sum(groups.filter(g=>g.grade===grade).map(g=>byObject?g.kinds.length:1)));
}
function furnishings(groups) {
  if (!groups.length) return "<p>No furnishings</p>";
  const counts=craftCounts(groups,true);
  const totals=craftsmanship.map((g,i)=>`${counts[i]} ${g}`).join(" · ");
  const rows=groups.map(({kinds,grade,size})=>{
    const pieces=[...new Set(kinds)].map(kind=>{
      const n=kinds.filter(k=>k===kind).length;
      return cap(kind)+(kind===kinds[0] && size?" "+size:"")+(n>1?" ×"+n:"");
    });
    return [pieces.join(" + "),cap(grade)];
  });
  return `<p>${totals}</p>${table(["Piece or set","Grade"],rows)}`;
}
function selectRoom(r,follow=false) {
  selected=r;
  if (r && !fitting && (follow || $("inspector").hidden)) center=[pitch*(r.x+r.w/2),pitch*(r.y+r.h/2)];
  $("inspector").hidden=!r;
  layout();
  if (!r) return;
  $("roomName").textContent=`${storyName(level)} · Room ${r.id}`;
  inspect(r);
  $("inspector").scrollTop=0;
}
$("close").onclick=()=>selectRoom(null);
$("inspection").onclick=e=>{
  const button=e.target.closest("[data-go]");
  if (button) selectRoom(level.rooms[button.dataset.go],true);
};
function roomHeading(r) {
  return `<div class="heading"><span>${area(r)} tiles</span><span>${chip(prestigeColor(r.prestige))}Prestige <b>${num(r.prestige)}</b></span></div>`;
}
function activityMix(r) {
  const mix=Object.entries(r.mix).filter(([,v])=>v>0).sort((a,b)=>b[1]-a[1]).map(([a,v])=>
    `<span>${chip(colors.activity[a])}${cap(a)} ${v<.0005?"&lt;0.1%":rate(v)}</span>`).join("");
  return `<h3>Intended activities</h3><div class="mix">${mix||"None"}</div>`;
}
function connections(r) {
  const links=r.links.map(({room,kind})=>{
    const same=["floor","wall"].filter(k=>room[k]===r[k]);
    return `<button class="link" data-go="${room.id}"><span>Room ${room.id} · ${kind==="door"?"Door":"Open passage"}<br>
      <small>Prestige ${num(room.prestige)}</small></span><small>${same.length?"Same "+same.join(" & "):"No match"} ↗</small></button>`;
  });
  return `<h3>Connections</h3>${links.join("")||"None"}`;
}

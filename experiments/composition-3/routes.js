// A shared pair of protected endpoints. Use the same cardinal tie order on both views.
let routeMode=false, points=[], paths=[];
function walkPath(view,start,end){
  const s=scene(), open=new Set(view.clear), parent=new Map([[start,null]]), queue=[start];
  for(let i=0;i<queue.length;i++){
    const p=queue[i];
    if(p===end)break;
    for(const q of [p-s.w,p+1,p+s.w,p-1]){
      if(!open.has(q)||parent.has(q))continue;
      if(Math.abs(q-p)===1&&Math.floor(q/s.w)!==Math.floor(p/s.w))continue;
      parent.set(q,p);queue.push(q);
    }
  }
  const path=[];
  if(parent.has(end))for(let p=end;p!==null;p=parent.get(p))path.push(p);
  return path.reverse();
}
function toggleRoute(){
  routeMode=!routeMode;
  press("route",routeMode);
  points=[];paths=[];
  if(routeMode){access=true;press("access",true)}
  el("hover").textContent=routeMode?"Pick two amber positions.":"Point at a furnishing to inspect it. Drag to pan.";
  draw();
}
function endpoint(n){
  if(!scene().protected.includes(n))return;
  if(points.length===2)points=[];
  if(points.includes(n))return;
  points.push(n);
  paths=points.length===2?scene().views.map(v=>walkPath(v,...points)):[];
  draw();
}
function drawRoute(ctx,i,left,top){
  if(!routeMode)return;
  const s=scene(),path=paths[i]||[];
  const x=n=>left+(n%s.w+.5)*cell,y=n=>top+(Math.floor(n/s.w)+.5)*cell;
  ctx.save();
  ctx.lineJoin="round";ctx.lineCap="round";
  if(path.length){
    ctx.beginPath();ctx.moveTo(x(path[0]),y(path[0]));
    for(const n of path.slice(1))ctx.lineTo(x(n),y(n));
    ctx.lineWidth=Math.max(3,cell*.24);ctx.strokeStyle="#202630";ctx.stroke();
    ctx.lineWidth=Math.max(1,cell*.13);ctx.strokeStyle="#fff3b7";ctx.stroke();
  }
  for(const n of points){
    ctx.beginPath();ctx.arc(x(n),y(n),Math.max(2,cell*.29),0,Math.PI*2);
    ctx.fillStyle="#fff3b7";ctx.fill();ctx.strokeStyle="#202630";ctx.lineWidth=2;ctx.stroke();
  }
  ctx.restore();
  panels[i].fig.querySelector("figcaption").textContent=String(i+1)+(path.length?" · "+(path.length-1)+" steps":"");
}
el("route").onclick=toggleRoute;
panels.forEach(({canvas})=>{
  let start=null;
  canvas.addEventListener("pointerdown",e=>{start=[e.clientX,e.clientY]});
  canvas.addEventListener("pointerup",e=>{
    if(!routeMode||!start||Math.hypot(e.clientX-start[0],e.clientY-start[1])>4)return;
    const [x,y]=local(canvas,e),s=scene();
    const tx=Math.floor(x/cell+center[0]),ty=Math.floor(y/cell+center[1]);
    if(tx>=0&&tx<s.w&&ty>=0&&ty<s.h)endpoint(ty*s.w+tx);
  });
});

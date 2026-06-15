/* ============================================================
   Kawan Lama — Smart e-Factory · shared live-data engine
   Defensive: each section only updates if its nodes exist,
   so the same script powers all three pages.
   ============================================================ */
(function(){
  const $ = s => document.querySelector(s);
  const rnd=(a,b)=>a+Math.random()*(b-a);
  const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
  const pad=n=>String(n).padStart(2,'0');
  const cssv=n=>getComputedStyle(document.documentElement).getPropertyValue(n).trim();

  /* ---------- Machine roster ---------- */
  const MACHINES=[
    {n:'Mazak Integrex i-200S', t:'5-Axis Mill-Turn',      s:'run', rh:152.6, ax:'5 Axis',      kw:18.7, ut:86, parts:64},
    {n:'Mazak VCN-530C',        t:'Vertical Machining',     s:'sb',  rh:86.3,  ax:'3 Axis',      kw:6.2,  ut:54, parts:38},
    {n:'GUT Feeler GV-403',     t:'Vertical Machining',     s:'run', rh:124.8, ax:'3 Axis',      kw:9.4,  ut:81, parts:248},
    {n:'Mitutoyo Crysta-Apex S',t:'Coordinate Measuring',   s:'run', rh:98.5,  ax:'CMM 3 Axis',  kw:1.8,  ut:73, parts:248},
    {n:'FANUC Robot Cell',      t:'Articulated Robot',      s:'run', rh:210.4, ax:'6 Axis Robot', kw:7.5,  ut:88, parts:0},
    {n:'TruBend 5170',          t:'Press Brake',            s:'sb',  rh:64.1,  ax:'\u2014',       kw:5.4,  ut:41, parts:120},
    {n:'Panasonic Welding Cell',t:'Robotic Welding',        s:'off', rh:0.0,   ax:'6 Axis Robot', kw:0.0,  ut:0,  parts:0},
    {n:'PUDU AMR T300',         t:'Autonomous Mobile Robot',s:'run', rh:72.3,  ax:'\u2014',       kw:1.2,  ut:67, parts:0},
    {n:'Packaging Machine',     t:'Auto Packaging',         s:'sb',  rh:45.7,  ax:'\u2014',       kw:1.6,  ut:33, parts:96},
  ];
  const SLAB={run:'Running',sb:'Standby',off:'Off'};
  const nowHM=(off=0)=>{const d=new Date(Date.now()-off*1000);return pad(d.getHours())+':'+pad(d.getMinutes())+':'+pad(d.getSeconds());};

  /* ---------- Compact table (dashboard removed; list page only) ---------- */
  function renderTable(){
    const tb=$('#mtable'); if(!tb) return;
    const detailed = tb.getAttribute('data-detail')==='1';
    tb.innerHTML=MACHINES.map((m,i)=>{
      if(detailed){
        return `<tr>
          <td class="idx">${pad(i+1)}</td>
          <td class="name">${m.n}<div class="sub">${m.t}</div></td>
          <td class="c"><span class="badge ${m.s}"><span class="bd"></span>${SLAB[m.s]}</span></td>
          <td>${m.ax}</td>
          <td class="r val">${m.rh.toFixed(1)}</td>
          <td><div class="util"><div class="ut-bar"><i style="width:${m.ut}%;background:${m.s==='off'?'var(--muted-2)':m.ut>70?'var(--green)':m.ut>40?'var(--amber)':'var(--off)'}"></i></div><span class="ut-v">${m.ut}%</span></div></td>
          <td class="r val">${m.parts||'\u2014'}</td>
          <td class="r val">${m.kw.toFixed(1)}</td>
          <td class="r val" style="color:var(--muted)">${nowHM(2+i)}</td>
        </tr>`;
      }
      return `<tr>
        <td class="idx">${pad(i+1)}</td>
        <td class="name">${m.n}</td>
        <td class="c"><span class="badge ${m.s}"><span class="bd"></span>${SLAB[m.s]}</span></td>
        <td class="r val">${m.rh.toFixed(1)}</td>
        <td>${m.ax}</td>
        <td class="r val">${m.kw.toFixed(1)}</td>
        <td class="r val" style="color:var(--muted)">${nowHM(2+i)}</td>
      </tr>`;
    }).join('');
  }

  /* ---------- OEE ---------- */
  const OEE={A:88.2,P:85.1,Q:83.1, ok:219, ng:29};
  const RING_R=58, C=2*Math.PI*RING_R;
  const trend=[]; (function(){let v=42;for(let i=0;i<26;i++){v=clamp(v+rnd(-3,6)-(i>18?2:0),38,86);trend.push(v);}})();
  const colorOEE=p=>p>=80?cssv('--green'):p>=60?cssv('--amber'):cssv('--off');

  function smoothPath(pts,w,h,pad){
    const n=pts.length, sx=(w-pad*2)/(n-1);
    const X=i=>pad+i*sx, Y=v=>h-pad-(v/100)*(h-pad*1.6);
    let d=`M ${X(0)} ${Y(pts[0])}`;
    for(let i=1;i<n;i++){const x0=X(i-1),y0=Y(pts[i-1]),x1=X(i),y1=Y(pts[i]);const cx=(x0+x1)/2;d+=` C ${cx} ${y0} ${cx} ${y1} ${x1} ${y1}`;}
    return {d, lastX:X(n-1), lastY:Y(pts[n-1]), baseY:h-pad};
  }
  function drawTrend(){
    const svg=$('#oee-trend'); if(!svg) return;
    const w=320,h=200,pd=16;
    const {d,lastX,lastY,baseY}=smoothPath(trend,w,h,pd);
    let grid='';
    for(let g=0;g<=4;g++){const y=pd+(g/4)*(h-pd-pd*0.6);grid+=`<line x1="${pd}" y1="${y}" x2="${w-pd}" y2="${y}" stroke="rgba(255,255,255,.05)" stroke-width="1"/>`;}
    svg.innerHTML=`<defs><linearGradient id="tg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="rgba(52,195,107,.30)"/><stop offset="1" stop-color="rgba(52,195,107,0)"/></linearGradient></defs>
      ${grid}
      <path d="${d} L ${lastX} ${baseY} L ${pd} ${baseY} Z" fill="url(#tg)"/>
      <path d="${d}" fill="none" stroke="var(--green)" stroke-width="2.4" stroke-linejoin="round"/>
      <circle cx="${lastX}" cy="${lastY}" r="3.6" fill="var(--green)"/>
      <circle cx="${lastX}" cy="${lastY}" r="6.5" fill="none" stroke="rgba(52,195,107,.4)"/>`;
  }
  function setApq(){
    const ring=$('#oee-ring'); if(!ring) return;
    const oee=OEE.A*OEE.P*OEE.Q/10000;
    ring.style.strokeDasharray=C; ring.style.strokeDashoffset=C*(1-oee/100);
    ring.setAttribute('stroke',colorOEE(oee));
    const set=(id,html)=>{const e=$(id);if(e)e.innerHTML=html;};
    const txt=(id,t)=>{const e=$(id);if(e)e.textContent=t;};
    set('#oee-val',oee.toFixed(1)+'<i class="pct">%</i>');
    txt('#p-a',OEE.A.toFixed(1)+'%'); if($('#b-a'))$('#b-a').style.width=OEE.A+'%';
    txt('#p-p',OEE.P.toFixed(1)+'%'); if($('#b-p'))$('#b-p').style.width=OEE.P+'%';
    txt('#p-q',OEE.Q.toFixed(1)+'%'); if($('#b-q'))$('#b-q').style.width=OEE.Q+'%';
    const total=OEE.ok+OEE.ng, rate=total?OEE.ok/total*100:0;
    set('#ok-parts',OEE.ok+' <small>pcs</small>');
    set('#ng-parts',OEE.ng+' <small>pcs</small>');
    txt('#ok-rate',rate.toFixed(1)+'%');
    txt('#tot-parts',total); txt('#f-ok',OEE.ok); txt('#f-ng',OEE.ng); txt('#f-rate',rate.toFixed(1)+'%');
  }

  /* ---------- Energy bar charts ---------- */
  const gen=(n,lo,hi)=>{const a=[];let v=(lo+hi)/2;for(let i=0;i<n;i++){v=clamp(v+rnd(-12,14)+(i>4&&i<9?6:0),lo,hi);a.push(v);}return a;};
  const AREAS={a1:{c:'var(--red)',bars:gen(14,30,90)},a2:{c:'var(--steel)',bars:gen(14,35,100)},a3:{c:'#8A92A0',bars:gen(14,25,80)}};
  function drawBars(id,obj){
    const svg=document.getElementById(id); if(!svg) return;
    const w=200,h=90,n=obj.bars.length,gap=4,bw=(w-(n+1)*gap)/n,max=Math.max(...obj.bars)*1.1;
    let r='';
    for(let i=0;i<n;i++){const bh=(obj.bars[i]/max)*(h-10);const x=gap+i*(bw+gap);const y=h-bh;
      r+=`<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${bw.toFixed(1)}" height="${bh.toFixed(1)}" rx="1.5" fill="${obj.c}" opacity="${(0.55+0.45*(obj.bars[i]/max)).toFixed(2)}"/>`;}
    svg.innerHTML=r;
  }
  /* energy day trend (area) */
  const etrend=gen(24,120,300);
  function drawEnergyTrend(){
    const svg=$('#e-trend'); if(!svg) return;
    const w=900,h=240,pd=18;
    const {d,lastX,lastY,baseY}=smoothPath(etrend.map(v=>v/3.2),w,h,pd);
    let grid='';
    for(let g=0;g<=4;g++){const y=pd+(g/4)*(h-pd-pd*0.6);grid+=`<line x1="${pd}" y1="${y}" x2="${w-pd}" y2="${y}" stroke="rgba(255,255,255,.05)"/>`;}
    svg.innerHTML=`<defs><linearGradient id="eg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="rgba(226,35,26,.28)"/><stop offset="1" stop-color="rgba(226,35,26,0)"/></linearGradient></defs>
      ${grid}
      <path d="${d} L ${lastX} ${baseY} L ${pd} ${baseY} Z" fill="url(#eg)"/>
      <path d="${d}" fill="none" stroke="var(--red)" stroke-width="2.4" stroke-linejoin="round"/>
      <circle cx="${lastX}" cy="${lastY}" r="3.6" fill="var(--red)"/>`;
  }

  /* ---------- clock ---------- */
  function tickClock(){
    const d=new Date();
    const MON=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
    const hm=pad(d.getHours())+':'+pad(d.getMinutes())+':'+pad(d.getSeconds());
    const c=$('#clock'); if(c)c.textContent=hm;
    const dd=$('#date'); if(dd)dd.textContent=d.getDate()+' '+MON[d.getMonth()]+' '+d.getFullYear();
    const fu=$('#ft-update'); if(fu)fu.textContent=hm;
  }

  /* ---------- energy state ---------- */
  const E={today:256.4,peak:78.6,a1:85.6,a2:98.2,a3:72.6};
  function tickData(){
    if(window.DASH && window.DASH.live===false) return;
    const txt=(id,t)=>{const e=$(id);if(e)e.textContent=t;};
    OEE.A=clamp(OEE.A+rnd(-0.6,0.6),82,93);
    OEE.P=clamp(OEE.P+rnd(-0.7,0.7),80,92);
    OEE.Q=clamp(OEE.Q+rnd(-0.5,0.5),80,93);
    if(Math.random()<0.4){OEE.ok++; if(Math.random()<0.12)OEE.ng++;}
    setApq();
    const oee=OEE.A*OEE.P*OEE.Q/10000;
    if(Math.random()<0.5){trend.push(clamp(oee+rnd(-3,3),40,92));trend.shift();drawTrend();}
    E.today=clamp(E.today+rnd(-1.5,2),180,360); txt('#e-today',E.today.toFixed(1));
    E.peak=clamp(E.peak+rnd(-1,1),60,95); txt('#e-peak',E.peak.toFixed(1));
    E.a1=clamp(E.a1+rnd(-2,2),60,110); txt('#a1-v',E.a1.toFixed(1));
    E.a2=clamp(E.a2+rnd(-2,2),70,125); txt('#a2-v',E.a2.toFixed(1));
    E.a3=clamp(E.a3+rnd(-2,2),50,100); txt('#a3-v',E.a3.toFixed(1));
    if(Math.random()<0.5){for(const k of ['a1','a2','a3']){AREAS[k].bars.push(clamp(AREAS[k].bars.at(-1)+rnd(-12,14),20,110));AREAS[k].bars.shift();}
      drawBars('a1-chart',AREAS.a1);drawBars('a2-chart',AREAS.a2);drawBars('a3-chart',AREAS.a3);}
    if(Math.random()<0.4){etrend.push(clamp(etrend.at(-1)+rnd(-18,20),120,300));etrend.shift();drawEnergyTrend();}
  }

  /* ---------- boot ---------- */
  window.DASH=window.DASH||{live:true};
  renderTable();
  setApq(); drawTrend();
  drawBars('a1-chart',AREAS.a1);drawBars('a2-chart',AREAS.a2);drawBars('a3-chart',AREAS.a3);
  drawEnergyTrend();
  tickClock(); setInterval(tickClock,1000);
  setInterval(tickData,1500);

  /* stage auto-fit (shared) — robust against transient 0-size viewport */
  const stage=document.getElementById('stage');
  if(stage){
    const fit=()=>{
      const w=window.innerWidth||document.documentElement.clientWidth;
      const h=window.innerHeight||document.documentElement.clientHeight;
      if(!w||!h){ requestAnimationFrame(fit); return; }
      const s=Math.min(w/1920, h/1080);
      if(s<=0){ requestAnimationFrame(fit); return; }
      stage.style.transform='translate(-50%,-50%) scale('+s+')';
    };
    addEventListener('resize',fit);
    addEventListener('load',fit);
    requestAnimationFrame(fit);
    requestAnimationFrame(()=>requestAnimationFrame(fit));
    setTimeout(fit,120); setTimeout(fit,400);
    fit();
  }
})();

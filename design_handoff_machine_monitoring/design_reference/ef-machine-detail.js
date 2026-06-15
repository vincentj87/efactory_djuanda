/* ============================================================
   Kawan Lama — Smart e-Factory · Machine Detail data + render
   Reads ?m=<slug>, renders an adaptive detail view by machine kind.
   ============================================================ */
(function(){
  const $ = s => document.querySelector(s);
  const rnd=(a,b)=>a+Math.random()*(b-a);
  const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
  const pad=n=>String(n).padStart(2,'0');

  const IC={
    mill:`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><rect x="4" y="13" width="16" height="7" rx="1"/><path d="M12 13V7M9 4h6M12 7l-2-3M12 7l2-3"/></svg>`,
    robot:`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M5 21h6M7 21v-5l8-6"/><rect x="13" y="7" width="6" height="4" rx="1" transform="rotate(36 16 9)"/><circle cx="7" cy="16" r="1.6"/></svg>`,
    cmm:`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M4 6h16M5 6v12M19 6v12M4 18h16M12 6v7"/><circle cx="12" cy="15" r="1.6"/></svg>`,
    press:`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M4 5h16M7 5v5l5 3 5-3V5M4 20h16"/></svg>`,
    pack:`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M3 8l9-4 9 4-9 4-9-4zM3 8v8l9 4 9-4V8M12 12v8"/></svg>`,
    amr:`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><rect x="3" y="8" width="18" height="7" rx="1.5"/><circle cx="8" cy="18" r="1.8"/><circle cx="16" cy="18" r="1.8"/></svg>`,
  };

  const M = {
    'mazak-integrex':{name:'Mazak Integrex i-200S',type:'5-Axis Mill-Turn Center',kind:'cnc',icon:'mill',status:'run',
      zone:'Demo Hall · Bay 1',rh:152.6,ut:86,kw:18.7,
      cnc:{prog:'O2208',part:'KLS-5521',tool:'T07 · D16 End Mill',rpm:6200,rpmMax:12000,feed:1850,ovr:100,
           ax:{X:212.418,Y:-64.330,Z:-128.905,B:42.6,C:118.2}},
      oee:{A:90.4,P:88.1,Q:96.2}, out:{good:64,total:67}},
    'mazak-vcn530':{name:'Mazak VCN-530C',type:'Vertical Machining Center',kind:'cnc',icon:'mill',status:'sb',
      zone:'Demo Hall · Bay 2',rh:86.3,ut:54,kw:6.2,
      cnc:{prog:'O1145',part:'KLS-3390',tool:'T03 · D10 Drill',rpm:0,rpmMax:10000,feed:0,ovr:100,
           ax:{X:0.000,Y:0.000,Z:-12.500}},
      oee:{A:74.0,P:79.5,Q:95.0}, out:{good:38,total:40}},
    'gut-feeler':{name:'GUT Feeler GV-403',type:'Vertical Machining Center',kind:'cnc',icon:'mill',status:'run',focus:true,
      zone:'Demo Hall · Center',rh:124.8,ut:81,kw:9.4,
      cnc:{prog:'O0457',part:'KLS-3041',tool:'T05 · D12 End Mill',rpm:8540,rpmMax:12000,feed:1200,ovr:100,
           ax:{X:152.340,Y:-88.215,Z:-45.120}},
      oee:{A:88.2,P:85.1,Q:83.1}, out:{good:219,total:248}, cmm:'Mitutoyo Crysta-Apex S'},
    'fanuc-robot':{name:'FANUC Robot Cell',type:'M-20iD/35 · 6-Axis Articulated',kind:'robot',icon:'robot',status:'run',
      zone:'Demo Hall · Bay 4',rh:210.4,ut:88,kw:7.5,
      robot:{mode:'AUTO',prog:'PICKPLACE_03',cycle:11.4,payload:18.4,payloadMax:35,reach:1.81,speedPct:72,cycles:1284,
             ax:{J1:42.0,J2:-18.5,J3:24.6,J4:0.0,J5:62.4,J6:-90.0}}},
    'mitutoyo-cmm':{name:'Mitutoyo Crysta-Apex S',type:'CNC Coordinate Measuring Machine',kind:'cmm',icon:'cmm',status:'run',
      zone:'R. Lab · Mitutoyo',rh:98.5,ut:73,kw:1.8,
      cmm:{feat:'Ø42 H7 Bore',part:'KLS-3041',nom:42.000,act:42.006,tolHi:0.025,tolLo:0,today:128,passRate:97.6,
           dims:[['Ø42 H7 Bore',42.000,42.006,0.025,0],['Face Flatness',0.000,0.004,0.010,0],['Pos. X',60.000,60.013,0.020,-0.020],['Pos. Y',45.000,44.994,0.020,-0.020]]}},
    'trubend':{name:'TRUMPF TruBend 5170',type:'Press Brake · 170 ton',kind:'press',icon:'press',status:'sb',
      zone:'Demo Hall · Bay 5',rh:64.1,ut:41,kw:5.4,
      press:{prog:'BEND_A14',part:'Bracket 2mm',tonnage:0,tonMax:170,angle:90.0,bends:4,bendDone:0,bentToday:120,strokes:8420}},
    'panasonic-weld':{name:'Panasonic Welding Cell',type:'TAWERS · 6-Axis Robotic Welding',kind:'robot',icon:'robot',status:'off',
      zone:'Demo Hall · Bay 6',rh:0.0,ut:0,kw:0.0,
      robot:{mode:'OFF',prog:'—',cycle:0,payload:0,payloadMax:6,reach:1.37,speedPct:0,cycles:0,
             ax:{J1:0,J2:0,J3:0,J4:0,J5:0,J6:0}}},
    'packaging':{name:'Auto Packaging Machine',type:'Carton Erect & Seal Line',kind:'pack',icon:'pack',status:'sb',
      zone:'Demo Hall · Bay 8',rh:45.7,ut:33,kw:1.6,
      pack:{rate:0,rateMax:42,today:96,target:240,jamRate:0.4,sealTemp:148}},
    'pudu-amr':{name:'PUDU AMR T300',type:'Autonomous Mobile Robot',kind:'amr',icon:'amr',status:'run',
      zone:'Floor-wide · In Transit',rh:72.3,ut:67,kw:1.2,
      amr:{battery:78,speed:1.1,speedMax:1.5,payload:120,payloadMax:300,mission:'WH → Bay 4',missions:46,dist:14.8}},
  };

  const SLAB={run:'Running',sb:'Standby',off:'Off'};
  const params=new URLSearchParams(location.search);
  const slug=params.get('m')||'gut-feeler';
  const d=M[slug]||M['gut-feeler'];

  /* ----- header / identity ----- */
  document.title='Kawan Lama — '+d.name;
  $('#md-name').textContent=d.name;
  $('#md-type').textContent=d.type;
  $('#md-zone').textContent=d.zone;
  $('#md-icon').innerHTML=IC[d.icon];
  const stEl=$('#md-status');
  stEl.className='md-badge '+d.status;
  stEl.innerHTML='<span class="bd"></span>'+SLAB[d.status];
  document.getElementById('stage').setAttribute('data-mstatus',d.status);

  /* ----- stat tiles ----- */
  function tile(l,v,u){return `<div class="md-tile"><span class="l">${l}</span><span class="v">${v}${u?`<small>${u}</small>`:''}</span></div>`;}
  let tiles=[
    tile('Run Hours', d.rh.toFixed(1),'h'),
    tile('Utilization', d.ut,'%'),
    tile('Power Draw', d.kw.toFixed(1),'kW'),
  ];
  if(d.kind==='cnc') tiles.push(tile('Good / Total', d.out.good,'/ '+d.out.total));
  else if(d.kind==='cmm') tiles.push(tile('Measured Today', d.cmm.today,'pcs'));
  else if(d.kind==='robot') tiles.push(tile('Cycles Today', d.robot.cycles,''));
  else if(d.kind==='press') tiles.push(tile('Parts Bent', d.press.bentToday,'pcs'));
  else if(d.kind==='pack') tiles.push(tile('Packed Today', d.pack.today,'pcs'));
  else if(d.kind==='amr') tiles.push(tile('Battery', d.amr.battery,'%'));
  $('#md-tiles').innerHTML=tiles.join('');

  /* ----- gauges / DRO helpers ----- */
  const C=2*Math.PI*54;
  function ringSVG(id,color){return `<svg viewBox="0 0 130 130"><circle cx="65" cy="65" r="54" fill="none" stroke="var(--inset)" stroke-width="12"/><circle id="${id}" cx="65" cy="65" r="54" fill="none" stroke="${color}" stroke-width="12" stroke-linecap="round"/></svg>`;}

  /* ----- primary panel by kind ----- */
  const prim=$('#md-primary');
  const sec=$('#md-secondary');

  if(d.kind==='cnc'){
    const c=d.cnc;
    const axes=Object.entries(c.ax);
    prim.innerHTML=`
      <div class="md-phead">Live CNC Operation</div>
      <div class="cnc-grid">
        <div class="dro">
          ${axes.map(([k,v])=>`<div class="dro-row"><span class="dro-ax ${k.toLowerCase()}">${k}</span><span class="dro-val" data-ax="${k}">${(v>=0?'+':'')+(Math.abs(v)<1000?v.toFixed(3):v.toFixed(1))}</span><span class="dro-unit">${(k==='B'||k==='C')?'deg':'mm'}</span></div>`).join('')}
        </div>
        <div class="cnc-right">
          <div class="spindle-box">
            <div class="sb-top"><span class="sb-l">Spindle Speed</span><span class="sb-load">Load <b data-spload>62</b>%</span></div>
            <div class="sb-rpm"><span data-rpm>${c.rpm.toLocaleString()}</span><small>rpm</small></div>
            <div class="sb-bar"><i data-rpmbar style="width:${(c.rpm/c.rpmMax*100).toFixed(0)}%"></i></div>
          </div>
          <div class="kv2">
            <div class="kv"><span class="l">Program</span><span class="v">${c.prog}</span></div>
            <div class="kv"><span class="l">Part No.</span><span class="v">${c.part}</span></div>
            <div class="kv"><span class="l">Active Tool</span><span class="v">${c.tool}</span></div>
            <div class="kv"><span class="l">Feed Rate</span><span class="v"><span data-feed>${c.feed.toLocaleString()}</span> mm/min</span></div>
          </div>
        </div>
      </div>`;
    // secondary = OEE
    const oee=d.oee.A*d.oee.P*d.oee.Q/10000;
    sec.innerHTML=`
      <div class="md-phead">OEE${d.cmm?` · Quality from ${d.cmm}`:''}</div>
      <div class="oee-mini">
        <div class="donut">${ringSVG('md-oee', oee>=80?'var(--green)':oee>=60?'var(--amber)':'var(--off)')}<div class="ctr"><span class="v">${oee.toFixed(1)}<i class="pct">%</i></span><span class="l">OEE</span></div></div>
        <div class="apq">
          <div class="row tt-a"><div class="top"><span class="k">Availability</span><span class="p">${d.oee.A.toFixed(1)}%</span></div><div class="bar"><i style="width:${d.oee.A}%"></i></div></div>
          <div class="row tt-p"><div class="top"><span class="k">Performance</span><span class="p">${d.oee.P.toFixed(1)}%</span></div><div class="bar"><i style="width:${d.oee.P}%"></i></div></div>
          <div class="row tt-q"><div class="top"><span class="k">Quality</span><span class="p">${d.oee.Q.toFixed(1)}%</span></div><div class="bar"><i style="width:${d.oee.Q}%"></i></div></div>
        </div>
      </div>`;
    const ring=document.getElementById('md-oee'); ring.style.strokeDasharray=C; ring.style.strokeDashoffset=C*(1-oee/100);
    // live wiggle
    if(d.status==='run'){
      setInterval(()=>{
        if(window.DASH&&window.DASH.live===false)return;
        prim.querySelectorAll('[data-ax]').forEach(el=>{const k=el.getAttribute('data-ax');let v=c.ax[k]+rnd(-6,6);c.ax[k]=v;el.textContent=(v>=0?'+':'')+(Math.abs(v)<1000?v.toFixed(3):v.toFixed(1));});
        const rpm=clamp(c.rpm+rnd(-300,300),c.rpmMax*0.5,c.rpmMax*0.85);c.rpm=rpm;
        const re=prim.querySelector('[data-rpm]'); if(re)re.textContent=Math.round(rpm).toLocaleString();
        const rb=prim.querySelector('[data-rpmbar]'); if(rb)rb.style.width=(rpm/c.rpmMax*100).toFixed(0)+'%';
        const ld=prim.querySelector('[data-spload]'); if(ld)ld.textContent=Math.round(clamp(62+rnd(-8,8),40,85));
        const fe=prim.querySelector('[data-feed]'); if(fe)fe.textContent=Math.round(clamp(c.feed+rnd(-100,100),600,2400)).toLocaleString();
      },1500);
    }
  }
  else if(d.kind==='cmm'){
    const c=d.cmm;
    prim.innerHTML=`
      <div class="md-phead">Last Inspection · ${c.part}</div>
      <div class="cmm-result">
        <span class="cmm-badge ${ (c.act-c.nom)<=c.tolHi && (c.act-c.nom)>=c.tolLo ?'pass':'fail'}">${(c.act-c.nom)<=c.tolHi&&(c.act-c.nom)>=c.tolLo?'PASS':'FAIL'}</span>
        <div class="cmm-meta"><span class="f">${c.feat}</span><span class="s">Nominal ${c.nom.toFixed(3)} mm · Tol +${c.tolHi}/${c.tolLo}</span></div>
      </div>
      <div class="md-phead" style="margin-top:4px">Feature Results</div>
      <table class="md-table">
        <thead><tr><th>Feature</th><th class="r">Nominal</th><th class="r">Actual</th><th class="r">Deviation</th><th class="c">Result</th></tr></thead>
        <tbody>${c.dims.map(([f,nom,act,hi,lo])=>{const dev=act-nom;const ok=dev<=hi&&dev>=lo;return `<tr><td class="name">${f}</td><td class="r val">${nom.toFixed(3)}</td><td class="r val">${act.toFixed(3)}</td><td class="r val" style="color:${ok?'var(--green)':'#FF6A60'}">${(dev>=0?'+':'')+dev.toFixed(3)}</td><td class="c"><span class="badge ${ok?'run':'off'}"><span class="bd"></span>${ok?'OK':'NG'}</span></td></tr>`;}).join('')}</tbody>
      </table>`;
    sec.innerHTML=`
      <div class="md-phead">Inspection Summary · Today</div>
      <div class="big-stat"><span class="bs-v">${c.passRate.toFixed(1)}<i>%</i></span><span class="bs-l">Pass Rate</span></div>
      <div class="md-kpis">
        <div class="md-tile"><span class="l">Measured</span><span class="v">${c.today}</span></div>
        <div class="md-tile"><span class="l">Passed</span><span class="v" style="color:var(--green)">${Math.round(c.today*c.passRate/100)}</span></div>
        <div class="md-tile"><span class="l">Failed</span><span class="v" style="color:#FF6A60">${c.today-Math.round(c.today*c.passRate/100)}</span></div>
      </div>`;
  }
  else if(d.kind==='robot'){
    const r=d.robot;
    prim.innerHTML=`
      <div class="md-phead">Robot Operation</div>
      <div class="kv2 wide">
        <div class="kv"><span class="l">Mode</span><span class="v">${r.mode}</span></div>
        <div class="kv"><span class="l">Program</span><span class="v">${r.prog}</span></div>
        <div class="kv"><span class="l">Cycle Time</span><span class="v">${r.cycle.toFixed(1)} s</span></div>
        <div class="kv"><span class="l">Speed Override</span><span class="v"><span data-spd>${r.speedPct}</span>%</span></div>
        <div class="kv"><span class="l">Payload</span><span class="v">${r.payload.toFixed(1)} / ${r.payloadMax} kg</span></div>
        <div class="kv"><span class="l">Reach</span><span class="v">${r.reach.toFixed(2)} m</span></div>
      </div>
      <div class="md-phead" style="margin-top:6px">Joint Positions</div>
      <div class="joints">${Object.entries(r.ax).map(([k,v])=>`<div class="joint"><span class="jn">${k}</span><span class="jv" data-j="${k}">${(v>=0?'+':'')+v.toFixed(1)}°</span></div>`).join('')}</div>`;
    sec.innerHTML=`
      <div class="md-phead">Throughput · Today</div>
      <div class="big-stat"><span class="bs-v">${r.cycles}</span><span class="bs-l">Cycles Completed</span></div>
      <div class="md-kpis">
        <div class="md-tile"><span class="l">Avg Cycle</span><span class="v">${r.cycle.toFixed(1)}<small>s</small></span></div>
        <div class="md-tile"><span class="l">Speed</span><span class="v">${r.speedPct}<small>%</small></span></div>
      </div>`;
    if(d.status==='run'){
      setInterval(()=>{ if(window.DASH&&window.DASH.live===false)return;
        prim.querySelectorAll('[data-j]').forEach(el=>{const k=el.getAttribute('data-j');let v=clamp(r.ax[k]+rnd(-5,5),-180,180);r.ax[k]=v;el.textContent=(v>=0?'+':'')+v.toFixed(1)+'°';});
        const sp=prim.querySelector('[data-spd]'); if(sp)sp.textContent=Math.round(clamp(r.speedPct+rnd(-4,4),50,95));
      },1500);
    }
  }
  else if(d.kind==='press'){
    const p=d.press;
    prim.innerHTML=`
      <div class="md-phead">Press Brake Operation</div>
      <div class="spindle-box" style="margin-bottom:14px">
        <div class="sb-top"><span class="sb-l">Tonnage</span><span class="sb-load">Max ${p.tonMax} ton</span></div>
        <div class="sb-rpm"><span data-ton>${p.tonnage.toFixed(0)}</span><small>ton</small></div>
        <div class="sb-bar"><i data-tonbar style="width:${(p.tonnage/p.tonMax*100).toFixed(0)}%"></i></div>
      </div>
      <div class="kv2">
        <div class="kv"><span class="l">Program</span><span class="v">${p.prog}</span></div>
        <div class="kv"><span class="l">Part</span><span class="v">${p.part}</span></div>
        <div class="kv"><span class="l">Bend Angle</span><span class="v">${p.angle.toFixed(1)}°</span></div>
        <div class="kv"><span class="l">Bends</span><span class="v">${p.bendDone} / ${p.bends}</span></div>
      </div>`;
    sec.innerHTML=`
      <div class="md-phead">Output · Today</div>
      <div class="big-stat"><span class="bs-v">${p.bentToday}</span><span class="bs-l">Parts Bent</span></div>
      <div class="md-kpis">
        <div class="md-tile"><span class="l">Total Strokes</span><span class="v">${p.strokes.toLocaleString()}</span></div>
        <div class="md-tile"><span class="l">Bends / Part</span><span class="v">${p.bends}</span></div>
      </div>`;
  }
  else if(d.kind==='pack'){
    const p=d.pack;
    prim.innerHTML=`
      <div class="md-phead">Packaging Line</div>
      <div class="spindle-box" style="margin-bottom:14px">
        <div class="sb-top"><span class="sb-l">Throughput</span><span class="sb-load">Max ${p.rateMax} ppm</span></div>
        <div class="sb-rpm"><span data-rate>${p.rate.toFixed(0)}</span><small>parts/min</small></div>
        <div class="sb-bar"><i data-ratebar style="width:${(p.rate/p.rateMax*100).toFixed(0)}%"></i></div>
      </div>
      <div class="kv2">
        <div class="kv"><span class="l">Seal Temp</span><span class="v">${p.sealTemp}°C</span></div>
        <div class="kv"><span class="l">Jam Rate</span><span class="v">${p.jamRate.toFixed(1)}%</span></div>
        <div class="kv"><span class="l">Packed Today</span><span class="v">${p.today}</span></div>
        <div class="kv"><span class="l">Target</span><span class="v">${p.target}</span></div>
      </div>`;
    sec.innerHTML=`
      <div class="md-phead">Progress · Today</div>
      <div class="donut" style="margin:6px auto 0">${ringSVG('md-prog','var(--steel)')}<div class="ctr"><span class="v">${Math.round(p.today/p.target*100)}<i class="pct">%</i></span><span class="l">OF TARGET</span></div></div>
      <div class="md-kpis"><div class="md-tile"><span class="l">Packed</span><span class="v">${p.today}</span></div><div class="md-tile"><span class="l">Target</span><span class="v">${p.target}</span></div></div>`;
    const ring=document.getElementById('md-prog');const pc=p.today/p.target;ring.style.strokeDasharray=C;ring.style.strokeDashoffset=C*(1-pc);
  }
  else if(d.kind==='amr'){
    const a=d.amr;
    prim.innerHTML=`
      <div class="md-phead">Mobile Robot Status</div>
      <div class="kv2 wide">
        <div class="kv"><span class="l">Current Mission</span><span class="v">${a.mission}</span></div>
        <div class="kv"><span class="l">Speed</span><span class="v"><span data-spd>${a.speed.toFixed(1)}</span> / ${a.speedMax} m/s</span></div>
        <div class="kv"><span class="l">Payload</span><span class="v">${a.payload} / ${a.payloadMax} kg</span></div>
        <div class="kv"><span class="l">Distance Today</span><span class="v">${a.dist.toFixed(1)} km</span></div>
      </div>
      <div class="spindle-box" style="margin-top:14px">
        <div class="sb-top"><span class="sb-l">Battery</span><span class="sb-load"><span data-batt>${a.battery}</span>%</span></div>
        <div class="sb-bar green"><i data-battbar style="width:${a.battery}%"></i></div>
      </div>`;
    sec.innerHTML=`
      <div class="md-phead">Activity · Today</div>
      <div class="big-stat"><span class="bs-v">${a.missions}</span><span class="bs-l">Missions Completed</span></div>
      <div class="md-kpis"><div class="md-tile"><span class="l">Distance</span><span class="v">${a.dist.toFixed(1)}<small>km</small></span></div><div class="md-tile"><span class="l">Battery</span><span class="v" style="color:var(--green)">${a.battery}<small>%</small></span></div></div>`;
    if(d.status==='run'){setInterval(()=>{if(window.DASH&&window.DASH.live===false)return;
      const sp=prim.querySelector('[data-spd]');if(sp)sp.textContent=clamp(a.speed+rnd(-0.3,0.3),0.2,a.speedMax).toFixed(1);
    },1500);}
  }

  /* ----- shared status timeline appended to primary ----- */
  (function(){
    const seg = (d.status==='off')
      ? [['off',38],['down',6],['off',30],['idle',8],['off',18]]
      : (d.status==='sb')
      ? [['run',22],['idle',14],['run',18],['idle',20],['run',14],['idle',12]]
      : [['run',26],['idle',5],['run',22],['down',3],['run',24],['idle',4],['run',16]];
    const col={run:'var(--green)',idle:'var(--amber)',down:'var(--off)',off:'#3A4150'};
    const bars=seg.map(([k,w])=>`<div style="width:${w}%;background:${col[k]}"></div>`).join('');
    const ticks=['06','08','10','12','14','16','18'].map(t=>`<span>${t}</span>`).join('');
    prim.insertAdjacentHTML('beforeend',`
      <div class="md-timeline">
        <div class="tl-head">
          <span class="md-phead" style="margin:0">Availability · Today</span>
          <div class="tl-legend"><span><i style="background:var(--green)"></i>Running</span><span><i style="background:var(--amber)"></i>Idle</span><span><i style="background:var(--off)"></i>Down</span></div>
        </div>
        <div class="tl-bar">${bars}</div>
        <div class="tl-ticks">${ticks}</div>
      </div>`);
  })();

  /* ----- clock + fit ----- */
  function tick(){const dt=new Date();const MON=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
    const hm=pad(dt.getHours())+':'+pad(dt.getMinutes())+':'+pad(dt.getSeconds());
    if($('#clock'))$('#clock').textContent=hm;
    if($('#date'))$('#date').textContent=dt.getDate()+' '+MON[dt.getMonth()]+' '+dt.getFullYear();
    if($('#ft-update'))$('#ft-update').textContent=hm;}
  tick(); setInterval(tick,1000);

  window.DASH=window.DASH||{live:true};
  const stage=document.getElementById('stage');
  if(stage){const fit=()=>{const w=innerWidth||1,h=innerHeight||1;if(!w||!h){requestAnimationFrame(fit);return;}stage.style.transform='translate(-50%,-50%) scale('+Math.min(w/1920,h/1080)+')';};
    addEventListener('resize',fit);addEventListener('load',fit);requestAnimationFrame(fit);setTimeout(fit,120);setTimeout(fit,400);fit();}
})();

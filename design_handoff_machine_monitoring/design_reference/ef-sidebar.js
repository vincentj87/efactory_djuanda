/* ============================================================
   Kawan Lama — Smart e-Factory · shared sidebar
   Renders nav + Machine Detail submenu + collapse / auto-minimize.
   Include on every page; it overwrites <aside> innerHTML and
   sets active state from <body data-page> + ?m= slug.
   ============================================================ */
(function(){
  const aside=document.querySelector('aside'); if(!aside) return;
  const stage=document.getElementById('stage');
  const page=document.body.dataset.page||'';
  const slug=new URLSearchParams(location.search).get('m');

  const I={
    dash:`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><path d="M3 11l9-8 9 8"/><path d="M5 10v10h14V10"/></svg>`,
    list:`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><rect x="3" y="4" width="18" height="6" rx="1"/><rect x="3" y="14" width="18" height="6" rx="1"/></svg>`,
    energy:`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><path d="M13 2L4 14h7l-1 8 9-12h-7z"/></svg>`,
    detail:`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/></svg>`,
    alarm:`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><path d="M12 3a6 6 0 0 0-6 6c0 4-2 5-2 7h16c0-2-2-3-2-7a6 6 0 0 0-6-6z"/><path d="M10 21h4"/></svg>`,
    report:`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><path d="M6 3h9l5 5v13H6z"/><path d="M14 3v5h5M9 13h6M9 17h6"/></svg>`,
    settings:`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><circle cx="12" cy="12" r="3"/><path d="M19 12a7 7 0 0 0-.1-1l2-1.6-2-3.4-2.3 1a7 7 0 0 0-1.7-1L16.5 3h-4l-.4 2.4a7 7 0 0 0-1.7 1l-2.3-1-2 3.4L5.1 11a7 7 0 0 0 0 2l-2 1.6 2 3.4 2.3-1a7 7 0 0 0 1.7 1l.4 2.4h4l.4-2.4a7 7 0 0 0 1.7-1l2.3 1 2-3.4-2-1.6a7 7 0 0 0 .1-1z"/></svg>`,
    chev:`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M9 6l6 6-6 6"/></svg>`,
    collapse:`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M15 6l-6 6 6 6"/></svg>`,
  };
  const MIC={
    mill:`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><rect x="4" y="13" width="16" height="7" rx="1"/><path d="M12 13V7M9 4h6"/></svg>`,
    robot:`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M5 21h6M7 21v-5l8-6"/><rect x="13" y="6" width="6" height="4" rx="1" transform="rotate(36 16 8)"/></svg>`,
    cmm:`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M4 6h16M5 6v12M19 6v12M4 18h16"/></svg>`,
    press:`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M4 5h16M7 5v5l5 3 5-3V5M4 20h16"/></svg>`,
    pack:`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M3 8l9-4 9 4-9 4-9-4zM3 8v8l9 4 9-4V8"/></svg>`,
    amr:`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><rect x="3" y="8" width="18" height="7" rx="1.5"/><circle cx="8" cy="18" r="1.6"/><circle cx="16" cy="18" r="1.6"/></svg>`,
  };
  const MACHINES=[
    {slug:'mazak-integrex',name:'Mazak Integrex i-200S',st:'run',ic:'mill'},
    {slug:'mazak-vcn530',  name:'Mazak VCN-530C',       st:'sb', ic:'mill'},
    {slug:'gut-feeler',    name:'GUT Feeler GV-403',     st:'run',ic:'mill'},
    {slug:'fanuc-robot',   name:'FANUC Robot Cell',      st:'run',ic:'robot'},
    {slug:'mitutoyo-cmm',  name:'Mitutoyo Crysta-Apex S',st:'run',ic:'cmm'},
    {slug:'trubend',       name:'TruBend 5170',          st:'sb', ic:'press'},
    {slug:'panasonic-weld',name:'Panasonic Welding Cell',st:'off',ic:'robot'},
    {slug:'packaging',     name:'Packaging Machine',     st:'sb', ic:'pack'},
    {slug:'pudu-amr',      name:'PUDU AMR T300',         st:'run',ic:'amr'},
  ];

  const a=(href,label)=>href;
  const navItem=(href,icon,label,active)=>
    `<a class="nav-i${active?' active':''}" href="${href}"><span class="ni-ic">${icon}</span><span class="sb-label">${label}</span></a>`;
  const softItem=(icon,label)=>
    `<span class="nav-i soft"><span class="ni-ic">${icon}</span><span class="sb-label">${label}</span></span>`;

  const subOpen = page==='detail';
  const machineLinks = MACHINES.map(m=>
    `<a class="sub-i${slug===m.slug?' active':''}" href="Machine Detail.html?m=${m.slug}" title="${m.name}">
       <span class="sub-dot s-${m.st}"></span><span class="sub-ic">${MIC[m.ic]}</span><span class="sb-label">${m.name}</span>
     </a>`).join('');

  aside.innerHTML=`
    <div class="logo-area">
      <img class="logo-full sb-label" src="assets/kawan-lama-logo-light-cropped.png" alt="Kawan Lama Solution" />
      <img class="logo-mark" src="assets/kl-mark2.png" alt="KL" />
    </div>
    <nav>
      ${navItem('Smart e-Factory Dashboard.html',I.dash,'Dashboard',page==='dashboard')}
      ${navItem('Machine List.html',I.list,'Machine List',page==='machines')}
      ${navItem('Energy Consumption.html',I.energy,'Energy Consumption',page==='energy')}
      <div class="nav-group${subOpen?' open':''}" id="mgroup">
        <button class="nav-i nav-toggle${page==='detail'?' active':''}" id="mgroup-btn" type="button">
          <span class="ni-ic">${I.detail}</span><span class="sb-label">Machine Detail</span>
          <span class="ni-chev sb-label">${I.chev}</span>
        </button>
        <div class="submenu"><div class="submenu-inner">${machineLinks}</div></div>
      </div>
      ${softItem(I.alarm,'Alarm')}
      ${softItem(I.report,'Report')}
      ${softItem(I.settings,'Settings')}
    </nav>
    <div class="sb-foot">
      <div class="legend sb-label">
        <div class="lt">Status Legend</div>
        <div class="lrow"><span class="ldot run"></span>Running</div>
        <div class="lrow"><span class="ldot sb"></span>Standby</div>
        <div class="lrow"><span class="ldot off"></span>Off</div>
      </div>
      <div class="sb-controls">
        <label class="sb-auto sb-label"><span>Auto-minimize</span>
          <span class="sw"><input type="checkbox" id="sb-auto"/><i></i></span>
        </label>
        <button class="sb-collapse" id="sb-collapse" type="button" title="Collapse menu">
          <span class="cc-ic">${I.collapse}</span><span class="sb-label cc-tx">Collapse</span>
        </button>
      </div>
    </div>`;

  /* ---- submenu expand/collapse ---- */
  const group=aside.querySelector('#mgroup');
  aside.querySelector('#mgroup-btn').addEventListener('click',()=>{
    if(getMode()==='auto' && !aside.matches(':hover')) return;
    group.classList.toggle('open');
  });

  /* ---- collapse / auto-minimize state ---- */
  const LS='kl_sidebar_v1';
  function load(){ try{return JSON.parse(localStorage.getItem(LS))||{}}catch(e){return {}} }
  function save(s){ try{localStorage.setItem(LS,JSON.stringify(s))}catch(e){} }
  let state=Object.assign({auto:false,collapsed:false},load());

  function getMode(){ return state.auto?'auto':(state.collapsed?'mini':'open'); }
  function apply(){
    const mode=getMode();
    stage.setAttribute('data-sb',mode);
    const autoEl=aside.querySelector('#sb-auto'); if(autoEl)autoEl.checked=state.auto;
    const cb=aside.querySelector('#sb-collapse .cc-tx'); if(cb)cb.textContent=state.collapsed?'Expand':'Collapse';
    const cbic=aside.querySelector('#sb-collapse .cc-ic');
    if(cbic)cbic.style.transform=state.collapsed?'rotate(180deg)':'';
    // in auto mode keep submenu closed unless hovering
    if(mode==='auto') group.classList.remove('open');
    else if(page==='detail') group.classList.add('open');
  }
  aside.querySelector('#sb-auto').addEventListener('change',e=>{
    state.auto=e.target.checked; save(state); apply();
  });
  aside.querySelector('#sb-collapse').addEventListener('click',()=>{
    if(state.auto){ state.auto=false; }      // turning collapse off auto
    state.collapsed=!state.collapsed; save(state); apply();
  });
  // expand submenu on hover when in auto mode (for detail discovery)
  aside.addEventListener('mouseenter',()=>{ if(getMode()==='auto'&&page==='detail') group.classList.add('open'); });
  aside.addEventListener('mouseleave',()=>{ if(getMode()==='auto') group.classList.remove('open'); });

  apply();
})();

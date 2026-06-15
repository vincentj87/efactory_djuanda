/* Tweaks for the Smart e-Factory dashboard */
function EFTweaks(){
  const [t, setTweak] = useTweaks(/*EDITMODE-BEGIN*/{
    "accent": "#E2231A",
    "expoTitle": "Expo Juanda 2026",
    "density": "regular",
    "live": true
  }/*EDITMODE-END*/);

  const stage = () => document.getElementById('stage');

  React.useEffect(()=>{
    stage().style.setProperty('--red', t.accent);
    stage().style.setProperty('--red-deep', shade(t.accent,-18));
    stage().style.setProperty('--red-soft', hexA(t.accent,.13));
  }, [t.accent]);

  React.useEffect(()=>{
    const el = document.querySelector('[data-screen-label="Showroom Layout"] .p-tt .s');
    if(el) el.innerHTML = t.expoTitle + ' &middot; Live machine location &amp; status';
  }, [t.expoTitle]);

  React.useEffect(()=>{ window.DASH = window.DASH || {}; window.DASH.live = t.live; }, [t.live]);

  React.useEffect(()=>{
    stage().setAttribute('data-density', t.density);
  }, [t.density]);

  function shade(hex,pct){const n=parseInt(hex.slice(1),16);let r=n>>16,g=(n>>8)&255,b=n&255;const f=c=>Math.max(0,Math.min(255,Math.round(c*(1+pct/100))));return '#'+[f(r),f(g),f(b)].map(x=>x.toString(16).padStart(2,'0')).join('');}
  function hexA(hex,a){const n=parseInt(hex.slice(1),16);return `rgba(${n>>16},${(n>>8)&255},${n&255},${a})`;}

  return (
    <TweaksPanel title="Tweaks">
      <TweakSection label="Brand" />
      <TweakColor label="Accent" value={t.accent}
        options={['#E2231A','#C81912','#E8472F','#D11']}
        onChange={v=>setTweak('accent',v)} />
      <TweakText label="Expo title" value={t.expoTitle}
        onChange={v=>setTweak('expoTitle',v)} />

      <TweakSection label="Display" />
      <TweakRadio label="Density" value={t.density} options={['compact','regular']}
        onChange={v=>setTweak('density',v)} />
      <TweakToggle label="Live data" value={t.live} onChange={v=>setTweak('live',v)} />
    </TweaksPanel>
  );
}
ReactDOM.createRoot(document.getElementById('tweaks-root')).render(<EFTweaks/>);

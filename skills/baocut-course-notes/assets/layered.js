
const deep=[...document.querySelectorAll('details.deep')],modeButtons=[...document.querySelectorAll('.mode-bar button')];
function setMode(mode){deep.forEach(d=>d.open=mode==='full');modeButtons.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.mode===mode)));try{localStorage.setItem('notes-mode',mode)}catch(e){}}
modeButtons.forEach(b=>b.addEventListener('click',()=>setMode(b.dataset.mode)));
try{if(localStorage.getItem('notes-mode')==='full')setMode('full')}catch(e){}
function openTarget(){const el=location.hash&&document.getElementById(decodeURIComponent(location.hash.slice(1)));const d=el&&el.closest('details.deep');if(d&&!d.open){d.open=true;el.scrollIntoView()}}
addEventListener('hashchange',openTarget);openTarget();
let deepState=[];
addEventListener('beforeprint',()=>{deepState=deep.map(d=>[d,d.open]);deep.forEach(d=>d.open=true)});
addEventListener('afterprint',()=>deepState.forEach(([d,open])=>d.open=open));

/* Dual-Paradigm A/B Visual Switcher & In-Note Preference Collector */
(()=>{
  const abFigures=[...document.querySelectorAll('figure.explainer-ab')];
  if(!abFigures.length)return;
  const noteTitle=(document.querySelector('h1')&&document.querySelector('h1').textContent.trim())||document.title||'note';
  const courseName=(document.querySelector('.masthead b')&&document.querySelector('.masthead b').textContent.trim())||'';
  const storeKey='open-infographics-prefs::'+noteTitle;
  let store={};
  try{store=JSON.parse(localStorage.getItem(storeKey)||'{}')||{}}catch(e){store={}}
  function saveStore(){try{localStorage.setItem(storeKey,JSON.stringify(store))}catch(e){}}

  const modeBar=document.querySelector('.mode-bar');
  let countSpan=null;
  function buildJsonl(){
    const lines=[];
    abFigures.forEach(fig=>{
      const ref=fig.dataset.abRef;
      const rec=store[ref];
      if(!rec||(!rec.choice&&!(rec.tags&&rec.tags.length)&&!(rec.text&&rec.text.trim())))return;
      let meta={};
      try{meta=JSON.parse(fig.querySelector('.ab-meta').textContent)}catch(e){}
      lines.push(JSON.stringify({
        schema:'open_infographics.human_pref/v1',
        note_title:noteTitle,
        course:courseName,
        ref:ref,
        archetype:meta.archetype||'',
        labels:meta.labels||[],
        choice:rec.choice||'',
        reason_tags:rec.tags||[],
        reason_text:rec.text||'',
        variants:meta.variants||[],
        timestamp:rec.ts||new Date().toISOString()
      }));
    });
    return lines.join('\n')+(lines.length?'\n':'');
  }
  function updateCount(){
    if(!countSpan)return;
    const done=abFigures.filter(f=>{const r=store[f.dataset.abRef];return r&&(r.choice||(r.text&&r.text.trim()))}).length;
    countSpan.textContent=`生图偏好已评 ${done}/${abFigures.length}`;
  }
  if(modeBar){
    const wrap=document.createElement('div');
    wrap.className='ab-pref-bar';
    countSpan=document.createElement('span');
    countSpan.className='mode-hint';
    const dlBtn=document.createElement('button');
    dlBtn.type='button';dlBtn.className='ab-export-btn';dlBtn.textContent='导出偏好 (.jsonl)';
    dlBtn.addEventListener('click',()=>{
      const txt=buildJsonl();
      if(!txt){alert('尚未标注任何图片偏好：在下方任意双图模块点击「选 A / 选 B」或填写理由即可自动记录。');return}
      const slug=noteTitle.replace(/[^\w\u4e00-\u9fa5-]+/g,'-').slice(0,40);
      const blob=new Blob([txt],{type:'application/x-ndjson;charset=utf-8'});
      const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=`${slug}-visual-preferences.jsonl`;a.click();
    });
    const cpBtn=document.createElement('button');
    cpBtn.type='button';cpBtn.className='ab-vbtn';cpBtn.textContent='复制反馈';
    cpBtn.addEventListener('click',async()=>{
      const txt=buildJsonl();
      if(!txt){alert('尚未标注任何图片偏好。');return}
      try{await navigator.clipboard.writeText(txt);cpBtn.textContent='✓ 已复制 JSONL';setTimeout(()=>cpBtn.textContent='复制反馈',1800)}catch(e){}
    });
    wrap.append(countSpan,dlBtn,cpBtn);
    modeBar.appendChild(wrap);
  }

  abFigures.forEach(fig=>{
    const ref=fig.dataset.abRef;
    const panes=[...fig.querySelectorAll('.ab-pane')];
    const vBtns=[...fig.querySelectorAll('[data-ab-view-btn]')];
    const cBtns=[...fig.querySelectorAll('[data-ab-choice]')];
    const tBtns=[...fig.querySelectorAll('[data-ab-tag]')];
    const inp=fig.querySelector('.ab-note-inp');
    const st=fig.querySelector('.ab-status');

    function syncUI(){
      const rec=store[ref]||{choice:'',tags:[],text:''};
      cBtns.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.abChoice===rec.choice)));
      panes.forEach(p=>p.classList.toggle('is-chosen',p.dataset.abPane===rec.choice));
      tBtns.forEach(b=>b.setAttribute('aria-pressed',String((rec.tags||[]).includes(b.dataset.abTag))));
      if(inp&&document.activeElement!==inp)inp.value=rec.text||'';
      const has=Boolean(rec.choice||(rec.tags&&rec.tags.length)||(rec.text&&rec.text.trim()));
      if(st){st.textContent=has?'✓ 已自动保存':'未标注';st.classList.toggle('saved',has)}
      updateCount();
    }
    vBtns.forEach(btn=>btn.addEventListener('click',()=>{
      const mode=btn.dataset.abViewBtn;
      fig.dataset.abView=mode;
      vBtns.forEach(b=>b.setAttribute('aria-pressed',String(b===btn)));
      panes.forEach(p=>{p.style.display=(mode==='split'||p.dataset.abPane===mode)?'':'none'});
    }));
    cBtns.forEach(btn=>btn.addEventListener('click',()=>{
      const cur=store[ref]||{choice:'',tags:[],text:''};
      cur.choice=(cur.choice===btn.dataset.abChoice)?'':btn.dataset.abChoice;
      cur.ts=new Date().toISOString();
      store[ref]=cur;saveStore();syncUI();
    }));
    tBtns.forEach(btn=>btn.addEventListener('click',()=>{
      const cur=store[ref]||{choice:'',tags:[],text:''};
      const tg=btn.dataset.abTag;
      const s=new Set(cur.tags||[]);
      if(s.has(tg))s.delete(tg);else s.add(tg);
      cur.tags=[...s];cur.ts=new Date().toISOString();
      store[ref]=cur;saveStore();syncUI();
    }));
    if(inp)inp.addEventListener('input',()=>{
      const cur=store[ref]||{choice:'',tags:[],text:''};
      cur.text=inp.value;cur.ts=new Date().toISOString();
      store[ref]=cur;saveStore();syncUI();
    });
    syncUI();
  });
})();

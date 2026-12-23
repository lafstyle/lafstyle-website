// Pure rendering helper; integrate only in authenticated LIFF response.
export function renderMemberVisual(v,doc=document){
 const el=(tag,txt,cls)=>{const n=doc.createElement(tag);if(txt!==undefined)n.textContent=String(txt);if(cls)n.className=cls;return n};
 const fig=el('figure',undefined,'member-visual');
 const add=(p,tag,txt,cls)=>{const n=el(tag,txt,cls);p.append(n);return n};
 if(!v||typeof v.title!=='string')throw Error('visual schema');
 add(fig,'figcaption',v.title,'member-visual-title');
 if(v.kind==='bar_chart'||v.kind==='calculation'){
   if(!Array.isArray(v.rows)||!v.rows.length)throw Error('rows');
   add(fig,'p',v.basis==='hypothetical'?'仮定の数値例（実績・業界平均ではありません）':'確認資料に基づく数値','member-visual-note');
   add(fig,'p','対象期間・条件：'+v.period,'member-visual-note');
   const sign={ratio:'÷',percent:'÷',difference:'−',sum:'＋'}[v.operation];if(!sign)throw Error('operation');
   add(fig,'p',v.left_label+' '+sign+' '+v.right_label+(v.operation==='percent'?' × 100':'')+'（'+v.unit+'）','member-visual-note');
   const values=v.rows.map(r=>Number(r.value));
   if(values.some(n=>!Number.isFinite(n)))throw Error('value');
   const max=Math.max(0,...values);
   v.rows.forEach((r,i)=>{
     const row=add(fig,'div',undefined,'member-visual-row');
     add(row,'span',r.label,'member-visual-label');
     add(row,'strong',r.value+v.unit,'member-visual-value');
     if(v.kind==='bar_chart'){
       if(values[i]<0)throw Error('negative bar');
       const bar=add(row,'progress',undefined,'member-visual-bar');
       bar.max=max||1;bar.value=values[i];bar.setAttribute('aria-label',r.label+' '+r.value+v.unit);
     }
     add(row,'small',v.left_label+' '+r.left+' ／ '+v.right_label+' '+r.right,'member-visual-input');
   });
   if(v.basis==='verified'&&typeof v.source==='string'){
      const u=new URL(v.source);if(u.protocol!=='https:')throw Error('source');
      const a=add(fig,'a','出典資料','member-visual-note');a.href=u.href;a.rel='noreferrer noopener';a.target='_blank';
   }
 }else if(v.kind==='analysis_table'||v.kind==='template'){
   if(!Array.isArray(v.columns)||!Array.isArray(v.rows))throw Error('table');
   const wrap=add(fig,'div',undefined,'member-visual-table-wrap');
   wrap.tabIndex=0;wrap.setAttribute('role','region');wrap.setAttribute('aria-label',v.title);
   const table=add(wrap,'table');
   const head=add(add(table,'thead'),'tr');
   v.columns.forEach(c=>{const h=add(head,'th',c);h.scope='col'});
   const body=add(table,'tbody');
   v.rows.forEach(r=>{if(!Array.isArray(r)||r.length!==v.columns.length)throw Error('table row');const tr=add(body,'tr');r.forEach((c,i)=>{const cell=add(tr,i===0?'th':'td',c);if(i===0)cell.scope='row'})});
 }else if(v.kind==='decision_flow'){
   const list=add(fig,'ol',undefined,'member-visual-flow');
   v.steps.forEach(s=>{const li=add(list,'li');add(li,'strong',s.question);const choices=add(li,'div',undefined,'member-visual-choices');add(choices,'p','はい：'+s.yes);add(choices,'p','いいえ：'+s.no)});
 }else if(v.kind==='checklist'){
   const list=add(fig,'div',undefined,'member-visual-checklist');
   v.items.forEach(item=>{const label=add(list,'label');const input=add(label,'input');input.type='checkbox';add(label,'span',item)});
 }else throw Error('unsupported visual');
 return fig;
}
export const MEMBER_VISUAL_CSS = ".member-visual{margin:28px 0;padding:clamp(16px,4vw,28px);background:#fff;border:1px solid #e7d8c7;border-radius:14px;min-width:0}.member-visual-title{font-size:1.15rem;font-weight:800;margin-bottom:14px;color:#392c20}.member-visual-note{font-size:.82rem;color:#65584b;line-height:1.65;margin:6px 0}.member-visual-row{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:6px 10px;align-items:center;padding:12px 0;border-bottom:1px solid #eee4d8}.member-visual-value{font-variant-numeric:tabular-nums;color:#a44700;white-space:nowrap}.member-visual-bar{grid-column:1/-1;display:block;width:100%;height:12px;accent-color:#bd792c}.member-visual-input{grid-column:1/-1;color:#65584b;font-size:.78rem}.member-visual-table-wrap{max-width:100%;overflow-x:auto}.member-visual table{border-collapse:collapse;width:100%;font-size:.88rem;min-width:360px}.member-visual th,.member-visual td{padding:10px;text-align:left;border-bottom:1px solid #e7d8c7;vertical-align:top;overflow-wrap:anywhere}.member-visual thead th{background:#f7eddf}.member-visual-flow{padding-left:24px}.member-visual-flow li{margin:14px 0}.member-visual-choices{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:8px 0}.member-visual-choices p{margin:0;padding:10px;background:#f6f2ec;border-radius:8px;font-size:.88rem}.member-visual-checklist label{display:flex;align-items:flex-start;gap:12px;padding:10px 0;min-height:44px;cursor:pointer}.member-visual-checklist input{width:20px;height:20px;flex:none;accent-color:#087a3e;margin-top:4px}@media(max-width:480px){.member-visual-choices{grid-template-columns:1fr}.member-visual{padding:16px}}";

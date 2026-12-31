/* ImmunoSTATE | presentation enhancements. All actions stay with the original app. */
;(()=>{
'use strict'
const $=s=>document.querySelector(s)
const paths={
 lab:'<path d="M3 12h4l3-8 4 16 3-8h4"/>',
 overview:'<path d="m3 7 9-4 9 4-9 4zM3 12l9 4 9-4M3 17l9 4 9-4"/>',
 dev:'<path d="M4 19V5m0 14h16M9 15V9m5 6V4m5 11v-4"/>',
 sl:'<path d="m12 3 8 3v6q0 6-8 9-8-3-8-9V6zM8.5 12l2.5 2.5L16 9"/>',
 wang:'<path d="M5 3c0 11 14 7 14 18M19 3c0 11-14 7-14 18M7 6h10M7 18h10M10 10h4M10 14h4"/>',
 qa:'<path d="M9 18H6a3 3 0 0 1-3-3V7a3 3 0 0 1 3-3h12a3 3 0 0 1 3 3v8a3 3 0 0 1-3 3h-5l-5 3zM8 9h8m-8 4h5"/>',
 help:'<circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-9v.3"/>',
 play:'<path d="M7 4.8a1 1 0 0 1 1.5-.85l11 7.2a1 1 0 0 1 0 1.7l-11 7.2A1 1 0 0 1 7 19.2z" fill="currentColor" stroke="none"/>',
 eye:'<path d="M2 12q10-15 20 0-10 15-20 0Z"/><circle cx="12" cy="12" r="3"/>',
 lock:'<rect x="5" y="10" width="14" height="11" rx="3"/><path d="M8 10V7a4 4 0 0 1 8 0v3m-4 5v2"/>',
 timer:'<path d="M3 5v5h5M3 10a9 9 0 1 1 .5 6M12 7v5l3 2"/>',
 start:'<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3"/><path d="M12 2v3m0 14v3M2 12h3m14 0h3"/>',
 arrow:'<path d="M4 12h16m-7-7 7 7-7 7"/>',
 up:'<path d="M12 20V4m-7 7 7-7 7 7"/>',
 check:'<path d="m4 12 5 5 11-11"/>',
 zoom:'<path d="M4 10V4h6m4 0h6v6m0 4v6h-6M4 14v6h6"/>',
 note:'<path d="M4 5a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2zM8 8h8m-8 4h8m-8 4h4"/>'
}
const svg=(key)=>'<svg class="glyph" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round">'+paths[key]+'</svg>'
const insert=(el,key)=>el?.insertAdjacentHTML('afterbegin',svg(key))
const brand=$('#demo .brand')
brand.innerHTML='<svg viewBox="0 0 40 40" aria-hidden="true"><g fill="none" stroke="#61DFD5" stroke-width="2.45"><path d="M10 7a16 16 0 0 1 25 17M30 33A16 16 0 0 1 5 16"/><circle cx="20" cy="20" r="8.8" stroke="#E6FBFF" stroke-dasharray="40 15" transform="rotate(-35 20 20)"/></g><circle cx="20" cy="20" r="4.3" fill="#65E1CC"/><circle cx="6.3" cy="10" r="3.7" fill="#6AE3D0"/><circle cx="33.5" cy="29.6" r="3.7" fill="#A69DFF"/></svg><span>Immuno<strong>STATE</strong></span>'
document.querySelectorAll('#demo .pages [data-page]').forEach(b=>insert(b,b.dataset.page))
insert($('#toggleQA'),'qa');insert($('#demo .status'),'help')
insert($('#qa header b'),'qa');insert($('#qaGo'),'up')
$('#qa header small').textContent='本地检索 · 仅使用已有评测结果'
$('#qa>small').textContent='问题仅在本页检索。查询个案会显示已保存的预测与随访，不启动新推理。'
$('#qaInput').placeholder='查询案例、队列或模型…'
const quick=$('#qa .qs')
quick.id='quickList'
quick.insertAdjacentHTML('beforebegin','<button type="button" class="quickLabel" aria-expanded="true" aria-controls="quickList">快捷问题<span></span></button>')
const fold=$('#qa .quickLabel')
function shortcuts(visible){
 quick.hidden=!visible
 fold.setAttribute('aria-expanded',String(visible))
 fold.lastElementChild.textContent=visible?'收起 ⌃':'展开 ⌄'
}
shortcuts(true)
fold.onclick=()=>shortcuts(quick.hidden)
const log=$('#qaLog')
const intro=log.firstElementChild
const lastReply=()=>{
 const last=log.lastElementChild
 if(!last)return
 const asked=!!log.querySelector('.query')
 shortcuts(!asked)
 if(asked&&intro?.isConnected)intro.hidden=true
 requestAnimationFrame(()=>{
  const gap=last.getBoundingClientRect().top-log.getBoundingClientRect().top
  log.scrollTop=Math.min(log.scrollHeight-log.clientHeight,Math.max(0,log.scrollTop+gap-10))
 })
}
new MutationObserver(lastReply).observe(log,{childList:true})
$('#qa .qs').querySelectorAll('button').forEach(b=>b.insertAdjacentHTML('beforeend',svg('arrow')))
$('#lab h1').textContent='B 细胞随访预测'
const flag=$('#flag'), notice=$('#notice'),lab=$('#lab'),panes=$('#panes')
const online=!$('#mode').closest('label').hidden
const btnIcon=(q,key)=>{
 const b=$(q)
 if(!b.querySelector('.glyph')) insert(b,key)
}
const head=()=>{
 const s=window.demoReadOnly.get()
 const study=$('#study').value==='S'?'Sound Life':'Wang'
 const tags=[study,'D0 → D'+s.day,study==='Wang'?'RNA + BCR':'RNA','种子 42']
 $('#taskinfo').innerHTML=tags.map(i=>'<span>'+i+'</span>').join('')
 lab.dataset.replay=(!online||$('#mode').value==='play')?'yes':'no'
 lab.dataset.step=s.working?'busy':s.answer?'done':s.result?'reveal':'run'
 btnIcon('#execute',lab.dataset.replay==='yes'?'timer':'play')
 btnIcon('#show',s.answer?'check':'eye')
}
function mark(){
 head()
 const s=window.demoReadOnly.get()
 const titles=['起点实测','模型预测','真实随访']
 for(const [idx,tile] of [...panes.children].entries()){
   const d=idx?'D'+s.day:'D0',b=tile.querySelector('b'),box=tile.querySelector('.tilebox')
   b.innerHTML='<span class="daymark">'+d+'</span>'+titles[idx]
   const canvas=box.querySelector('canvas')
   if(canvas){
    const zoom=document.createElement('button')
    zoom.type='button';zoom.className='zoomTile';zoom.setAttribute('aria-label','放大'+d+titles[idx]);zoom.title='放大分布图';zoom.innerHTML=svg('zoom');zoom.onclick=()=>canvas.click()
    tile.querySelector('.tiletop').append(zoom)
    continue
   }
   const pending=box.querySelector('.pending')
   if(!pending)continue
   const enabled=idx===1?!s.working:!!s.result
   const label=idx===1?s.working?'正在处理预测':$('#execute').textContent:enabled?'显示真实随访':'随访尚未显示'
   const tip=idx===1?(s.working?'完成后自动显示结果':lab.dataset.replay==='yes'?'查看已保存的 '+d+' 预测分布':'使用 D0 数据预测 '+d+' 分布'):(enabled?'与预测分布进行对照':'完成预测后即可对照')
   const key=idx===1?(s.working?'timer':'play'):(enabled?'eye':'lock')
   const el=document.createElement(enabled?'button':'div')
   el.className='pending'+(enabled?' actionable':'')
   el.innerHTML='<span class="orbit">'+svg(key)+'</span><strong>'+label+'</strong><small>'+tip+'</small>'
   if(enabled){
    el.type='button';el.setAttribute('aria-label',idx===1?'在此生成预测':'在此查看随访')
    const control=idx===1?$('#execute'):$('#show')
    el.onclick=()=>control.click()
    el.disabled=control.disabled
   }
   pending.replaceWith(el)
 }
}
new MutationObserver(mark).observe(panes,{childList:true})
new MutationObserver(()=>{const el=$('.tile:nth-child(2) .actionable');if(el)el.disabled=$('#execute').disabled}).observe($('#execute'),{attributes:true,attributeFilter:['disabled']})
const agenda=()=>{
 const s=window.demoReadOnly.get()
 if(s.working||s.answer||s.result)return
 const text=lab.dataset.replay==='yes'?'回放已保存的预测，再揭示该供体的真实随访。':'仅使用 D0 数据。完成预测后，可切换模型并查看真实随访。'
 if(notice.textContent.includes('请先回放')||notice.textContent.includes('仅使用 D0。'))notice.textContent=text
}
new MutationObserver(()=>queueMicrotask(agenda)).observe(notice,{childList:true})
$('#lab #brief').setAttribute('aria-label','队列说明')
mark();agenda()
$('#demo footer span:last-child').innerHTML='<kbd>←</kbd><kbd>→</kbd> 切换章节 <kbd>Esc</kbd> 关闭大图'
$('#demo .scorehead b').textContent='模型误差对比'
if($('#demo').dataset.sample==='1'){
  $('#qa header b').append(' · 合成示例')
  document.querySelectorAll('.heading h1').forEach(el=>el.textContent='合成示例 · '+el.textContent)
}
document.body.dataset.appearance='studio86'
window.dispatchEvent(new Event('resize'))
})()
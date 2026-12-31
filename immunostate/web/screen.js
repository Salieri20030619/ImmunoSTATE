(()=>{
const wrap=document.getElementById('demo')
const block=s=>wrap.querySelector(s)
let frame
function layout(){
 const view=block('.view:not([hidden])')
 if(!view)return
 const isLab=view.id==='lab'
 const bottom=()=>block('footer').getBoundingClientRect().bottom
 const h=window.innerHeight-3
 const set=(name,value)=>wrap.style.setProperty(name,Math.floor(value)+'px')
 wrap.style.zoom='1'
 if(window.innerWidth<760){
  for(let i=0;i<4&&bottom()>h+1;i++)wrap.style.zoom=String(Math.max(.82,Number(wrap.style.zoom)*(h-3)/bottom()))
  return
 }
 // Size only the figures and plots to the remaining space. Use proportional
 // scaling on unusually short windows when the text itself needs more room.
 for(let i=0;i<5;i++){
   const z=Number(wrap.style.zoom)
   if(isLab){
     const r=block('#panes .tilebox')
     if(!r)return
     const target=r.offsetHeight+(h-bottom())/z
     set('--plot',Math.max(190,Math.min(target,r.clientWidth-8)))
   }else{
     const grid=view.querySelector('.grid'),fig=view.querySelector('figure')
     const ht=(h-bottom()+grid.getBoundingClientRect().height)/z
     const art=ht-fig.querySelector('figcaption').offsetHeight-3
     set('--art',Math.max(160,Math.min(art,fig.clientWidth*9/16)))
   }
   const y=bottom()
   if(y<=h+1)break
   wrap.style.zoom=String(Math.max(.55,z*(h-3)/y))
 }
}
function queue(){cancelAnimationFrame(frame);frame=requestAnimationFrame(layout)}
window.addEventListener('resize',queue)
window.addEventListener('load',queue)
document.fonts?.ready.then(queue)
new MutationObserver(queue).observe(wrap,{subtree:true,childList:true,attributes:true,attributeFilter:['hidden','open','class','aria-pressed']})
queue()
})()
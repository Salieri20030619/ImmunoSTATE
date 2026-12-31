(()=>{
const $=s=>document.querySelector(s), all=s=>[...document.querySelectorAll(s)]
const order=['lab','overview','dev','sl','wang']
let active=0
function openPage(key){
 active=order.indexOf(key)
 all('.view').forEach(v=>v.hidden=v.id!==key)
 all('.pages button').forEach(b=>b.dataset.page===key?b.setAttribute('aria-current','page'):b.removeAttribute('aria-current'))
 if(window.jQuery){window.jQuery('#'+key).trigger('shown');window.dispatchEvent(new Event('resize'))}
 window.scrollTo(0,0)
}
all('[data-page]').forEach(b=>b.onclick=()=>openPage(b.dataset.page))
all('[data-key]').forEach(b=>b.onclick=()=>{
 let task=b.dataset.task, k=b.dataset.key
 all('#'+task+' [data-key]').forEach(btn=>btn.setAttribute('aria-pressed',String(btn===b)))
 all('#'+task+' [data-local]').forEach(el=>el.hidden=el.dataset.local!==k)
})
all('[data-zoom]').forEach(b=>b.onclick=()=>{
 const src=$('#fig'+b.dataset.zoom);$('#full').src=src.src;$('#full').alt=src.alt;$('#large').showModal()
})
$('[data-info]').onclick=()=>$('#info').showModal()
all('dialog').forEach(d=>{d.querySelector('.closeit').onclick=()=>d.close();d.addEventListener('click',e=>{if(e.target===d)d.close()})})
document.addEventListener('keydown',e=>{
 if(e.target?.matches?.('input,select,textarea')||$('dialog[open]')||e.altKey||e.metaKey||e.ctrlKey)return
 if(['ArrowLeft','ArrowRight'].includes(e.key)){
 e.preventDefault();openPage(order[(active+(e.key==='ArrowLeft'?order.length-1:1))%order.length])
 }
})
})()
;document.querySelectorAll('.seedtabs').forEach(nav=>{
 nav.querySelectorAll('[data-set]').forEach(btn=>btn.onclick=()=>{
  nav.querySelectorAll('[data-set]').forEach(b=>b.setAttribute('aria-pressed',b===btn?'true':'false'))
  nav.parentElement.querySelectorAll('[data-pane]').forEach(p=>p.hidden=p.dataset.pane!==btn.dataset.set)
 })
})

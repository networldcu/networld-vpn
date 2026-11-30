const list=document.getElementById('peer-list');
function layout(v){if(!['cards','table'].includes(v))v='table';list.classList.toggle('cards',v==='cards');list.classList.toggle('table',v==='table');document.querySelectorAll('[data-layout]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.layout===v)));try{localStorage.setItem('nwv-peer-layout',v)}catch(_){}}
let saved='table';try{saved=localStorage.getItem('nwv-peer-layout')||saved}catch(_){}layout(saved);
document.querySelectorAll('[data-layout]').forEach(b=>b.addEventListener('click',()=>layout(b.dataset.layout)));
document.getElementById('peer-refresh').addEventListener('click',()=>location.reload());
document.getElementById('select-peers').addEventListener('change',e=>document.querySelectorAll('[name=peer_ids]').forEach(b=>b.checked=e.target.checked));
document.querySelectorAll('[data-copy-peer]').forEach(b=>b.addEventListener('click',async()=>{const status=document.getElementById('peer-copy-status');try{const r=await fetch('/peers/'+b.dataset.copyPeer+'/download',{cache:'no-store',credentials:'same-origin',redirect:'error'});if(!r.ok||!r.headers.get('content-type')?.startsWith('application/octet-stream'))throw Error();await navigator.clipboard.writeText(await r.text());status.textContent=status.dataset.ok}catch(_){status.textContent=status.dataset.error}}));

// Do not discard changed filters when the automatic refresh fires.
let dirty=false;
document.addEventListener('input',e=>{if(e.target.closest('form'))dirty=true});
document.addEventListener('change',e=>{if(e.target.closest('form'))dirty=true});
setInterval(()=>{if(!dirty && !document.hidden && !document.querySelector('form :focus') && !document.querySelector(':hover button')) location.reload()},30000);

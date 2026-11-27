// Only on read-only dashboard/list; pause while interacting or hidden.
setInterval(()=>{if(!document.hidden && !document.querySelector('form :focus') && !document.querySelector(':hover button')) location.reload()},30000);

(() => {
  const form=document.getElementById('pihole-password-form'); if(!form) return;
  const a=form.elements.new,b=form.elements.repeat,status=document.getElementById('pihole-password-status'),show=document.getElementById('pihole-password-show');
  const es=document.documentElement.lang==='es', allowed=/^[A-Za-z0-9_@#!%+=.,:?-]{12,128}$/;
  function validate(){
    const good=allowed.test(a.value),match=a.value===b.value;
    a.setCustomValidity(a.value&&!good?(es?'Usa de 12 a 128 caracteres permitidos.':'Use 12–128 allowed characters.'):'');
    b.setCustomValidity(b.value&&!match?(es?'Las contraseñas no coinciden.':'Passwords do not match.'):'');
    status.textContent=!a.value?'':!good?(es?'Longitud o caracteres no válidos.':'Invalid length or characters.'):!match?(es?'Confirma la contraseña.':'Confirm the password.'):(es?'Contraseñas coincidentes.':'Passwords match.');
  }
  a.addEventListener('input',validate); b.addEventListener('input',validate);
  show.addEventListener('click',()=>{const on=a.type==='password';a.type=b.type=on?'text':'password';show.setAttribute('aria-pressed',String(on));});
  document.getElementById('pihole-password-generate').addEventListener('click',()=>{
    const alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-';
    a.value=b.value=Array.from(crypto.getRandomValues(new Uint8Array(24)),n=>alphabet[n&63]).join('');validate();
  });
})();

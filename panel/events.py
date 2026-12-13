"""Bilingual event metadata, stable codes for CSV and filters."""
LABELS={
 'certificate_start_requested':('security','info','Emisión/renovación TLS solicitada','TLS issue/renewal requested'),
 'certificate_start_rejected':('security','warning','Emisión/renovación TLS no aceptada','TLS issue/renewal rejected'),
 'certificate_check_requested':('security','info','Validación TXT solicitada','TXT validation requested'),
 'certificate_check_rejected':('security','warning','Validación TXT no aceptada','TXT validation rejected'),
 'certificate_cancel_requested':('security','info','Cancelación DNS-01 solicitada','DNS-01 cancellation requested'),
 'certificate_cancel_rejected':('security','warning','Cancelación DNS-01 no aceptada','DNS-01 cancellation rejected'),
 'pihole_access_change':('security','info','Permisos privados de Pi-hole modificados','Pi-hole private permissions changed'),
 'pihole_password_change':('security','info','Contraseña de Pi-hole modificada','Pi-hole password changed'),
 'pihole_password_unconfirmed':('security','warning','Cambio de contraseña de Pi-hole sin confirmar','Pi-hole password change unconfirmed'),
 'quota_bonus':('quota','info','Bonificación asignada','Bonus granted'),
 'quota_renew_early':('quota','info','Renovación anticipada solicitada','Early renewal requested'),
 'quota_event_renew_early':('quota','info','Renovación anticipada aplicada','Early renewal applied'),
 'quota_event_bonus_up':('quota','info','Bonificación de subida','Upload bonus'),
 'quota_event_bonus_down':('quota','info','Bonificación de descarga','Download bonus'),
 'quota_event_bonus_total':('quota','info','Bonificación combinada','Combined bonus'),
 'config_file_settings':('system','info','Personalización de archivos modificada','File customization changed'),
 'service_settings':('system','info','Configuración del servicio modificada','Service settings changed'),
 'login':('security','info','Inicio de sesión administrativo','Administrator signed in'),
 'login_2fa':('security','info','Inicio de sesión administrativo con 2FA','Administrator signed in with 2FA'),
 'login_failed':('security','warning','Credenciales administrativas rechazadas','Administrator credentials rejected'),
 '2fa_failed':('security','warning','Código 2FA rechazado','2FA code rejected'),
 'logout':('security','info','Cierre de sesión administrativa','Administrator signed out'),
 'password_change':('security','info','Contraseña administrativa modificada','Administrator password changed'),
 '2fa_enabled':('security','info','2FA habilitado','2FA enabled'),
 '2fa_disabled':('security','warning','2FA deshabilitado','2FA disabled'),
 '2fa_console_reset':('security','warning','2FA restablecido por consola','2FA reset from console'),
 'sessions_revoked':('security','info','Sesiones administrativas revocadas','Administrator sessions revoked'),
 'portal_access_change':('security','info','Política de acceso al portal modificada','Portal access policy changed'),
 'portal_issued':('security','info','Clave de acceso al portal emitida o regenerada','Portal access key issued or rotated'),
 'portal_revoked':('security','info','Acceso al portal revocado','Portal access revoked'),
 'auth_limits_console_reset':('security','info','Límites de autenticación restablecidos por consola','Authentication limits reset from console'),
 'portal_login':('security','info','Usuario accedió al portal','Peer signed in to portal'),
 'create':('peers','info','Peer creado','Peer created'), 'edit':('peers','info','Peer editado','Peer edited'),
 'delete':('peers','warning','Peer eliminado','Peer deleted'), 'rotate':('peers','warning','Claves WireGuard regeneradas','WireGuard keys rotated'),
 'enable':('peers','info','Peer reactivado','Peer enabled'), 'disable':('peers','warning','Peer suspendido','Peer suspended'),
 'quota_reset':('quota','info','Solicitud de restablecimiento de cuota confirmada','Quota reset request confirmed'),
 'quota_policy':('quota','info','Política de cuota modificada','Quota policy changed'),
 'quota_event_reset':('quota','info','Consumo de cuota restablecido','Quota usage reset'),
 'quota_event_renew':('quota','info','Cuota renovada automáticamente','Quota automatically renewed'),
 'quota_event_policy':('quota','info','Política aplicada en el agente','Policy applied by agent'),
 'quota_event_block':('quota','warning','Peer bloqueado por cuota','Peer blocked by quota'),
 'quota_event_unblock':('quota','info','Bloqueo por cuota retirado','Quota block removed'),
 'profile_save':('quota','info','Perfil guardado','Profile saved'), 'profile_delete':('quota','warning','Perfil eliminado','Profile deleted'),
 'profile_change':('security','info','Cuenta administrativa modificada','Administrator account changed'),
 'timezone_change':('system','info','Zona horaria modificada','Time zone changed'),
 'notice_preferences':('system','info','Preferencias de avisos modificadas','Alert preferences changed'),
 'smtp_settings':('system','info','Configuración SMTP modificada','SMTP configuration changed'),
 'audit_retention':('system','info','Retención de auditoría modificada','Audit retention changed'),
 'alert_agent_down':('system','error','Agente sin respuesta','Agent unavailable'),
 'alert_agent_down_clear':('system','info','Agente disponible de nuevo','Agent available again'),
 'alert_certificate':('system','warning','Certificado no verificado o próximo a vencer','Certificate unverified or expiring'),
 'alert_backup_failed':('system','error','Respaldo fallido detectado','Backup failure observed'),
 'alert_quota_warning':('quota','warning','Cuota próxima a agotarse','Quota near limit'),
 'alert_expired':('peers','warning','Peer vencido','Peer expired'),
 'alert_expiry_soon':('peers','warning','Peer próximo a vencer','Peer expiring soon'),
}
CATEGORIES={'security':('Seguridad','Security'),'peers':('Peers','Peers'),'quota':('Cuotas','Quotas'),'system':('Sistema','System')}
LEVELS={'info':('Información','Information'),'warning':('Aviso','Warning'),'error':('Error','Error')}
ACTORS={'admin':('Administrador','Administrator'),'agent':('Agente','Agent'),'system':('Sistema','System'),'peer':('Usuario del portal','Portal user'),'unknown':('No autenticado','Unauthenticated'),'':('No registrado','Not recorded')}

def enrich(row):
    cat,level,es,en=LABELS.get(row['action'],('system','info',row['action'],row['action']))
    return {**row,'category':cat,'level':level,'es':es,'en':en}

def csv_safe(v):
    if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@','\t','\r','\n')): return "'"+v
    return v

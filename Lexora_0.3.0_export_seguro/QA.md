# Lexora 0.3.0 — aceptación de Windows 11 y Manjaro

## Evidencia local

36 pruebas automatizadas pasadas en Linux/Xvfb. Las pruebas de UI Automation son simuladas: no verifican Chrome, Teams, WhatsApp, Outlook ni VS Code reales. Se comprobó sintaxis de Python y YAML. Xlib emitió una advertencia de recurso de su biblioteca de autenticación; la suite finalizó correctamente. Sin binarios compilados, sin medición de memoria ni certificación de Windows o Manjaro real.

## Prueba principal por aplicación (datos ficticios)

Crear `:qa` con texto `Hola, [edit].` + salto de línea + `Segunda línea 🙂`. Usar borradores o un documento local de prueba, nunca una conversación real de producción. Hacer primero en la computadora personal; en la laboral, solicitar autorización cuando corresponda.

| Aplicación | Entorno de prueba | Búsqueda global | Contexto opcional | Copia multilínea | Envío involuntario |
|---|---|---|---|---|---|
| Chrome | textarea de prueba local | Pendiente | Pendiente | Pendiente | Debe ser cero |
| WhatsApp Desktop / Web | Borrador, no destinatario real | Pendiente | Pendiente | Pendiente | Debe ser cero |
| Teams Desktop / Web | Borrador de prueba | Pendiente | Pendiente | Pendiente | Debe ser cero |
| Outlook clásico / nuevo | Correo sin destinatario | Pendiente | Pendiente | Pendiente | Debe ser cero |
| VS Code | Archivo de texto temporal | Pendiente | Pendiente | Pendiente | No ejecutar código |

1. Con el contexto desactivado, pulsar `Ctrl+Alt+F9` desde el campo. Debe abrirse la búsqueda. Si el SO rechaza el atajo, revisar logs y cambiarlo; usar bandeja como alternativa.
2. Escribir `qa`, seleccionar, completar `[edit]`, cancelar. Comprobar que no cambian el destino ni el portapapeles.
3. Repetir y confirmar. El portapapeles contiene exactamente el texto; el campo externo permanece sin cambios y no se envía nada. El usuario decide cuándo pegar.
4. En equipo autorizado, activar lectura de prefijo bajo demanda en Ajustes. Escribir `:qa` y pulsar el atajo. Si el proveedor UIA es compatible, el buscador debe aparecer prellenado; si no, debe abrirse vacío. Confirmar que no hay modificación externa.
5. Cambiar el foco mientras se solicita la lectura: nunca se debe usar el texto de un foco distinto. Probar también un campo de contraseña ficticio: no debe leerse ni prellenarse. No usar información confidencial.
6. Activar el popup clásico de Windows en un control Edit compatible. F8 selecciona; escribir el comando completo no expande. Escape cancela. Enter no se usa como selección externa. Probar desactivación del motor.
7. Probar pérdida de foco, autoinicio HKCU, icono de bandeja y salida, escala 100/150/200%, dos pantallas y permisos estándar; probar también conflicto de atajo. No elevar ni cambiar políticas de seguridad para lograrlo.
8. En Manjaro, identificar X11/Wayland y KDE/GNOME/Xfce. En X11, verificar registro de atajos. En Wayland, configurar el comando `--search` en el escritorio y verificar apertura con una única instancia. Si el compositor bloquea el foco, usar menú de bandeja o ventana.
9. Generar paquetes en GitHub Actions, descargar y probar en equipos limpios sin Python, sin red y sin permisos de administración. Para Linux comprobar dependencias del escritorio/glibc en Manjaro. No considerar los runners equivalentes a equipos reales.
10. Verificar importación estática YAML, copia SQLite, restauración con la app cerrada, grandes bibliotecas, consumo, lectores de pantalla, temas y desinstalación/autoinicio.

**Criterio de bloqueo 1.0:** ningún envío involuntario; sin cambios en destino al cancelar; no captura en campos protegidos; compilaciones reproducibles; compatibilidad real con los destinos prioritarios. La edición externa automática y el autocompletado mientras se escribe en aplicaciones modernas siguen pendientes. El modo seguro actual copia únicamente después de confirmar.

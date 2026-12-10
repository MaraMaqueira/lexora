# Lista de aceptación pendiente

Ejecutar en Windows 10, Windows 11, Linux X11 y Linux Wayland por separado. No marcar aprobado sin evidencia. Usar datos ficticios.

| Prueba | Resultado esperado |
|---|---|
| Inicio sin red ni elevación | Biblioteca abre, datos locales |
| Bandeja y cierre | Activo/desactivado visible; ocultar, reabrir y salir sin proceso residual |
| Autoinicio | Arranca tras iniciar sesión; desactivar elimina entrada |
| Atajo de grupo/individual | Vista previa, ninguna inserción antes de confirmar |
| Conflicto de atajos | Rechazo interno, advertir conflicto externo cuando detectable (X11) |
| Edit Win32: prefijo, texto completo | Sugerencias sin expansión automática |
| Edit Win32: selección Enter y liberación | No se propaga mientras sugerencias activas |
| Escape y cambio de foco | No se modifica el destino anterior ni nuevo |
| Campos dinámicos | Cancelar no cambia portapapeles; confirmar copia texto exacto |
| Texto multilínea | No se simula Enter; copia conserva saltos |
| Navegador, Teams, WhatsApp, terminal | Modo manual, ningún pegado o envío automático |
| Password Win32 | No se crean sugerencias |
| Notepad clásico experimental | Solo tras confirmación, sufijo exacto y foco correcto; desactivar si falla |
| DPI 100/150/200% y pantallas múltiples | Documentar desviaciones, no certificar posicionamiento hasta corregir |
| 10.000 triggers y textos largos | Medir RAM, CPU, latencia y tamaño de base |
| Binario portable | Probar en máquina limpia sin Python ni Internet |
| Lectores de pantalla | Verificar Tab, nombres accesibles y contraste |

Limitaciones conocidas: hook Windows y bandeja no probados; X11 solo atajos, Wayland solo manual; no UI Automation/AT-SPI; no posicionamiento preciso multi-monitor; no medición de recursos; X11 detección de conflictos parcial; importación estática de Espanso; no instalador ni ejecutable incluido. No recomendar despliegue masivo hasta completar esta lista.

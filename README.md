# Lexora 0.3.0 — candidato Windows 11 / Manjaro

**Expansor inteligente de texto para Windows y Linux, diseñado para trabajar sin conexión.**

Lexora es una aplicación de escritorio independiente, inspirada en Espanso, que permite guardar textos reutilizables y encontrarlos mediante comandos cortos (triggers), atajos de teclado o un buscador. Está pensada para agilizar tareas repetitivas, atención al cliente, documentación y escritura cotidiana, manteniendo el control de lo que se inserta.

## Ejemplo rápido

Creá un trigger llamado `Saludo`, con el comando `:saludo` y el siguiente texto:

```text
Hola, [edit].

Gracias por tu consulta. Quedamos a disposición.
```

Buscá el trigger, seleccionalo y completá el campo editable. Al confirmar, Lexora copia el resultado al portapapeles para que puedas pegarlo manualmente. No envía mensajes automáticamente.

**Candidato de validación funcional, no versión de producción certificada.** Implementación original en Python, sin Espanso instalado ni código copiado de su repositorio. No utiliza red, telemetría, cuentas, servicios externos ni IA. La preparación inicial del entorno puede requerir descargar Python y dependencias; la ejecución posterior es offline.

## Prioridades de esta versión

Windows 11 (equipo personal y laboral): Chrome, WhatsApp, Teams, Outlook y Visual Studio Code. Linux: Manjaro, tanto como sea posible sin privilegios. Política de inserción conservadora: solo se confirma y copia el texto; no se realiza ninguna modificación automática de controles externos hasta disponer de evidencia de seguridad por aplicación.

| Plataforma | Función disponible | Estado de validación |
|---|---|---|
| Windows 11 / 10 | Búsqueda global por `Ctrl+Alt+F9` usando `RegisterHotKey`, sin hook obligatorio | Implementado; requiere prueba real |
| Chrome, WhatsApp, Teams, Outlook, VS Code | Selección, vista previa y copia; lectura de prefijo opcional al solicitar búsqueda mediante UI Automation | Experimental; requiere prueba por aplicación |
| Windows Edit clásico | Sugerencias al escribir prefijo, selección externa con F8 | Experimental; no se simula Enter |
| Manjaro X11 | Atajos registrados por Xlib, búsqueda y copia | Pruebas de GUI en Xvfb, no Manjaro real |
| Manjaro Wayland | Búsqueda desde bandeja/ventana o atajo del escritorio con `--search` | Señal local probada; falta compositor real |

## Ejecutar

Windows 10/11: Python 3.10+ con Tcl/Tk (instalación por usuario si hace falta). Abrir terminal en esta carpeta:

```bat
py -3 -m pip install --user -r requirements.txt
py -3 main.py --portable
```

Luego se puede abrir `iniciar_windows.bat` con doble clic. En Linux, Python 3.10+ y Tkinter (en algunas distribuciones `python3-tk` debe estar preinstalado por el administrador). Se recomienda un entorno virtual:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python main.py --portable
```

El inicio simultáneo de dos instancias con la misma biblioteca se bloquea. Si Python/Tkinter ya están disponibles, `python main.py --portable` abre la biblioteca aun sin paquetes opcionales; sin PyYAML no se puede importar/exportar YAML, sin pystray/Pillow no hay icono de bandeja, y sin python-xlib no hay atajos X11. No se exige elevación para ejecutar Lexora. Para instalar paquetes sin Internet, preparar en otra computadora compatible un directorio de wheels con `python -m pip download -r requirements.txt -d wheels`, transferirlo y ejecutar `python -m pip install --no-index --find-links wheels -r requirements.txt` dentro del entorno local. Los wheels deben corresponder a la versión de Python, arquitectura y SO.

Modo portable: almacena SQLite en `data/` al lado de `main.py` o del ejecutable. Sin `--portable` utiliza `%LOCALAPPDATA%/Lexora` o `$XDG_DATA_HOME/lexora` (por defecto `~/.local/share/lexora`). También admite `--data-dir RUTA`, `--background` y `--search` (abre la búsqueda de la instancia existente o inicia la biblioteca). No guardar la base en carpetas públicas o compartidas; no está cifrada. La opción de autoinicio modifica exclusivamente el registro HKCU o la carpeta de autoinicio XDG. Si se mueve la carpeta portable, volver a configurar el autoinicio.

## Compilar versión portable sin Python en el destino

Instalar `requirements-build.txt` en una máquina de construcción del mismo sistema operativo. Ejecutar `scripts/build_windows.bat` o `scripts/build_linux.sh`. PyInstaller prepara `dist/Lexora/`; copiar **toda** esa carpeta al destino y ejecutar `Lexora.exe --portable` o `./Lexora --portable`. No se requiere instalación del programa. No se incluye un EXE ni binario Linux en esta entrega: PyInstaller no estaba disponible en el entorno de validación. Para Windows, el script genera la biblioteca de tipos UI Automation antes de empaquetar. Los scripts tampoco se probaron. Construir Linux en una distribución compatible con los destinos (glibc y bibliotecas gráficas). En el destino debe existir una sesión gráfica y la integración de bandeja depende del escritorio.

## Compilar mediante GitHub Actions

Subir los archivos de esta carpeta, incluida `.github/workflows/build.yml`, a la raíz del repositorio. En GitHub, entrar en Actions → Test and build portable packages → Run workflow. Tras una ejecución exitosa, descargar `Lexora-windows-x64` o `Lexora-linux-x64` desde Artifacts. Descomprimir el artefacto y después el paquete interno, conservando toda la carpeta `Lexora`. En Windows abrir `Lexora.exe --portable`; en Linux `./Lexora --portable`. El flujo usa Internet únicamente para construir; la aplicación se ejecuta offline. Los runners no equivalen a una certificación en Windows 10/11 reales. Este flujo se ha preparado, no ejecutado aquí.

## Uso

- Crear un trigger desde Nuevo. Ejemplo `:saludo` con texto `Hola, [edit].\nGracias por tu consulta.`. Usar saltos reales de línea en el editor.
- Grupos: rutas como `Trabajo/Fibra/Cambio de titular`. Crear, mover y renombrar grupos desde el panel. Buscar por nombre, comando, grupo, atajo o contenido; doble clic para editar en administración.
- `Ctrl+Alt+F9`: búsqueda global (Windows/X11 compatibles). En búsqueda usar flechas, Enter o F8 para seleccionar, o el botón Seleccionar; clic en columna ✎ para editar. Configurar atajos de trigger y grupo desde el editor/panel.
- Confirmación: completar los campos numerados, editar el resultado y pulsar Confirmar y copiar. El texto se copia, **no se pega**. Cancelar no altera texto ni portapapeles. Pegarlo manualmente en el campo correcto y eliminar el prefijo manualmente si aún está escrito.
- Windows: los atajos globales se registran mediante `RegisterHotKey`; los conflictos detectados por Windows se informan en registros. El hook experimental se habilita únicamente si activás el autocompletado clásico. En los controles Edit compatibles, escribí `:` y elegí con F8. **Enter y Tab nunca se consumen para seleccionar en otra aplicación**; la tecla de selección configurable se aplica a la ventana de búsqueda propia.
- Windows, aplicaciones modernas: activá opcionalmente «Leer prefijo al abrir buscador global» en Ajustes. Escribí un prefijo (p. ej. `:sal`), pulsá `Ctrl+Alt+F9` y Lexora intentará obtener el token junto al cursor mediante UI Automation TextPattern2. Solo se intenta en procesos permitidos, controles Edit accesibles, no protegidos, con cursor activo. Si no es compatible, cambia el foco, falta el proveedor o pasan 450 ms, abre el buscador vacío. No hay detección automática mientras escribís en estas aplicaciones. No se borra el prefijo ni se pega automáticamente.
- Manjaro X11: atajos globales con python-xlib; no hay detección contextual global. En Wayland, usar bandeja/ventana o configurar un atajo de aplicación desde el escritorio: `python3 /ruta/lexora/main.py --portable --search` (o `/ruta/Lexora/Lexora --portable --search` en el binario). Usar rutas absolutas, la misma biblioteca y el mismo entorno Python. La señal abre la búsqueda, nunca ejecuta una plantilla. El compositor puede controlar el foco de la ventana. No requiere `/dev/input`, permisos elevados ni desactivar protecciones. Para identificar sesión: `echo "$XDG_SESSION_TYPE"`; escritorio: `echo "$XDG_CURRENT_DESKTOP"`.
- Ajustes: idioma ES/EN, tema claro/oscuro/automático (detección de Linux por variables de entorno), prefijo, atajo de búsqueda, selección, ranking por uso, ticker, inicio de sesión. La interfaz cambia de idioma; algunos mensajes técnicos de validación y estados de SO permanecen en inglés.
- Datos: importar JSON/YAML/CSV, exportar biblioteca y configuración JSON/YAML, exportar logs por separado, copia SQLite completa (incluye historial y logs). Para recuperar una copia, cerrar Lexora, conservar la base actual y sustituir `lexora.sqlite3` por la copia; eliminar archivos WAL/SHM residuales solo después de comprobar que no hay instancia abierta. La importación de biblioteca fusiona datos, no activa la configuración importada automáticamente. Los duplicados se omiten; conflictos de atajo abortan toda la transacción.
- Espanso: solo coincidencias estáticas `trigger`/`triggers` + `replace` (texto plano). Se rechazan variables, scripts, comandos, regex, aliases YAML, extensiones y demás campos no reconocidos. Revisar el informe previo. No se recorren automáticamente includes ni directorios.

## Privacidad del historial

Por defecto no se registra un evento individual por cada copia. En Configuración se puede activar el historial detallado local; desactivarlo detiene nuevas entradas, sin borrar las anteriores. Los contadores y la fecha del último uso por trigger se mantienen para estadísticas y búsqueda; desactivar el orden por uso no los elimina. Las copias SQLite incluyen los datos históricos existentes. Los registros técnicos ya no incluyen un evento por cada copia confirmada.

## Seguridad

No se simula Enter, Ctrl+V ni otras teclas de inserción. No se ejecutan comandos de plantillas ni importaciones. Por defecto solo se copia a solicitud explícita. El autocompletado de Windows limita detección a controles Edit no-password, mantiene un buffer acotado en memoria y lo descarta al perder contexto; no guarda las teclas. En aplicaciones modernas, UI Automation solo se consulta tras un atajo explícito y una opción desactivada por defecto: se solicita un máximo de 81 caracteres junto al cursor, no el documento completo, y se descarta todo excepto el token del prefijo. Se rechazan controles con protección desconocida, procesos no permitidos, controles no editables y resultados obsoletos. No se garantiza identificar todos los campos sensibles personalizados de terceros; no activar detección contextual en equipos laborales sin autorización. Desactivar el motor si se trabaja con información sensible; el portapapeles del sistema puede sincronizarse por mecanismos externos a Lexora. No se garantiza que una aplicación externa no envíe contenido al pegar manualmente. Se retiró la edición de controles externos. El programa no borra el comando, no pega ni envía por cuenta propia. El usuario debe eliminar el prefijo y pegar el resultado manualmente. No hay inserción pendiente que restaure foco después de un diálogo.

## Arquitectura y decisiones

Python + Tkinter + SQLite: interfaz nativa clásica y biblioteca estándar, mantenimiento accesible. PySide6 sería preferible para UX avanzada, accesibilidad y múltiples pantallas; Rust ofrece rendimiento y binarios nativos a cambio de mayor dificultad; C++/Qt ofrece control y madurez con mayor coste de mantenimiento; Electron añade un runtime más pesado. Se eligió Tkinter para poder probar una interfaz real en el entorno disponible. El objetivo de bajo consumo no fue medido.

```
main.py                 Entrada de aplicación
lexora/core.py          Modelo, ranking fuzzy, campos, prefijos, atajos
lexora/store.py         SQLite, validación, intercambio, historial, logs, backup
lexora/platforms.py     Win32, X11, fallback, autoinicio, copia manual
lexora/instance.py      Bloqueo por biblioteca
lexora/activation.py    Señal local de búsqueda (Wayland y otros)
lexora/win_hotkeys.py   Registro de atajos nativo de Windows
lexora/uia_context.py   Lectura opcional y acotada por UI Automation
lexora/ui.py            Bandeja, ventanas, búsqueda, sugerencias, configuración
scripts/                Construcción por sistema operativo
tests/                  Pruebas del dominio, almacenamiento, seguridad y UI
```

Separar en el futuro `ui.py` por ventanas y `platforms.py` por backend. Esta versión concentra componentes relacionados para reducir archivos y dependencias; no implementa todos los módulos como archivos independientes.

## Copias SQLite seguras

La copia se construye en un archivo temporal exclusivo, se verifica con SQLite y solo entonces reemplaza el destino. No selecciones una base abierta por otra aplicación; se rechazan enlaces simbólicos, archivos auxiliares SQLite existentes y destinos que coincidan con la biblioteca activa o sus archivos auxiliares. Si falla el reemplazo, se conserva la copia anterior. Las copias contienen la biblioteca y sus datos locales: guardalas en un lugar privado.

## Alcance y pruebas

Ejecutar `python -m unittest discover -s tests -v`; en Linux sin pantalla, `xvfb-run -a python -m unittest discover -s tests -v`. Validación realizada en Linux con Xvfb: 36 pruebas pasadas (dominio, persistencia, importación, backup, interfaz, señales de instancia, lógica de atajos y UI Automation simulado). No se verificó Windows, bandeja real, autoinicio real, rendimiento, escalado DPI/monitores múltiples, hook nativo, UI Automation real, lectores de pantalla ni empaquetado PyInstaller. Ver `QA.md` para pruebas pendientes. El posicionamiento usa el rectángulo del control Win32 o puntero y límites de pantalla Tk; no tiene soporte multi-monitor preciso. El gestor tiene vista previa lateral y editor modal, no edición lateral inline. No se ofrece restauración gráfica de backups, deshacer persiste solo en sesión, ni una instalación autónoma ya compilada.

## Referencias

- Espanso: https://github.com/espanso/espanso (GPL-3.0; referencia funcional, no código reutilizado).
- Formato YAML: https://espanso.org/docs/configuration/basics/
- Registro de atajos Windows: https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-registerhotkey
- UI Automation: https://learn.microsoft.com/en-us/windows/win32/api/uiautomationclient/nf-uiautomationclient-iuiautomationtextpattern2-getcaretrange
- Windows Edit: https://learn.microsoft.com/en-us/windows/win32/controls/edit-controls
- EM_REPLACESEL: https://learn.microsoft.com/en-us/windows/win32/controls/em-replacesel
- Python Tkinter: https://docs.python.org/3/library/tkinter.html
- SQLite: https://docs.python.org/3/library/sqlite3.html
- PyInstaller: https://pyinstaller.org/en/stable/

## Publicación en GitHub

Este ZIP contiene el código fuente; no contiene datos de usuario, tokens ni bases de datos. Subir **el contenido**, incluidas las carpetas `lexora`, `tests`, `scripts`, `examples` y `.github`, a la raíz de `MaraMaqueira/lexora`. Si ya existe un README, sustituirlo por este. Para evitar omitir carpetas ocultas, se incluye `scripts/publicar_github.ps1`, una utilidad de desarrollo separada del programa: requiere Git y autenticación normal de GitHub, clona el repositorio en una carpeta nueva, copia únicamente los archivos de distribución, muestra el diff y pide confirmación antes de crear y subir un commit. No usar credenciales en texto plano ni forzar un push. Alternativamente, usar GitHub Desktop o la interfaz web.

Las exportaciones JSON/YAML usan un archivo temporal exclusivo en la carpeta de destino y reemplazo atómico. Si falla el reemplazo, se conserva el archivo anterior.


### Medir rendimiento de búsqueda

Ejecutar `python scripts/benchmark_search.py` desde la raíz. Mide medianas de tres búsquedas sintéticas por tamaño (100, 1.000 y 10.000 textos), sin leer bibliotecas personales. Los tiempos dependen del equipo; no son una garantía de latencia.

### Rendimiento de búsqueda

La búsqueda aproximada reutiliza hasta 512 resultados de similitud dentro de una consulta; la caché se descarta al terminar y no escribe datos en disco. El benchmark sintético se ejecuta con `python scripts/benchmark_search.py`.

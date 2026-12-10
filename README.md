# Lexora

**Expansor inteligente de texto para Windows y Linux, diseñado para trabajar sin conexión.**

Lexora es una aplicación de escritorio independiente, inspirada en Espanso, que permite guardar textos reutilizables y encontrarlos mediante comandos cortos (triggers), atajos de teclado o un buscador. Está pensada para agilizar tareas repetitivas, atención al cliente, documentación y escritura cotidiana, manteniendo el control de lo que se inserta.

**Versión 0.1 · Prototipo funcional en desarrollo · Python / Tkinter / SQLite**

## Ejemplo rápido

Creá un trigger llamado `Saludo`, con el comando `:saludo` y el siguiente texto:

```text
Hola, [edit].

Gracias por tu consulta. Quedamos a disposición.
```

Buscá el trigger, seleccionalo y completá el campo editable. Al confirmar, Lexora copia el resultado al portapapeles para que puedas pegarlo manualmente. No envía mensajes automáticamente.

## Funciones principales

- Biblioteca de triggers con grupos y subgrupos.
- Búsqueda local aproximada, insensible a tildes y mayúsculas.
- Campos dinámicos `[edit]` con vista previa y confirmación.
- Atajos individuales y de grupo, sujetos a compatibilidad del sistema.
- Importación de coincidencias estáticas de Espanso (YAML), JSON y CSV.
- Exportación, estadísticas, logs y respaldo local de SQLite.
- Interfaz en español e inglés, temas claro y oscuro.
- Bandeja del sistema, autoinicio y autocompletado contextual en fase de validación.

---

**Prototipo funcional de ingeniería, no versión de producción certificada.** Implementación original en Python, sin Espanso instalado ni código copiado de su repositorio. No utiliza red, telemetría, cuentas, servicios externos ni IA. La preparación inicial del entorno puede requerir descargar Python y dependencias; la ejecución posterior es offline.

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

Si Python/Tkinter ya están disponibles, `python main.py --portable` abre la biblioteca aun sin paquetes opcionales; sin PyYAML no se puede importar/exportar YAML, sin pystray/Pillow no hay icono de bandeja, y sin python-xlib no hay atajos X11. No se exige elevación para ejecutar Lexora. Para instalar paquetes sin Internet, preparar en otra computadora compatible un directorio de wheels con `python -m pip download -r requirements.txt -d wheels`, transferirlo y ejecutar `python -m pip install --no-index --find-links wheels -r requirements.txt` dentro del entorno local. Los wheels deben corresponder a la versión de Python, arquitectura y SO.

Modo portable: almacena SQLite en `data/` al lado de `main.py` o del ejecutable. Sin `--portable` utiliza `%LOCALAPPDATA%/Lexora` o `$XDG_DATA_HOME/lexora` (por defecto `~/.local/share/lexora`). También admite `--data-dir RUTA` y `--background`. No guardar la base en carpetas públicas o compartidas; no está cifrada. La opción de autoinicio modifica exclusivamente el registro HKCU o la carpeta de autoinicio XDG. Si se mueve la carpeta portable, volver a configurar el autoinicio.

## Compilar versión portable sin Python en el destino

Instalar `requirements-build.txt` en una máquina de construcción del mismo sistema operativo. Ejecutar `scripts/build_windows.bat` o `scripts/build_linux.sh`. PyInstaller prepara `dist/Lexora/`; copiar **toda** esa carpeta al destino y ejecutar `Lexora.exe --portable` o `./Lexora --portable`. No se requiere instalación del programa. No se incluye un EXE ni binario Linux en esta entrega: PyInstaller no estaba disponible en el entorno de validación. Los scripts tampoco se probaron. Construir Linux en una distribución compatible con los destinos (glibc y bibliotecas gráficas). En el destino debe existir una sesión gráfica y la integración de bandeja depende del escritorio.

## Uso

- Crear un trigger desde Nuevo. Ejemplo `:saludo` con texto `Hola, [edit].\nGracias por tu consulta.`. Usar saltos reales de línea en el editor.
- Grupos: rutas como `Trabajo/Fibra/Cambio de titular`. Crear, mover y renombrar grupos desde el panel. Buscar por nombre, comando, grupo, atajo o contenido; doble clic para editar en administración.
- `Ctrl+Alt+F9`: búsqueda global (Windows/X11 compatibles). En búsqueda usar flechas, Enter para seleccionar o el botón Seleccionar; clic en columna ✎ para editar. Configurar atajos de trigger y grupo desde el editor/panel.
- Confirmación: completar los campos numerados, editar el resultado y pulsar Confirmar y copiar. El texto se copia, **no se pega**. Cancelar no altera texto ni portapapeles. Pegarlo manualmente en el campo correcto y eliminar el prefijo manualmente si aún está escrito.
- Windows: autocompletado experimental de controles Win32 de clase Edit no protegidos; escribir `:` (configurable), navegar sugerencias y confirmar. No se expande al escribir el comando completo. Se consume la pulsación de selección solo cuando el motor está armado. Por defecto abre vista previa y copia después de confirmación. La edición directa experimental se restringe al Bloc de notas clásico del sistema y a plantillas sin campos. No activarla en una máquina de producción antes de verificarla.
- Linux X11: atajos globales con python-xlib; no hay detección contextual global. Wayland: interfaz, búsqueda y copia manual; sin captura global. Se evitan mecanismos invasivos como leer `/dev/input`.
- Ajustes: idioma ES/EN, tema claro/oscuro/automático (detección de Linux por variables de entorno), prefijo, atajo de búsqueda, selección, ranking por uso, ticker, inicio de sesión. La interfaz cambia de idioma; algunos mensajes técnicos de validación y estados de SO permanecen en inglés.
- Datos: importar JSON/YAML/CSV, exportar biblioteca y configuración JSON/YAML, exportar logs por separado, copia SQLite completa (incluye historial y logs). Para recuperar una copia, cerrar Lexora, conservar la base actual y sustituir `lexora.sqlite3` por la copia; eliminar archivos WAL/SHM residuales solo después de comprobar que no hay instancia abierta. La importación de biblioteca fusiona datos, no activa la configuración importada automáticamente. Los duplicados se omiten; conflictos de atajo abortan toda la transacción.
- Espanso: solo coincidencias estáticas `trigger`/`triggers` + `replace` (texto plano). Se rechazan variables, scripts, comandos, regex, aliases YAML, extensiones y demás campos no reconocidos. Revisar el informe previo. No se recorren automáticamente includes ni directorios.

## Seguridad

No se simula Enter, Ctrl+V ni otras teclas de inserción. No se ejecutan comandos de plantillas ni importaciones. Por defecto solo se copia a solicitud explícita. El autocompletado de Windows limita detección a controles Edit no-password, mantiene un buffer acotado en memoria y lo descarta al perder contexto; no guarda las teclas. No se garantiza identificar todos los campos sensibles personalizados de terceros. Desactivar el motor si se trabaja con información sensible; el portapapeles del sistema puede sincronizarse por mecanismos externos a Lexora. No se garantiza que una aplicación externa no envíe contenido al pegar manualmente. La edición nativa está desactivada por defecto y se limita a un ejecutable y control conocidos, comprueba foco y sufijo antes de mutar texto; todavía requiere validación real y existe una ventana de carrera entre comprobación y modificación. No hay inserción pendiente que restaure foco después de un diálogo.

## Arquitectura y decisiones

Python + Tkinter + SQLite: interfaz nativa clásica y biblioteca estándar, mantenimiento accesible. PySide6 sería preferible para UX avanzada, accesibilidad y múltiples pantallas; Rust ofrece rendimiento y binarios nativos a cambio de mayor dificultad; C++/Qt ofrece control y madurez con mayor coste de mantenimiento; Electron añade un runtime más pesado. Se eligió Tkinter para poder probar una interfaz real en el entorno disponible. El objetivo de bajo consumo no fue medido.

```
main.py                 Entrada de aplicación
lexora/core.py          Modelo, ranking fuzzy, campos, prefijos, atajos
lexora/store.py         SQLite, validación, intercambio, historial, logs, backup
lexora/platforms.py     Win32, X11, fallback, autoinicio, inserción experimental
lexora/ui.py            Bandeja, ventanas, búsqueda, sugerencias, configuración
scripts/                Construcción por sistema operativo
tests/                  Pruebas del dominio, almacenamiento, seguridad y UI
```

Separar en el futuro `ui.py` por ventanas y `platforms.py` por backend. Esta versión concentra componentes relacionados para reducir archivos y dependencias; no implementa todos los módulos como archivos independientes.

## Alcance y pruebas

Ejecutar `python -m unittest discover -s tests -v`; en Linux sin pantalla, `xvfb-run -a python -m unittest discover -s tests -v`. Validación realizada en Linux con Xvfb: 14 pruebas pasadas (dominio, persistencia, importación, backup y apertura de ventanas). No se verificó Windows, bandeja real, autoinicio real, rendimiento, escalado DPI/monitores múltiples, hook nativo, lectores de pantalla ni empaquetado PyInstaller. Ver `QA.md` para pruebas pendientes. El posicionamiento usa el rectángulo del control Win32 o puntero y límites de pantalla Tk; no tiene soporte multi-monitor preciso. El gestor tiene vista previa lateral y editor modal, no edición lateral inline. No se ofrece restauración gráfica de backups, deshacer persiste solo en sesión, ni una instalación autónoma ya compilada.

## Referencias

- Espanso: https://github.com/espanso/espanso (GPL-3.0; referencia funcional, no código reutilizado).
- Formato YAML: https://espanso.org/docs/configuration/basics/
- Windows Edit: https://learn.microsoft.com/en-us/windows/win32/controls/edit-controls
- EM_REPLACESEL: https://learn.microsoft.com/en-us/windows/win32/controls/em-replacesel
- Python Tkinter: https://docs.python.org/3/library/tkinter.html
- SQLite: https://docs.python.org/3/library/sqlite3.html
- PyInstaller: https://pyinstaller.org/en/stable/
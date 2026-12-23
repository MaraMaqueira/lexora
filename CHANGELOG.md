# Changelog

## En desarrollo — privacidad y rendimiento

- Identidad editorial: crema e índigo en tema claro, celeste decorativo y coral en bandeja; texto de selección oscuro sobre azul en tema oscuro. Se conserva la detección automática del tema.

- Activación local: tolerancia acotada de un segundo a diferencias entre reloj y fecha del archivo; conserva caducidad y consumo único. Regresión para fechas ligeramente futuras y rechazo de fechas futuras fuera del margen. Corrección candidata al fallo de CI Windows, pendiente de confirmación.

- Caché acotada de similitud por búsqueda (512 entradas), reutiliza campos repetidos sin persistir contenido ni alterar el ranking. Tres pruebas de regresión.

- Búsqueda aproximada: evita comparar palabras repetidas o equivalentes tras truncarlas, manteniendo el límite original de 120 palabras y el ranking. Cuatro pruebas de regresión.

- Búsqueda: normalización ASCII rápida, omisión de campos vacíos y salida temprana ante coincidencias exactas, sin cambiar el ranking. Benchmark sintético reproducible y cuatro pruebas de regresión.

- Copias SQLite con reemplazo atómico, comprobación de integridad y protección de archivos auxiliares de la biblioteca activa. Cinco pruebas de regresión añadidas.

- Historial detallado de copias desactivado por defecto, con opción bilingüe explícita. Se conservan estadísticas agregadas e historial previo; no se registra cada copia en logs técnicos.

## 0.3.0 — candidato Windows 11 / Manjaro

- Atajos Windows con RegisterHotKey y avisos de conflictos; hook clásico solo cuando se habilita.
- Selección externa F8 exclusivamente: Enter no se usa para elegir en otra aplicación.
- Búsqueda iniciada por el usuario con lectura opcional y acotada UI Automation para las cinco aplicaciones prioritarias.
- Activación de búsqueda mediante `--search` y señal local expirable para Wayland.
- Ranking en dos etapas: evita cálculo fuzzy cuando ya existe coincidencia directa.
- 36 pruebas aprobadas bajo Linux/Xvfb (incluidas simulaciones, no certificación Win32).
- Actualización de empaquetado Windows con biblioteca de tipos UI Automation.
- Se conserva el portapapeles como único mecanismo de transferencia hasta validar inserción segura.

## 0.2.0 — candidato de validación

- Bloqueo por biblioteca para evitar escrituras concurrentes de dos instancias.
- Autocompletado contextual Win32 requiere activar una opción explícita; no se registran teclas.
- F8 es la selección inicial para nuevas bibliotecas (Enter y Tab siguen disponibles).
- La selección contextual verifica la identidad del campo y del candidato. Las confirmaciones se invalidan al recargar, editar o desactivar.
- Confirmación con campos dinámicos desplazables, navegación por Tab y edición final separada de la vista previa automática.
- Esta versión solo copia tras confirmación; se eliminó la edición externa nativa no validada.
- Deshacer preserva estadísticas actuales; protege copias SQLite sobre la base abierta.
- No oculta la aplicación hasta que la bandeja esté disponible.
- Flujo CI para probar y empaquetar Windows x64/Linux x64.
- 22 pruebas automatizadas ejecutadas en Linux/Xvfb; la validación nativa y el empaquetado aún requieren ejecución en los destinos.

## Próxima versión (sin publicar)

- Exportación JSON/YAML con archivo temporal exclusivo y reemplazo atómico; evita seguir enlaces simbólicos temporales preexistentes y limpia residuos si falla el reemplazo.

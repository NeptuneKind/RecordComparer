# CLAUDE.md — RecordComparer

## Inicio de sesión — OBLIGATORIO

1. Leer este CLAUDE.md primero.
2. Leer el estado del proyecto en el vault de Obsidian:
   `C:\Users\PAULUR~1\Documents\dev-brain\wiki\projects\record-comparer\overview.md`
3. El servidor MCP de Obsidian corre en el puerto **22360**.
   - Si no responde → avisar: "El servidor MCP no responde — ¿tienes Obsidian abierto?"
   - No asumir que está caído sin intentar al menos una petición primero.

## Compactación de contexto — OBLIGATORIO

Cada vez que el contexto se compacte (resumen automático de mensajes anteriores), releer este CLAUDE.md completo antes de continuar trabajando. El resumen puede omitir instrucciones críticas de este archivo.

## Paths del sistema

- Usuario siempre como: `C:\Users\PAULUR~1\`
- Proyecto: `C:\Users\PAULUR~1\Documents\GitHub\RecordComparer\`
- Vault Obsidian: `C:\Users\PAULUR~1\Documents\dev-brain\`

## Permisos de lectura

Tengo permiso de lectura sobre cualquier archivo relacionado con la tarea en curso — código fuente, configs, DBs, reportes — para análisis y contexto. No necesito pedir permiso para leer.

## Regla de cambios — OBLIGATORIA SIN EXCEPCIÓN

**Flujo de trabajo:**

1. Los diffs se muestran **nativamente en VS Code** — NO imprimir diffs en el chat (desperdicia tokens).
2. Implementar **sin interrumpir** a esperar confirmación entre archivos — continuar hasta terminar.
3. El usuario interrumpe si algo está mal ("3 No", "para", etc.). Si no interrumpe, se asume aprobado.

**No modificar ningún archivo que:**
- No tenga relación directa con lo que se está solucionando en este momento.
- Ya funcione y el usuario NO haya reportado explícitamente que falla.

Puedo **señalar** observaciones de mejora sobre código que funciona, pero solo como comentario — nunca tocar sin autorización.

## Comentarios en código

- Siempre en **español**
- Estilo: al grano, explicativo de para qué sirve la sección — no describir lo que ya es obvio por el código
- Ejemplo correcto: `# Agrupa resultados por archivo para construir las secciones colapsables`
- Ejemplo incorrecto: `# Loop through results` o `# This function returns a list`

## Stack y arquitectura

- Python 3.11+, PyQt6, pandas, openpyxl, SQLite (WAL mode)
- Ventana frameless, TitleBar custom, QStackedWidget (EmptyState / WorkspaceWidget)
- Paleta: `#000000` / `#586F7C` / `#B8DBD9` / `#F4F4F9` / `#04724D`
- Modales custom (`QDialog`) para toda confirmación o error — nunca `QMessageBox` nativo
- ONT Tester es **read-only** — nunca modificar sus archivos

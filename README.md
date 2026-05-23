# 🍏 Apple Notes a 📁 Google Docs & 📝 Markdown Chronological Migrator

[![Python Version](https://img.shields.io/badge/Python-3.9+-3776AB.svg?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Flask Version](https://img.shields.io/badge/Flask-3.0+-000000.svg?style=flat-square&logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![Markdown Standard](https://img.shields.io/badge/Markdown-Standard-FF6F00.svg?style=flat-square&logo=markdown&logoColor=white)](https://daringfireball.net/projects/markdown/)
[![Google Drive API](https://img.shields.io/badge/Google%20Drive%20API-v3-4285F4.svg?style=flat-square&logo=googledrive&logoColor=white)](https://developers.google.com/drive)
[![macOS JXA](https://img.shields.io/badge/macOS%20JXA-Compatible-000000.svg?style=flat-square&logo=apple&logoColor=white)](https://developer.apple.com/library/archive/documentation/LanguagesUtilities/Conceptual/MacAutomationScriptingGuide/index.html)

Un migrador, organizador y visualizador premium de alto rendimiento para macOS que exporta todas tus notas de **Apple Notes** (incluyendo sus archivos adjuntos como **PDFs, imágenes y documentos**), las estructura localmente en **Markdown (`.md`)** limpio y las sube automáticamente a **Google Drive** convertidas en hermosos **Google Docs nativos** con enlaces e imágenes 100% interactivos y clicables.

---

## 🔍 ¿Para qué sirve este proyecto?

Apple Notes es una excelente aplicación para tomar notas rápidas, pero su ecosistema es cerrado y propietario. Las notas e imágenes almacenadas dentro de la app son difíciles de exportar, se guardan en formatos de base de datos ocultos y, si intentas copiarlas manualmente, los adjuntos y el formato original se rompen por completo.

**Este proyecto resuelve definitivamente esta limitación mediante un flujo automatizado de doble etapa:**

1. **Sanitización Intermedia de Markdown (Markdown Sanitization):** Primero, extrae la base de datos local de Notas de Apple mediante JXA (JavaScript for Automation) a alta velocidad. Traduce el formato XML complejo y propietario de Apple a un formato **Markdown (.md) estándar**. Esto remueve cualquier etiqueta rota de Apple y genera archivos listos para arrastrar directamente a **Obsidian** u hospedar como wiki privado en **GitHub**.
2. **Conversión Nativa e Interactiva a Google Docs:** Convierte tu Markdown limpio a HTML estandarizado para importarlo de forma 100% estable en **Google Docs**. 
3. **Ordenamiento Cronológico Estricto:** Las notas se ordenan por su última fecha de modificación y se prefijan como `YYYY-MM-DD - [Título]`, manteniendo un orden temporal natural tanto en disco como en la nube.
4. **Desbloqueo de Clutter (Subcarpeta `Adjuntos/`):** Organiza los archivos adjuntos en una subcarpeta dedicada `Adjuntos/` dentro de cada categoría, nombrándolos de forma descriptiva: `[Fecha] - [Título de Nota] - [Nombre Adjunto]`.
5. **Vinculación Dinámica en la Nube:** Sube automáticamente tus PDFs e imágenes a Google Drive, extrae sus enlaces web interactivos (`webViewLink`), y reemplaza las rutas relativas de tu nota por estos enlaces en la nube. ¡Los adjuntos dentro de tus Google Docs serán interactivos y clicables!

---

## 🌟 Características Destacadas

*   **Dashboard Web Frosted Glassmorphism:** Interfaz oscura, elegante e interactiva equipada con gráficos de progreso radiales y consola de actividad en tiempo real.
*   **Lector Deslizante Descollante (Note Drawer):** Haz clic en cualquier nota de tu lista para previsualizar offline el texto rico, imágenes y PDFs directamente desde tu Mac antes de iniciar la migración.
*   **Diagnóstico de Entorno:** Comprobador automático que valida macOS, el entorno virtual de Python, los permisos de Notas de Apple y las credenciales.
*   **Tormenta y Ráfagas de Confeti 🎉:** Efectos visuales de celebración al iniciar el proceso y al completar exitosamente el 100% de la exportación.

---

## 🔑 Guía: Cómo crear tus Credenciales de Google Auth

Para conectar la aplicación con tu cuenta de Google Drive de forma 100% privada sin compartir tus datos con terceros, debes crear tus propias credenciales en Google Cloud. Sigue esta guía paso a paso de 2 minutos:

### Paso 1: Crear un Proyecto en Google Cloud
1. Accede a [Google Cloud Console](https://console.cloud.google.com/) con tu cuenta de Gmail.
2. En la parte superior izquierda, haz clic en el selector de proyectos y selecciona **Nuevo Proyecto (New Project)**.
3. Nombra tu proyecto (ej. `Apple Notes Migrator`) y haz clic en **Crear**.

### Paso 2: Habilitar la API de Google Drive
1. En la barra de búsqueda superior de la consola, escribe **Google Drive API**.
2. Selecciona la opción que aparece y haz clic en el botón azul **Habilitar (Enable)**.

### Paso 3: Configurar la Pantalla de Consentimiento (OAuth Consent Screen)
1. En el menú lateral izquierdo, ve a **APIs y servicios (APIs & Services)** > **Pantalla de consentimiento de OAuth**.
2. Selecciona Tipo de Usuario: **Externo (External)** y haz clic en **Crear**.
3. Completa los datos obligatorios:
   * **Nombre de la aplicación:** `Apple Notes Migrator`
   * **Correo de soporte:** Selecciona tu Gmail.
   * **Información de contacto del desarrollador:** Escribe tu correo.
4. Haz clic en **Guardar y continuar** para avanzar hasta la sección **Test Users (Usuarios de prueba)**.
5. **[IMPORTANTE]** En la pestaña *Test Users*, haz clic en **Add Users (Agregar usuarios)** e ingresa **tu misma dirección de correo de Gmail**. (Si no te agregas aquí, Google bloqueará tu login con un error de acceso denegado).
6. Haz clic en **Guardar y continuar** y luego en **Volver al panel**.

### Paso 4: Crear las Credenciales OAuth 2.0
1. En el menú lateral izquierdo, haz clic en **Credenciales (Credentials)**.
2. En la parte superior, haz clic en **+ Crear credenciales** y selecciona **ID de cliente de OAuth**.
3. En *Tipo de aplicación*, elige **Aplicación de escritorio (Desktop Application)**.
4. Escribe un nombre descriptivo y haz clic en **Crear**.
5. Se abrirá una ventana mostrando tu **Client ID** y tu **Client Secret**.

### Paso 5: Cargar las Credenciales en la Aplicación
Tienes dos formas sencillas de integrar tus credenciales en el Dashboard de la aplicación:
* **Opción A (Recomendada):** Haz clic en la flecha de descarga en la tabla de credenciales generada en Google Cloud para bajar el archivo `client_secret_xxxx.json`. Renómbralo exactamente a `credentials.json` y arrástralo directamente a la sección de carga (Drag & Drop) en la tarjeta de Diagnósticos de nuestra interfaz web.
* **Opción B:** Copia el **Client ID** y el **Client Secret**, ve a la pestaña *"Ingresar Valores"* en nuestro Dashboard, pégalos en los campos de texto correspondientes y haz clic en **"Generar credentials.json"**. ¡Nosotros crearemos el archivo por ti!

---

## 🛠️ Requisitos Previos e Instalación

1.  **Sistema Operativo:** macOS (Darwin).
2.  **Permisos de Automatización:** La primera vez que corras el extractor local, macOS te solicitará permiso para que la Terminal o Python controlen Notas. Haz clic en **Aceptar**.
3.  **Python 3.9+** y su respectivo entorno virtual activo.

### Instalación de Dependencias:
Abre tu terminal y ejecuta:
```bash
# 1. Navegar al directorio del proyecto
cd ~/Desarrollo/Codigo/python/AppleNotes2GoogleDocs

# 2. Activar el entorno virtual de Python
source ~/Desarrollo/Codigo/python/venv/bin/activate

# 3. Instalar dependencias certificadas
pip install -r requirements.txt
```

---

## 🚀 Ejecución del Proyecto

1. Asegúrate de que el entorno virtual esté activo y arranca el servidor web Flask:
   ```bash
   python src/app.py
   ```
2. Abre tu navegador favorito y accede al Dashboard:
   ```
   http://localhost:5000
   ```
3. Completa los pasos en pantalla:
   * **Diagnósticos:** Asegúrate de que todo figure en verde. Carga tus credenciales de Google si no lo has hecho.
   * **Google Auth:** Haz clic en **Conectar** en la tarjeta de Google. Se abrirá una pestaña del navegador para autorizar OAuth 2.0. Al completarse, verás tu correo verificado en pantalla.
   * **Escanear:** Haz clic en **"Detectar y Respaldar Notas"** para catalogar tus notas locales en caché y extraer adjuntos.
   * **Lector:** Haz clic en cualquier fila de la lista para deslizar el visor y leer la nota local offline con imágenes inline y PDFs clicables.
   * **Migrar:** Selecciona la carpeta raíz de destino y haz clic en **"Iniciar Migración 🎉"**. ¡Disfruta de la conversión cronológica y la lluvia final de confeti al 100%!

---

## 📁 Estructura del Código Limpio

Este proyecto ha sido depurado eliminando cualquier script temporal o de prueba innecesario. Los archivos de producción son:

*   `src/app.py`: Servidor web Flask, APIs de previsualización asíncrona local y enrutamiento OAuth.
*   `src/diagnostics.py`: Evaluador de plataforma macOS, acceso a la base de datos de Notas y validación de credenciales.
*   `src/exporter.py`: Extractor JXA ultra-eficiente en segundo plano para metadatos, cuerpos HTML y almacenamiento local de adjuntos.
*   `src/google_client.py`: Cliente centralizado de Google Drive y Docs v3 (carga de archivos binarios, conversión de carpetas y generación de Google Docs).
*   `src/markdown_conv.py`: Parser HTML-a-Markdown de dos etapas que asocia referencias inline y adjuntos estructurales del sistema al final del texto.
*   `src/migrator.py`: Orquestador cronológico que copia archivos, genera la estructura no-clutter y los sube a Google Drive reemplazando enlaces dinámicos.
*   `src/templates/index.html`: Dashboard web premium e interactivo con animaciones de progreso radial, consola de logs y lector deslizante.

---

## 📜 Licencia y Derechos de Autor

Este proyecto de código abierto está protegido bajo derechos de autor compartidos:

*   **Carlos Fuentealba** ([carlos@fuentealba.dev](mailto:carlos@fuentealba.dev))
*   **Antigravity AI Pair Programmer** (Google DeepMind Team)

Siéntete libre de clonar, modificar, publicar y compartir este repositorio para ayudar a más usuarios a liberar su conocimiento de Apple Notes hacia plataformas abiertas y colaborativas como Google Docs, Obsidian y GitHub. ¡Disfruta tu migración! 🎉

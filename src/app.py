import os
import sys
import json
import threading
import re

# Permite ejecutar directamente python3 src/app.py añadiendo la raíz al PATH de importación
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from flask import Flask, render_template, jsonify, request, send_from_directory
from src import diagnostics
from src import exporter
from src.google_client import GoogleDriveClient
from src.migrator import Migrator

app = Flask(__name__)

# Global instances and lock
google_client = GoogleDriveClient()
migrator = None
migration_thread = None
export_thread = None
is_exporting = False
export_error = None

# Ensure workspace paths are correct
WORKSPACE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CACHE_DIR = os.path.join(WORKSPACE_DIR, ".cache")
os.makedirs(CACHE_DIR, exist_ok=True)

# Helper to check if credentials.json is present
def get_credentials_status():
    cred_path = os.path.join(WORKSPACE_DIR, "credentials.json")
    return os.path.exists(cred_path)

@app.route("/")
def index():
    """
    Renders the main dashboard page.
    """
    return render_template("index.html")

@app.route("/api/diagnostics")
def api_diagnostics():
    """
    Runs and returns system and environment checks.
    """
    results = diagnostics.run_diagnostics()
    return jsonify(results)

# ----------------- Local Attachment Serving -----------------

@app.route("/attachments/<safe_note_id>/<path:filename>")
def serve_attachment(safe_note_id, filename):
    """
    Serves extracted note attachments dynamically from the local cache.
    """
    attachments_dir = os.path.join(CACHE_DIR, "attachments", safe_note_id)
    if os.path.exists(attachments_dir):
        return send_from_directory(attachments_dir, filename)
    return jsonify({"status": "failed", "message": "Adjunto no encontrado."}), 404

# ----------------- Interactive HTML Note Viewer -----------------

@app.route("/api/notes/view/<note_id>")
def api_note_view(note_id):
    """
    Retrieves note details and updates JXA custom XML objects into beautiful,
    web-native images or clickable documents.
    """
    status = exporter.get_local_export_status()
    if not status["exists"]:
        return jsonify({"status": "failed", "message": "No hay notas escaneadas."}), 404
        
    matched_note = None
    for note in status["data"]:
        if note["id"] == note_id:
            matched_note = note
            break
            
    if not matched_note:
        return jsonify({"status": "failed", "message": "Nota no encontrada en la exportación."}), 404
        
    html_body = matched_note.get("body", "<div>Nota vacía</div>")
    attachments = matched_note.get("attachments", [])
    safe_note_id = re.sub(r'[^a-zA-Z0-9]', '_', note_id)
    
    # Replace custom Apple Notes object tags in JXA
    processed_att_ids = set()
    
    def replace_attachment(match):
        attrs = match.group(1)
        att_id_match = re.search(r'data-attachment-id=["\']([^"\']+)["\']', attrs)
        if not att_id_match:
            return match.group(0)
            
        att_id = att_id_match.group(1)
        matched_att = None
        
        for att in attachments:
            full_id = att.get("id", "")
            if full_id.endswith(att_id) or att_id in full_id or att.get("content_id") == att_id:
                matched_att = att
                break
                
        if matched_att:
            processed_att_ids.add(matched_att["id"])
            filename = matched_att["name"]
            web_path = f"/attachments/{safe_note_id}/{filename}"
            ext = filename.lower().split('.')[-1] if '.' in filename else ''
            
            if ext in ['png', 'jpg', 'jpeg', 'gif', 'svg', 'webp', 'bmp']:
                return f'<div style="text-align: center; margin: 1rem 0;"><img src="{web_path}" alt="{filename}" style="max-width:100%; border-radius:10px; box-shadow: 0 4px 12px rgba(0,0,0,0.15); border:1px solid rgba(255,255,255,0.08);" /></div>'
            else:
                return f'''
                <a href="{web_path}" target="_blank" class="attachment-preview-box">
                    <span class="icon">📎</span>
                    <span class="details">
                        <span class="filename">{filename}</span>
                        <span style="color: var(--text-secondary); font-size: 0.75rem;">Documento PDF/Binario</span>
                    </span>
                </a>
                '''
        return f'<em style="color: var(--text-secondary);">[📎 Adjunto no disponible localmente (ID: {att_id})]</em>'
        
    # Match both standard self-closing or paired object elements
    modified_html = re.sub(r'<object([^>]*)</object>', replace_attachment, html_body)
    modified_html = re.sub(r'<object([^>]*)\/>', replace_attachment, modified_html)
    
    # Append unreferenced attachments at the bottom of the HTML drawer body
    unreferenced_atts = [att for att in attachments if att["id"] not in processed_att_ids]
    if unreferenced_atts:
        modified_html += '<div style="margin-top: 2rem; border-top: 1px solid rgba(255,255,255,0.08); padding-top: 1.5rem;">'
        modified_html += '<h3 style="font-family: \'Outfit\', sans-serif; font-size: 1.1rem; color: var(--text-primary); margin-bottom: 1rem; display: flex; align-items: center; gap: 0.5rem;">📎 Archivos Adjuntos</h3>'
        modified_html += '<div style="display: flex; flex-direction: column; gap: 0.75rem;">'
        for att in unreferenced_atts:
            filename = att["name"]
            web_path = f"/attachments/{safe_note_id}/{filename}"
            ext = filename.lower().split('.')[-1] if '.' in filename else ''
            
            if ext in ['png', 'jpg', 'jpeg', 'gif', 'svg', 'webp', 'bmp']:
                modified_html += f'''
                <div style="text-align: center; margin: 0.5rem 0;">
                    <img src="{web_path}" alt="{filename}" style="max-width:100%; border-radius:10px; box-shadow: 0 4px 12px rgba(0,0,0,0.15); border:1px solid rgba(255,255,255,0.08);" />
                    <p style="font-size: 0.75rem; color: var(--text-secondary); margin-top: 0.25rem;">{filename}</p>
                </div>
                '''
            else:
                modified_html += f'''
                <a href="{web_path}" target="_blank" class="attachment-preview-box">
                    <span class="icon">📎</span>
                    <span class="details">
                        <span class="filename">{filename}</span>
                        <span style="color: var(--text-secondary); font-size: 0.75rem;">Documento PDF/Binario</span>
                    </span>
                </a>
                '''
        modified_html += '</div></div>'
    
    return jsonify({
        "status": "success",
        "title": matched_note.get("title", "Sin título"),
        "folder": matched_note.get("folder", "General"),
        "creationDate": matched_note.get("creationDate", ""),
        "modificationDate": matched_note.get("modificationDate", ""),
        "body": modified_html
    })

# ----------------- Notes JXA Export Endpoints -----------------

def background_export_worker():
    global is_exporting, export_error
    is_exporting = True
    export_error = None
    try:
        exporter.run_notes_export()
    except Exception as e:
        export_error = str(e)
    finally:
        is_exporting = False

@app.route("/api/notes/export", methods=["POST"])
def api_notes_export():
    """
    Triggers JXA export on a background thread to prevent web UI blocking.
    """
    global export_thread, is_exporting
    if is_exporting:
        return jsonify({"status": "running", "message": "La exportación ya está en curso."})
        
    export_thread = threading.Thread(target=background_export_worker)
    export_thread.daemon = True
    export_thread.start()
    
    return jsonify({"status": "started", "message": "Exportación iniciada en segundo plano."})

@app.route("/api/notes/export/status")
def api_notes_export_status():
    """
    Returns JXA notes export progress by parsing progress_txt.
    """
    global is_exporting, export_error
    paths = exporter.get_cache_paths()
    progress_path = paths["progress_txt"]
    
    current = 0
    total = 100
    current_note = "Espere..."
    elapsed_time = 0.0
    avg_time = 0.0
    slowest_note = "Ninguna"
    slowest_time = 0.0
    
    if os.path.exists(progress_path):
        try:
            with open(progress_path, "r", encoding="utf-8") as f:
                line = f.read().strip()
                if line:
                    parts = line.split(",")
                    if len(parts) >= 3:
                        current = int(parts[0])
                        total = int(parts[1])
                        current_note = parts[2]
                    if len(parts) >= 7:
                        try:
                            elapsed_time = float(parts[3])
                            avg_time = float(parts[4])
                            slowest_note = parts[5]
                            slowest_time = float(parts[6])
                        except Exception:
                            pass
        except Exception:
            pass
            
    return jsonify({
        "is_exporting": is_exporting,
        "error": export_error,
        "current": current,
        "total": total,
        "percentage": int((current / total) * 100) if total > 0 else 0,
        "current_note": current_note,
        "elapsed_time": elapsed_time,
        "avg_time": avg_time,
        "slowest_note": slowest_note,
        "slowest_time": slowest_time
    })

@app.route("/api/notes/list")
def api_notes_list():
    """
    Retrieves the list of cached exported notes.
    """
    status = exporter.get_local_export_status()
    return jsonify({
        "exists": status["exists"],
        "count": status["count"],
        "notes": status["data"]
    })

# ----------------- Google Authentication Endpoints -----------------

@app.route("/api/google/status")
def api_google_status():
    """
    Checks connection status and user email.
    """
    has_creds = get_credentials_status()
    authenticated = google_client.is_authenticated()
    email = google_client.get_user_email() if authenticated else None
    
    return jsonify({
        "has_credentials_json": has_creds,
        "is_authenticated": authenticated,
        "email": email
    })

def background_auth_worker():
    try:
        google_client.authenticate_interactively()
    except Exception as e:
        print(f"Error in background OAuth: {e}")

@app.route("/api/google/auth", methods=["POST"])
def api_google_auth():
    """
    Launches browser-based Google OAuth in a separate thread.
    """
    if not get_credentials_status():
        return jsonify({"status": "failed", "message": "Falta el archivo credentials.json."}), 400
        
    auth_thread = threading.Thread(target=background_auth_worker)
    auth_thread.daemon = True
    auth_thread.start()
    
    return jsonify({"status": "started", "message": "Por favor, autoriza la aplicación en tu navegador web."})

@app.route("/api/google/upload-credentials", methods=["POST"])
def api_google_upload_credentials():
    """
    Saves an uploaded credentials.json file.
    """
    if "file" not in request.files:
        return jsonify({"status": "failed", "message": "No se envió ningún archivo."}), 400
        
    file = request.files["file"]
    if file.filename == "":
        return jsonify({"status": "failed", "message": "Nombre de archivo vacío."}), 400
        
    if file and file.filename.endswith(".json"):
        dest_path = os.path.join(WORKSPACE_DIR, "credentials.json")
        file.save(dest_path)
        # Reload credentials
        google_client.load_credentials()
        return jsonify({"status": "success", "message": "credentials.json subido con éxito."})
        
    return jsonify({"status": "failed", "message": "El archivo debe ser un formato JSON válido."}), 400

@app.route("/api/google/create-credentials", methods=["POST"])
def api_google_create_credentials():
    """
    Constructs and saves a credentials.json file using Client ID and Client Secret inputted by the user.
    """
    data = request.json or {}
    client_id = data.get("client_id", "").strip()
    client_secret = data.get("client_secret", "").strip()
    project_id = data.get("project_id", "applenotesmigrator").strip() or "applenotesmigrator"
    
    if not client_id or not client_secret:
        return jsonify({"status": "failed", "message": "El Client ID y el Client Secret son obligatorios."}), 400
        
    credentials_data = {
        "installed": {
            "client_id": client_id,
            "project_id": project_id,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
            "client_secret": client_secret,
            "redirect_uris": ["http://localhost"]
        }
    }
    
    try:
        dest_path = os.path.join(WORKSPACE_DIR, "credentials.json")
        with open(dest_path, "w", encoding="utf-8") as f:
            json.dump(credentials_data, f, indent=2)
            
        # Reload credentials in global client
        google_client.load_credentials()
        return jsonify({"status": "success", "message": "Archivo credentials.json creado con éxito."})
    except Exception as e:
        return jsonify({"status": "failed", "message": f"Error al escribir el archivo: {str(e)}"}), 500

# ----------------- Migration Orchestration Endpoints -----------------

def background_migration_worker(target_name):
    global migrator, google_client
    migrator = Migrator(google_client, target_root_folder_name=target_name)
    migrator.start_migration()

@app.route("/api/migrate/start", methods=["POST"])
def api_migrate_start():
    """
    Launches migration on a background thread.
    """
    global migration_thread, migrator, google_client
    if not google_client.is_authenticated():
        return jsonify({"status": "failed", "message": "Inicia sesión en Google Drive antes de migrar."}), 400
        
    if migrator and migrator.status["is_running"]:
        return jsonify({"status": "running", "message": "La migración ya está ejecutándose."})
        
    # Get custom target folder name
    data = request.json or {}
    target_folder_name = data.get("target_folder_name", "exports").strip()
    if not target_folder_name:
        target_folder_name = "exports"
        
    # Ensure fresh Migrator object with updated root folder name
    migrator = Migrator(google_client, target_root_folder_name=target_folder_name)
    
    migration_thread = threading.Thread(target=background_migration_worker, args=(target_folder_name,))
    migration_thread.daemon = True
    migration_thread.start()
    
    return jsonify({"status": "started", "message": "Migración iniciada."})

@app.route("/api/migrate/pause", methods=["POST"])
def api_migrate_pause():
    """
    Pauses migration.
    """
    global migrator
    if migrator:
        migrator.pause_migration()
        return jsonify({"status": "paused", "message": "Migración pausada de forma segura."})
    return jsonify({"status": "failed", "message": "La migración no está activa."}), 400

@app.route("/api/migrate/reset", methods=["POST"])
def api_migrate_reset():
    """
    Resets migration status.
    """
    global migrator, google_client
    if not migrator:
        migrator = Migrator(google_client)
    migrator.reset_migration()
    return jsonify({"status": "reset", "message": "Migración restablecida a cero."})

@app.route("/api/migrate/status")
def api_migrate_status():
    """
    Gets current migration metrics, statuses, and live log tails.
    """
    global migrator, google_client
    if not migrator:
        migrator = Migrator(google_client)
        
    response_data = dict(migrator.status)
    response_data["logs"] = migrator.logs[-30:] # Return last 30 logs for UI console
    
    return jsonify(response_data)

if __name__ == "__main__":
    # Boot Flask locally
    app.run(host="127.0.0.1", port=5000, debug=True)

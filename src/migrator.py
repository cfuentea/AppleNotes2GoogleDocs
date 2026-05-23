import os
import json
import shutil
import re
from datetime import datetime
import markdown
from src.markdown_conv import convert_html_to_markdown

class Migrator:
    def __init__(self, google_client, target_root_folder_name="exports"):
        self.workspace_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        self.cache_dir = os.path.join(self.workspace_dir, ".cache")
        
        # Target export directory in project root
        self.export_dir = os.path.join(self.workspace_dir, target_root_folder_name)
        
        self.google_client = google_client
        self.status_path = os.path.join(self.cache_dir, "migration_status.json")
        self.log_path = os.path.join(self.cache_dir, "migration_run.log")
        self.export_json_path = os.path.join(self.cache_dir, "notes_export.json")
        
        self.status = {
            "notes": {},
            "attachments": {},
            "total_notes": 0,
            "migrated_notes_count": 0,
            "total_attachments": 0,
            "uploaded_attachments_count": 0,
            "is_running": False,
            "is_complete": False,
            "current_action": "Inactivo"
        }
        
        self.logs = []
        os.makedirs(self.cache_dir, exist_ok=True)
        self.load_status()

    def add_log(self, message):
        """
        Adds a timestamped log message and writes it to a file.
        """
        timestamp = datetime.now().strftime("%H:%M:%S")
        log_entry = f"[{timestamp}] {message}"
        self.logs.append(log_entry)
        
        if len(self.logs) > 500:
            self.logs.pop(0)
            
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(log_entry + "\n")
            
        self.status["current_action"] = message

    def load_status(self):
        """
        Loads local migration status if it exists.
        """
        if os.path.exists(self.status_path):
            try:
                with open(self.status_path, "r", encoding="utf-8") as f:
                    loaded_status = json.load(f)
                    for key in loaded_status:
                        if key in self.status:
                            self.status[key] = loaded_status[key]
            except Exception as e:
                self.add_log(f"Error al cargar el estado previo: {str(e)}")

    def save_status(self):
        """
        Saves current migration status to disk.
        """
        try:
            with open(self.status_path, "w", encoding="utf-8") as f:
                json.dump(self.status, f, indent=2, ensure_ascii=False)
        except Exception as e:
            self.add_log(f"Error al guardar estado: {str(e)}")

    def sanitize_filename(self, filename):
        """
        Sanitizes a string to be a safe, cross-platform filename.
        """
        if not filename:
            return "Sin_titulo"
        # Replace slashes, backslashes, colons, and question marks with spaces or underscores
        safe = re.sub(r'[\\/*?:\"<>|]', '_', filename)
        return safe.strip()[:100]

    def start_migration(self):
        """
        Runs the chronological Markdown-to-Google Doc migration loop.
        """
        self.sanitize_filename_func = lambda f: re.sub(r'[\\/*?:\"<>|]', '_', f).strip()[:100] if f else "Sin_titulo"
        
        if self.status["is_running"]:
            self.add_log("La migración ya está ejecutándose.")
            return
            
        if not os.path.exists(self.export_json_path):
            self.add_log("Error: No se encontró exportación local (.cache/notes_export.json). Escanea primero.")
            return

        try:
            with open(self.export_json_path, "r", encoding="utf-8") as f:
                notes = json.load(f)
        except Exception as e:
            self.add_log(f"Error al cargar notas exportadas: {str(e)}")
            return

        self.status["is_running"] = True
        self.status["is_complete"] = False
        self.status["total_notes"] = len(notes)
        
        # Calculate total attachments
        total_atts = sum(len(note.get("attachments", [])) for note in notes)
        self.status["total_attachments"] = total_atts
        self.save_status()
        
        # 1. SORT CHRONOLOGICALLY BY LAST MODIFICATION DATE (Ascending)
        # ascending order so that they build chronologically, and latest changes process last
        notes.sort(key=lambda n: n.get("modificationDate") or "")
        
        self.add_log(f"Iniciando migración cronológica de {len(notes)} notas y {total_atts} adjuntos a Google Drive...")

        # Create local base exports folder
        os.makedirs(self.export_dir, exist_ok=True)
        
        # Create Google Drive root folder
        target_root_name = os.path.basename(self.export_dir)
        try:
            root_folder_id = self.google_client.get_or_create_folder(target_root_name)
        except Exception as e:
            self.add_log(f"Error crítico al crear carpeta raíz en Google Drive: {str(e)}")
            self.status["is_running"] = False
            self.save_status()
            return

        try:
            for idx, note in enumerate(notes):
                if not self.status["is_running"]:
                    self.add_log("Migración pausada por el usuario.")
                    break
                    
                note_id = note["id"]
                safe_note_id = re.sub(r'[^a-zA-Z0-9]', '_', note_id) if isinstance(note_id, str) else str(idx)
                
                note_title = note["title"] or "Nota sin título"
                folder_name = note["folder"] or "General"
                
                # Check if note is already processed
                if note_id in self.status["notes"] and self.status["notes"][note_id].get("status") == "migrated":
                    # Update dynamic counters
                    self.status["migrated_notes_count"] = sum(
                        1 for n in self.status["notes"].values() if n.get("status") == "migrated"
                    )
                    self.status["uploaded_attachments_count"] = sum(
                        1 for a in self.status["attachments"].values() if a.get("status") == "uploaded"
                    )
                    continue
                
                # Parse short modified date YYYY-MM-DD
                mod_time = note.get("modificationDate") or ""
                try:
                    if "T" in mod_time:
                        m_date_short = mod_time.split("T")[0]
                    else:
                        m_date_short = datetime.fromisoformat(mod_time.replace("Z", "+00:00")).strftime("%Y-%m-%d")
                except Exception:
                    m_date_short = datetime.now().strftime("%Y-%m-%d")
                
                # Format dated title to keep sorted
                safe_note_title = self.sanitize_filename_func(note_title)
                dated_title = f"{m_date_short} - {safe_note_title}"
                
                self.add_log(f"Procesando ({idx + 1}/{len(notes)}): '{note_title}' ({m_date_short})")
                
                # Setup Local & Drive Category Folders
                safe_folder_name = self.sanitize_filename_func(folder_name)
                dest_category_dir = os.path.join(self.export_dir, safe_folder_name)
                os.makedirs(dest_category_dir, exist_ok=True)
                
                # Create category folder in Google Drive
                category_folder_id = self.google_client.get_or_create_folder(safe_folder_name, parent_id=root_folder_id)
                
                # Attachments subfolders inside the category directory
                local_adjuntos_dir = os.path.join(dest_category_dir, "Adjuntos")
                adjuntos_folder_id = None
                
                attachments = note.get("attachments", [])
                if attachments:
                    os.makedirs(local_adjuntos_dir, exist_ok=True)
                    adjuntos_folder_id = self.google_client.get_or_create_folder("Adjuntos", parent_id=category_folder_id)
                
                # Process and upload attachments
                attachment_path_map = {}
                uploaded_drive_attachments = {} # Map att_id to webViewLink
                
                for att in attachments:
                    att_id = att["id"]
                    att_name = att["name"]
                    local_path = att["local_path"]
                    abs_local_path = os.path.join(self.workspace_dir, local_path)
                    
                    # Target formatted attachment filename
                    dest_att_name = f"{m_date_short} - {safe_note_title} - {att_name}"
                    dest_att_path = os.path.join(local_adjuntos_dir, dest_att_name)
                    
                    # Local relative path from Markdown note to attachment
                    attachment_path_map[att_id] = f"Adjuntos/{dest_att_name}"
                    
                    # 1. Copy attachment locally
                    if os.path.exists(abs_local_path):
                         try:
                             if not os.path.exists(dest_att_path):
                                 shutil.copy2(abs_local_path, dest_att_path)
                         except Exception as e:
                             self.add_log(f"Fallo al copiar adjunto local '{att_name}': {str(e)}")
                    
                    # 2. Upload to Google Drive Adjuntos subdirectory
                    drive_link = None
                    drive_file_id = None
                    
                    if att_id in self.status["attachments"] and self.status["attachments"][att_id].get("status") == "uploaded":
                        drive_link = self.status["attachments"][att_id].get("drive_link")
                    else:
                        if os.path.exists(dest_att_path):
                            try:
                                self.add_log(f"Subiendo adjunto '{dest_att_name}' a Drive...")
                                drive_file_id, drive_link = self.google_client.upload_binary_file(
                                    dest_att_path, dest_att_name, adjuntos_folder_id
                                )
                                self.status["attachments"][att_id] = {
                                    "status": "uploaded",
                                    "local_export_path": dest_att_path,
                                    "drive_file_id": drive_file_id,
                                    "drive_link": drive_link,
                                    "uploaded_at": datetime.now().isoformat()
                                }
                                self.status["uploaded_attachments_count"] += 1
                                self.save_status()
                            except Exception as e:
                                self.add_log(f"Error al subir adjunto '{att_name}': {str(e)}")
                        else:
                            self.add_log(f"Advertencia: Archivo adjunto local no encontrado en cache: {local_path}")
                            
                    if drive_link:
                        uploaded_drive_attachments[att_id] = drive_link

                # 3. Convert HTML to clean Markdown using dynamic relative paths
                html_body = note.get("body") or "<div>Nota vacía</div>"
                markdown_content = convert_html_to_markdown(html_body, attachments, safe_note_id, attachment_path_map)
                
                # Compile metadata Frontmatter (Obsidian!)
                creation_time = note.get("creationDate") or ""
                try:
                    c_date_formatted = datetime.fromisoformat(creation_time.replace("Z", "+00:00")).strftime("%Y-%m-%d %H:%M:%S") if "T" in creation_time else creation_time
                    m_date_formatted = datetime.fromisoformat(mod_time.replace("Z", "+00:00")).strftime("%Y-%m-%d %H:%M:%S") if "T" in mod_time else mod_time
                except Exception:
                    c_date_formatted = creation_time or "Desconocida"
                    m_date_formatted = mod_time or "Desconocida"
                
                frontmatter = f"""---
title: "{note_title.replace('"', '\\"')}"
folder: "{folder_name.replace('"', '\\"')}"
created: {c_date_formatted}
modified: {m_date_formatted}
---

# {note_title}

"""
                full_note_md = frontmatter + markdown_content

                # 4. Save local Markdown file
                dest_note_path = os.path.join(dest_category_dir, f"{dated_title}.md")
                try:
                    with open(dest_note_path, "w", encoding="utf-8") as f:
                        f.write(full_note_md)
                except Exception as e:
                    self.add_log(f"Error al guardar Markdown '{dated_title}.md': {str(e)}")

                # 5. Convert Markdown to clean standard HTML for Google Docs conversion
                # Replace local attachment routes with live Drive links for interactive elements
                markdown_for_google = markdown_content
                for att in attachments:
                    att_id = att["id"]
                    att_name = att["name"]
                    dest_att_name = f"{m_date_short} - {safe_note_title} - {att_name}"
                    relative_path = f"Adjuntos/{dest_att_name}"
                    drive_link = uploaded_drive_attachments.get(att_id)
                    
                    if drive_link:
                        # Convert images to beautifully styled clickable labels inside Google Docs
                        markdown_for_google = markdown_for_google.replace(
                            f"![{att_name}]({relative_path})",
                            f"[🖼️ Ver Imagen Adjunta: {att_name}]({drive_link})"
                        )
                        # Convert other binary links
                        markdown_for_google = markdown_for_google.replace(
                            f"({relative_path})",
                            f"({drive_link})"
                        )
                
                body_html = markdown.markdown(markdown_for_google)
                
                # Wrap in complete structured HTML template
                html_document = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>{note_title}</title>
</head>
<body style="font-family: Arial, sans-serif; line-height: 1.5; color: #333333; padding: 20px;">
<h1 style="color: #1a73e8; border-bottom: 1px solid #e0e0e0; padding-bottom: 10px;">{note_title}</h1>
<div style="font-size: 12px; color: #666666; background-color: #f8f9fa; border: 1px solid #e0e0e0; border-radius: 4px; padding: 10px; margin-bottom: 20px;">
    <strong>Carpeta de Origen:</strong> {folder_name}<br>
    <strong>Creado en Apple Notes:</strong> {c_date_formatted}<br>
    <strong>Última Modificación:</strong> {m_date_formatted}
</div>
{body_html}
</body>
</html>"""

                # 6. Upload HTML and convert natively to a Google Doc in Drive
                google_doc_id = None
                google_doc_link = None
                
                try:
                    self.add_log(f"Subiendo '{dated_title}' a Google Docs...")
                    google_doc_id, google_doc_link = self.google_client.upload_html_as_doc(
                        html_document, dated_title, category_folder_id
                    )
                    
                    self.status["notes"][note_id] = {
                        "status": "migrated",
                        "title": note_title,
                        "folder": folder_name,
                        "local_path": dest_note_path,
                        "google_doc_id": google_doc_id,
                        "google_doc_link": google_doc_link,
                        "migrated_at": datetime.now().isoformat()
                    }
                    self.status["migrated_notes_count"] += 1
                    self.save_status()
                    self.add_log(f"¡Éxito! Nota '{dated_title}' creada en Google Docs.")
                except Exception as e:
                    self.add_log(f"Fallo al crear Google Doc '{note_title}': {str(e)}")
                    self.status["notes"][note_id] = {
                        "status": "failed",
                        "title": note_title,
                        "folder": folder_name,
                        "error": str(e)
                    }
                    self.save_status()

            if self.status["is_running"]:
                self.status["is_complete"] = True
                self.status["is_running"] = False
                self.add_log("¡Felicidades! Conversión y migración cronológica completada al 100%. 🎉")
                self.save_status()

        except Exception as e:
            self.status["is_running"] = False
            self.add_log(f"Error crítico en migración: {str(e)}")
            self.save_status()

    def pause_migration(self):
        """
        Pauses the exporter loop.
        """
        if self.status["is_running"]:
            self.status["is_running"] = False
            self.add_log("Deteniendo migración de forma segura...")
            self.save_status()

    def reset_migration(self):
        """
        Resets migration status completely.
        """
        self.status["notes"] = {}
        self.status["attachments"] = {}
        self.status["migrated_notes_count"] = 0
        self.status["uploaded_attachments_count"] = 0
        self.status["is_complete"] = False
        self.status["is_running"] = False
        self.status["current_action"] = "Restablecido"
        self.save_status()
        self.add_log("El progreso ha sido restablecido a cero.")

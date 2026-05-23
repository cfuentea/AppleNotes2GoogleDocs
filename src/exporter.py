import os
import subprocess
import json
import time

def get_cache_paths():
    """
    Returns paths to the cache directory and files.
    """
    workspace_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    cache_dir = os.path.join(workspace_dir, ".cache")
    attachments_dir = os.path.join(cache_dir, "attachments")
    
    return {
        "cache_dir": cache_dir,
        "attachments_dir": attachments_dir,
        "export_json": os.path.join(cache_dir, "notes_export.json"),
        "progress_txt": os.path.join(cache_dir, "export_progress.txt"),
        "script_js": os.path.join(cache_dir, "export_script.js")
    }

def create_jxa_script(paths):
    """
    Generates a JXA script that exports notes and writes attachments to disk.
    """
    cache_dir_escaped = paths["cache_dir"].replace("'", "\\'")
    attachments_dir_escaped = paths["attachments_dir"].replace("'", "\\'")
    progress_txt_escaped = paths["progress_txt"].replace("'", "\\'")
    export_json_escaped = paths["export_json"].replace("'", "\\'")
    
    script = """
    // JXA script for high-performance Apple Notes & Attachment extraction
    var app = Application('Notes');
    app.includeStandardAdditions = true;
    var currentApp = Application.currentApplication();
    currentApp.includeStandardAdditions = true;

    function safeDate(d) {
        if (!d) return null;
        try {
            return new Date(d).toISOString();
        } catch(e) {
            return String(d);
        }
    }

    var notesList = [];
    var accounts = app.accounts();
    var totalNotesCount = 0;
    var scriptStart = new Date().getTime();
    var slowestNoteName = "Ninguna";
    var slowestNoteTime = 0;
    
    // First, count total notes to calculate percentages
    for (var i = 0; i < accounts.length; i++) {
        var folders = accounts[i].folders();
        for (var j = 0; j < folders.length; j++) {
            totalNotesCount += folders[j].notes().length;
        }
    }

    var processedCount = 0;

    for (var i = 0; i < accounts.length; i++) {
        var account = accounts[i];
        var folders = account.folders();
        
        for (var j = 0; j < folders.length; j++) {
            var folder = folders[j];
            var folderName = folder.name();
            var notes = folder.notes();
            
            for (var k = 0; k < notes.length; k++) {
                var note = notes[k];
                var noteStart = new Date().getTime();
                processedCount++;

                try {
                    var noteId = note.id();
                    var safeNoteId = noteId.replace(/[^a-zA-Z0-9]/g, "_");
                    var atts = note.attachments();
                    var attachmentsList = [];
                    
                    if (atts.length > 0) {
                        var attDir = "ATTACHMENTS_DIR_PLACEHOLDER/" + safeNoteId;
                        
                        // Avoid spawning a shell if directory already exists
                        if (!$.NSFileManager.defaultManager.fileExistsAtPath(attDir)) {
                            currentApp.doShellScript("mkdir -p '" + attDir + "'");
                        }
                        
                        for (var m = 0; m < atts.length; m++) {
                            var att = atts[m];
                            var attName = att.name();
                            var attId = att.id();
                            var safeAttId = attId.replace(/[^a-zA-Z0-9]/g, "_");
                            var targetPath = attDir + "/" + attName;
                            
                            try {
                                // Only call app.save() if the file doesn't exist locally
                                if (!$.NSFileManager.defaultManager.fileExistsAtPath(targetPath)) {
                                    app.save(att, { "in": Path(targetPath) });
                                }
                                attachmentsList.push({
                                    id: attId,
                                    name: attName,
                                    local_path: ".cache/attachments/" + safeNoteId + "/" + attName,
                                    content_id: att.contentIdentifier()
                                });
                            } catch (err) {
                                try {
                                    // Suffix fallback if target name is restricted
                                    var safePath = attDir + "/att_" + m + "_" + safeAttId.substring(0, 8) + "_" + attName;
                                    if (!$.NSFileManager.defaultManager.fileExistsAtPath(safePath)) {
                                        app.save(att, { "in": Path(safePath) });
                                    }
                                    attachmentsList.push({
                                        id: attId,
                                        name: attName,
                                        local_path: ".cache/attachments/" + safeNoteId + "/att_" + m + "_" + safeAttId.substring(0, 8) + "_" + attName,
                                        content_id: att.contentIdentifier()
                                    });
                                } catch (e2) {
                                    // Log failure silently
                                }
                            }
                        }
                    }
                    
                    notesList.push({
                        id: noteId,
                        title: note.name(),
                        body: note.body(),
                        folder: folderName,
                        account: account.name(),
                        creationDate: safeDate(note.creationDate()),
                        modificationDate: safeDate(note.modificationDate()),
                        attachments: attachmentsList
                    });
                } catch (e) {
                    // Skip single note if catastrophic read error
                }
                
                // Calculate elapsed, average and slowest notes
                var noteDuration = (new Date().getTime() - noteStart) / 1000;
                var noteNameSafe = (note.name() || "Sin título").replace(/,/g, " ").replace(/'/g, "");
                if (noteDuration > slowestNoteTime) {
                    slowestNoteTime = noteDuration;
                    slowestNoteName = noteNameSafe;
                }
                var elapsedTime = (new Date().getTime() - scriptStart) / 1000;
                var avgTime = elapsedTime / processedCount;
                
                // Write progress using ultra-fast ObjC file writing (0 subshells spawned)
                try {
                    var progressData = processedCount + "," + totalNotesCount + "," + noteNameSafe + "," + elapsedTime.toFixed(1) + "," + avgTime.toFixed(3) + "," + slowestNoteName + "," + slowestNoteTime.toFixed(2);
                    var nsProg = $.NSString.alloc.initWithUTF8String(progressData);
                    nsProg.writeToFileAtomicallyEncodingError("PROGRESS_TXT_PLACEHOLDER", true, $.NSUTF8StringEncoding, null);
                } catch(e) {}
            }
        }
    }

    var str = JSON.stringify(notesList);
    var nsStr = $.NSString.alloc.initWithUTF8String(str);
    nsStr.writeToFileAtomicallyEncodingError("EXPORT_JSON_PLACEHOLDER", true, $.NSUTF8StringEncoding, null);
    
    "Export complete!";
    """
    
    script = script.replace("ATTACHMENTS_DIR_PLACEHOLDER", attachments_dir_escaped)
    script = script.replace("PROGRESS_TXT_PLACEHOLDER", progress_txt_escaped)
    script = script.replace("EXPORT_JSON_PLACEHOLDER", export_json_escaped)
    return script

def run_notes_export(on_progress=None):
    """
    Executes the JXA script, extracts notes and attachments, saves progress
    locally, and returns the list of extracted notes.
    
    on_progress is an optional callback function: on_progress(current, total, current_note_name)
    """
    paths = get_cache_paths()
    os.makedirs(paths["cache_dir"], exist_ok=True)
    os.makedirs(paths["attachments_dir"], exist_ok=True)
    
    # Reset progress file
    with open(paths["progress_txt"], "w") as f:
        f.write("0,100,Iniciando...")
        
    # Create the JXA script file
    script_content = create_jxa_script(paths)
    with open(paths["script_js"], "w") as f:
        f.write(script_content)
        
    # Start JXA process in the background
    cmd = ["osascript", "-l", "JavaScript", paths["script_js"]]
    process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    
    # Read progress in loop while process runs
    last_line = ""
    while process.poll() is None:
        if on_progress:
            try:
                if os.path.exists(paths["progress_txt"]):
                    with open(paths["progress_txt"], "r") as f:
                        line = f.read().strip()
                        if line and line != last_line:
                            last_line = line
                            parts = line.split(",", 2)
                            if len(parts) == 3:
                                current, total, name = parts
                                on_progress(int(current), int(total), name)
            except Exception:
                pass
        time.sleep(0.5)
        
    stdout, stderr = process.communicate()
    
    if process.returncode != 0:
        raise Exception(f"AppleScript failed with error: {stderr}")
        
    # Read the exported JSON directly from disk (written natively by JXA via ObjC)
    try:
        if not os.path.exists(paths["export_json"]):
            raise FileNotFoundError("El script JXA finalizó pero no generó el archivo de exportación .cache/notes_export.json")
            
        with open(paths["export_json"], "r", encoding="utf-8") as f:
            notes_data = json.load(f)
            
        # Write 100% completion in progress file
        with open(paths["progress_txt"], "w") as f:
            f.write(f"{len(notes_data)},{len(notes_data)},Finalizado")
            
        return notes_data
    except Exception as e:
        raise Exception(f"Error al leer/procesar el archivo de exportación generado por JXA: {str(e)}")

def get_local_export_status():
    """
    Quick helper to check if an export exists locally and read its length.
    """
    paths = get_cache_paths()
    if os.path.exists(paths["export_json"]):
        try:
            with open(paths["export_json"], "r") as f:
                data = json.load(f)
                return {
                    "exists": True,
                    "count": len(data),
                    "modified_time": os.path.getmtime(paths["export_json"]),
                    "data": data
                }
        except Exception:
            pass
    return {"exists": False, "count": 0, "modified_time": 0, "data": []}

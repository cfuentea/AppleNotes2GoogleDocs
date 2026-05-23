import os
import sys
import platform
import subprocess
import json

def run_diagnostics():
    """
    Performs system checks to verify if the application is running in the correct environment
    and has necessary macOS permissions to access Apple Notes.
    
    Returns a dictionary with diagnostic results.
    """
    results = {
        "os_darwin": {
            "status": "pending",
            "message": "Comprobando sistema operativo...",
            "details": ""
        },
        "python_env": {
            "status": "pending",
            "message": "Comprobando entorno virtual...",
            "details": ""
        },
        "apple_notes_access": {
            "status": "pending",
            "message": "Comprobando acceso a Notas de Apple...",
            "details": ""
        },
        "google_credentials": {
            "status": "pending",
            "message": "Comprobando credenciales...",
            "details": ""
        }
    }
    
    # 1. OS check (macOS is Darwin)
    system_os = platform.system()
    if system_os == "Darwin":
        results["os_darwin"]["status"] = "success"
        results["os_darwin"]["message"] = "Sistema macOS verificado correctamente."
        results["os_darwin"]["details"] = f"macOS ({platform.mac_ver()[0]})"
    else:
        results["os_darwin"]["status"] = "failed"
        results["os_darwin"]["message"] = "Esta aplicación requiere macOS para funcionar."
        results["os_darwin"]["details"] = f"Detectado: {system_os}. Apple Notes sólo está disponible en macOS."
        
    # 2. Virtual Env check
    in_venv = (hasattr(sys, 'real_prefix') or 
               (hasattr(sys, 'base_prefix') and sys.base_prefix != sys.prefix))
    
    python_path = sys.executable
    if in_venv:
        results["python_env"]["status"] = "success"
        results["python_env"]["message"] = "Entorno virtual de Python activo."
        results["python_env"]["details"] = f"Binario: {python_path}"
    else:
        results["python_env"]["status"] = "warning"
        results["python_env"]["message"] = "No se detectó un entorno virtual de Python activo (Recomendado)."
        results["python_env"]["details"] = f"Ejecutando con Python global: {python_path}"

    # 3. Apple Notes JXA connection & notes count
    if system_os == "Darwin":
        try:
            # Run lightweight osascript via subprocess to check access
            cmd = ["osascript", "-l", "JavaScript", "-e", "Application('Notes').notes().length"]
            process = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=5)
            
            if process.returncode == 0:
                notes_count = process.stdout.strip()
                results["apple_notes_access"]["status"] = "success"
                results["apple_notes_access"]["message"] = "Acceso a Notas de Apple verificado."
                results["apple_notes_access"]["details"] = f"Notas de Apple está accesible y se detectaron {notes_count} notas."
            else:
                stderr_output = process.stderr.lower()
                if "not allowed" in stderr_output or "permission" in stderr_output or "autorización" in stderr_output:
                    results["apple_notes_access"]["status"] = "failed"
                    results["apple_notes_access"]["message"] = "Permiso denegado para acceder a Notas."
                    results["apple_notes_access"]["details"] = "Debes autorizar a la Terminal o Python a controlar la aplicación Notas cuando el sistema lo solicite."
                else:
                    results["apple_notes_access"]["status"] = "failed"
                    results["apple_notes_access"]["message"] = "Error al intentar comunicarse con Notas."
                    results["apple_notes_access"]["details"] = process.stderr.strip()
        except subprocess.TimeoutExpired:
            results["apple_notes_access"]["status"] = "failed"
            results["apple_notes_access"]["message"] = "La consulta a Notas excedió el tiempo límite (Timeout)."
            results["apple_notes_access"]["details"] = "Verifica que la aplicación Notas no esté bloqueada ni congelada."
        except Exception as e:
            results["apple_notes_access"]["status"] = "failed"
            results["apple_notes_access"]["message"] = "Excepción inesperada al verificar acceso a Notas."
            results["apple_notes_access"]["details"] = str(e)
    else:
        results["apple_notes_access"]["status"] = "failed"
        results["apple_notes_access"]["message"] = "Acceso a Notas no disponible fuera de macOS."
        results["apple_notes_access"]["details"] = "Requiere la base de datos nativa del sistema Apple Notes en macOS."

    # 4. Google Credentials check
    workspace_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    cred_path = os.path.join(workspace_dir, "credentials.json")
    if os.path.exists(cred_path):
        results["google_credentials"]["status"] = "success"
        results["google_credentials"]["message"] = "Archivo credentials.json detectado."
        results["google_credentials"]["details"] = f"Ruta: {cred_path}"
    else:
        results["google_credentials"]["status"] = "failed"
        results["google_credentials"]["message"] = "Falta el archivo credentials.json de Google Cloud."
        results["google_credentials"]["details"] = "Debes subir o crear tus credenciales de cliente OAuth desde el Dashboard."

    return results

if __name__ == "__main__":
    print(json.dumps(run_diagnostics(), indent=2, ensure_ascii=False))

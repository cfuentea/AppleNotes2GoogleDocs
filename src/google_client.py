import os
import io
import mimetypes
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseUpload, MediaFileUpload

# Scopes required to create folders and upload files
SCOPES = ['https://www.googleapis.com/auth/drive']

class GoogleDriveClient:
    def __init__(self):
        self.workspace_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        self.credentials_path = os.path.join(self.workspace_dir, "credentials.json")
        self.token_path = os.path.join(self.workspace_dir, "token.json")
        self.creds = None
        self.service = None
        
        self.load_credentials()

    def load_credentials(self):
        """
        Loads saved user credentials from token.json if available.
        """
        if os.path.exists(self.token_path):
            try:
                self.creds = Credentials.from_authorized_user_file(self.token_path, SCOPES)
                if self.creds and self.creds.valid:
                    self.service = build('drive', 'v3', credentials=self.creds)
            except Exception:
                self.creds = None

    def is_authenticated(self):
        """
        Checks if the client is authenticated with active credentials.
        """
        if not self.creds or not self.creds.valid:
            # Try to refresh if expired
            if self.creds and self.creds.expired and self.creds.refresh_token:
                try:
                    self.creds.refresh(Request())
                    with open(self.token_path, 'w') as token:
                        token.write(self.creds.to_json())
                    self.service = build('drive', 'v3', credentials=self.creds)
                    return True
                except Exception:
                    return False
            return False
        return self.service is not None

    def get_user_email(self):
        """
        Retrieves the authenticated user's email address.
        """
        if not self.is_authenticated():
            return None
        try:
            about = self.service.about().get(fields="user(emailAddress)").execute()
            return about.get("user", {}).get("emailAddress")
        except Exception:
            return "Conectado (Email no disponible)"

    def authenticate_interactively(self):
        """
        Spins up a local web server to complete Google Drive OAuth flow.
        """
        if not os.path.exists(self.credentials_path):
            raise FileNotFoundError("No se encontró credentials.json. Por favor, súbelo a la raíz del proyecto.")
            
        flow = InstalledAppFlow.from_client_secrets_file(self.credentials_path, SCOPES)
        # Use a high port to avoid local conflicts
        self.creds = flow.run_local_server(port=0, prompt='consent')
        
        # Save token
        with open(self.token_path, 'w') as token:
            token.write(self.creds.to_json())
            
        self.service = build('drive', 'v3', credentials=self.creds)
        return self.get_user_email()

    def get_or_create_folder(self, name, parent_id=None):
        """
        Finds a folder by name under an optional parent folder, or creates it if not found.
        """
        if not self.is_authenticated():
            raise Exception("No autenticado en Google Drive.")
            
        # 1. Search for folder
        query = f"mimeType = 'application/vnd.google-apps.folder' and name = '{name}' and trashed = false"
        if parent_id:
            query += f" and '{parent_id}' in parents"
        else:
            query += " and 'root' in parents"
            
        results = self.service.files().list(
            q=query,
            spaces='drive',
            fields='files(id, name)',
            pageSize=1
        ).execute()
        
        files = results.get('files', [])
        if files:
            return files[0]['id']
            
        # 2. Create if not found
        folder_metadata = {
            'name': name,
            'mimeType': 'application/vnd.google-apps.folder'
        }
        if parent_id:
            folder_metadata['parents'] = [parent_id]
            
        folder = self.service.files().create(
            body=folder_metadata,
            fields='id'
        ).execute()
        
        return folder.get('id')

    def upload_html_as_doc(self, html_content, title, parent_folder_id):
        """
        Uploads an HTML string and converts it natively to a Google Doc.
        """
        if not self.is_authenticated():
            raise Exception("No autenticado en Google Drive.")
            
        file_metadata = {
            'name': title,
            'mimeType': 'application/vnd.google-apps.document', # Target conversion type
            'parents': [parent_folder_id]
        }
        
        # Wrap HTML content as binary stream
        media = MediaIoBaseUpload(
            io.BytesIO(html_content.encode('utf-8')),
            mimetype='text/html',
            resumable=True
        )
        
        doc = self.service.files().create(
            body=file_metadata,
            media_body=media,
            fields='id, webViewLink'
        ).execute()
        
        return doc.get('id'), doc.get('webViewLink')

    def upload_binary_file(self, filepath, filename, parent_folder_id):
        """
        Uploads a raw binary file (like a PDF or image) to Google Drive.
        Returns the file ID and direct view link.
        """
        if not self.is_authenticated():
            raise Exception("No autenticado en Google Drive.")
            
        if not os.path.exists(filepath):
            raise FileNotFoundError(f"Archivo no encontrado localmente: {filepath}")
            
        # Get matching mime type
        mime_type, _ = mimetypes.guess_type(filepath)
        if not mime_type:
            mime_type = 'application/octet-stream'
            
        file_metadata = {
            'name': filename,
            'parents': [parent_folder_id]
        }
        
        media = MediaFileUpload(
            filepath,
            mimetype=mime_type,
            resumable=True
        )
        
        uploaded_file = self.service.files().create(
            body=file_metadata,
            media_body=media,
            fields='id, webViewLink'
        ).execute()
        
        return uploaded_file.get('id'), uploaded_file.get('webViewLink')

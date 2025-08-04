from pydrive.auth import GoogleAuth
from pydrive.drive import GoogleDrive
from googleapiclient.http import MediaIoBaseDownload, MediaIoBaseUpload
import io

class GoogleDriveOrganizer:
    def __init__(self):
        self.authenticate()

    def authenticate(self):
        """自動化驗證Google Drive"""
        gauth = GoogleAuth()
        gauth.LoadCredentialsFile("mycreds.txt")
        if gauth.credentials is None:
            gauth.LocalWebserverAuth()  # 第一次驗證時會彈出網頁進行授權
        elif gauth.access_token_expired:
            gauth.Refresh()
        else:
            gauth.Authorize()
        gauth.SaveCredentialsFile("mycreds.txt")
        self.drive = GoogleDrive(gauth)

    def create_folder(self, parent_id, folder_name):
        """在指定父資料夾下建立子資料夾"""
        folder_metadata = {
            'title': folder_name,
            'parents': [{'id': parent_id}],
            'mimeType': 'application/vnd.google-apps.folder'
        }
        folder = self.drive.CreateFile(folder_metadata)
        folder.Upload()
        return folder['id']

    def upload_file(self, file_name, folder_id, content):
        """上傳文件到指定資料夾"""
        file_metadata = {
            'title': file_name,
            'parents': [{'id': folder_id}]
        }
        file = self.drive.CreateFile(file_metadata)
        file.SetContentString(content)
        file.Upload()

    def download_file(self, file_id, file_name):
        """下載文件"""
        file = self.drive.CreateFile({'id': file_id})
        file.GetContentFile(file_name)  # 下載文件

    def list_files_in_folder(self, folder_id):
        """列出指定資料夾內的所有文件"""
        query = f"'{folder_id}' in parents and trashed=false"
        file_list = self.drive.ListFile({'q': query}).GetList()
        return file_list
    
    def get_folder_hierarchy(self, file_id):
        """根據文件ID獲取資料夾的層次結構"""
        folder_names = []
        while file_id:
            file = self.drive.ListFile().get(fileId=file_id, fields='id,name,parents').execute()
            folder_names.append(file['name'])
            file_id = file['parents'][0] if 'parents' in file else None
        return list(reversed(folder_names))
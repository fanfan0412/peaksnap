# drive_service.py
import os
from google.oauth2 import service_account
from googleapiclient.discovery import build
from google_auth_oauthlib.flow import InstalledAppFlow


SCOPES = ['https://www.googleapis.com/auth/drive']

def get_service_for_change():
    """
    使用服務帳戶建立 Drive API 服務物件，
    僅授權原始資料夾的存取權。
    """
    SCOPES = ['https://www.googleapis.com/auth/drive']
    SERVICE_ACCOUNT_FILE = r"<GOOGLE_SERVICE_ACCOUNT_FILE>"  # 請替換為你的服務帳戶 JSON 路徑
    credentials = service_account.Credentials.from_service_account_file(
        SERVICE_ACCOUNT_FILE, scopes=SCOPES)
    service = build('drive', 'v3', credentials=credentials)
    return service

def get_service_for_processing():
    """
    使用 OAuth2 用戶憑證建立 google-api-python-client 的 Drive 服務物件，
    用來進行整理、識別、處理照片的操作，此帳號需要有整理與試看資料夾的權限。
    """
    creds = None
    # 檢查 token.json 是否存在，token.json 儲存用戶憑證
    if os.path.exists('token.json'):
        from google.oauth2.credentials import Credentials
        creds = Credentials.from_authorized_user_file('token.json', SCOPES)
    # 若沒有有效憑證，執行授權流程
    if not creds or not creds.valid:
        flow = InstalledAppFlow.from_client_secrets_file('client_secrets.json', SCOPES)
        creds = flow.run_local_server(port=0)
        # 將憑證保存至 token.json
        with open('token.json', 'w') as token:
            token.write(creds.to_json())
    service = build('drive', 'v3', credentials=creds)
    return service
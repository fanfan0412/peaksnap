import os
from datetime import datetime, timedelta
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# 設定所需權限、服務帳戶金鑰檔案路徑、token 存檔檔名及監控的原始資料夾 ID
SCOPES = ['https://www.googleapis.com/auth/drive']
SERVICE_ACCOUNT_FILE = '<GOOGLE_SERVICE_ACCOUNT_FILE>'  # 替換為你的 JSON 憑證檔案路徑
TOKEN_FILE = 'start_page_token.txt'
ORIGINAL_FOLDER_ID = '1OwWytWyxRXtr6LLAC0nyuvH6Z0NX7xNd'  # 替換為你的「原始資料」資料夾 ID

def get_drive_service():
    """使用服務帳戶建立 Drive API 服務"""
    credentials = service_account.Credentials.from_service_account_file(
        SERVICE_ACCOUNT_FILE, scopes=SCOPES)
    service = build('drive', 'v3', credentials=credentials)
    return service

def get_start_page_token(service):
    """取得上次儲存的 token，若無則從 API 獲取新的 startPageToken"""
    if os.path.exists(TOKEN_FILE):
        with open(TOKEN_FILE, 'r') as f:
            token = f.read().strip()
            if token:
                return token
    token_response = service.changes().getStartPageToken().execute()
    return token_response.get('startPageToken')

def save_start_page_token(token):
    """將最新的 token 儲存到檔案"""
    with open(TOKEN_FILE, 'w') as f:
        f.write(token)

def is_file_in_folder(file_id, folder_id, service):
    """
    遞迴檢查指定的檔案或資料夾是否屬於某個父資料夾
    """
    try:
        file = service.files().get(fileId=file_id, fields='id, parents').execute()
        parents = file.get('parents', [])
        if folder_id in parents:
            return True
        # 遞迴檢查父層
        for parent in parents:
            if is_file_in_folder(parent, folder_id, service):
                return True
    except HttpError as error:
        print(f"檢查檔案 {file_id} 時發生錯誤: {error}")
    return False

def process_changes(service, start_page_token):
    """
    取得變更列表，並列出各筆變更的詳細資訊，包含時間資訊（轉換為 GMT+8）
    """
    try:
        changes = service.changes().list(pageToken=start_page_token, spaces='drive').execute()
    except HttpError as error:
        print(f"取得變更列表時發生錯誤: {error}")
        return start_page_token

    print("取得的變更列表：", changes)
    new_token = changes.get('newStartPageToken', start_page_token)

    for change in changes.get('changes', []):
        file_id = change.get('fileId')
        change_time = change.get('time')
        # 轉換時間格式，API 回傳的是 UTC (Z 表示 UTC)
        try:
            dt_utc = datetime.strptime(change_time, '%Y-%m-%dT%H:%M:%S.%fZ')
        except ValueError:
            dt_utc = datetime.strptime(change_time, '%Y-%m-%dT%H:%M:%SZ')
        dt_gmt8 = dt_utc + timedelta(hours=8)
        
        print(f"變更發生的時間 (UTC): {change_time}")
        print(f"變更發生的時間 (GMT+8): {dt_gmt8.strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3]}")
        
        if change.get('removed'):
            print(f"檔案被刪除：{file_id}")
        else:
            file = change.get('file')
            if file:
                file_name = file.get('name')
                mime_type = file.get('mimeType')
                print(f"檔案新增/修改：{file_id}, 名稱: {file_name}, 類型: {mime_type}")
        print("-" * 60)
    return new_token

def main():
    service = get_drive_service()
    start_page_token = get_start_page_token(service)
    print("使用的 start page token:", start_page_token)
    
    # 取得並處理變更
    new_token = process_changes(service, start_page_token)
    
    # 儲存最新的 token，下次查詢只取得新變更
    save_start_page_token(new_token)
    print("已儲存最新的 start page token.")

if __name__ == '__main__':
    main()

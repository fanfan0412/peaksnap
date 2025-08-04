# scanner.py
from drive_service import get_service_for_change
from folder_cache import update_cache_from_change
import json

TOKEN_FILE = 'start_page_token.txt'

def get_saved_page_token(TOKEN_FILE):
    try:
        with open(TOKEN_FILE, 'r') as f:
            return f.read().strip()
    except FileNotFoundError:
        return None

def save_page_token(TOKEN_FILE, token):
    with open(TOKEN_FILE, 'w') as f:
        f.write(token)

def scan_for_changes(original_folder_id, saved_page_token):
    from task_queue import add_task
    from drive_service import get_service_for_change
    service = get_service_for_change()
    changes_result = service.changes().list(
        pageToken=saved_page_token,
        spaces='drive',
        fields="newStartPageToken, changes(file(id,name,parents,mimeType,trashed), removed)"
    ).execute()
    
    new_page_token = changes_result.get('newStartPageToken', saved_page_token)
    
    for change in changes_result.get('changes', []):
        if 'file' not in change:
            continue
        file_info = change['file']
        removed = change.get('removed', False)
        trashed = file_info.get('trashed', False)
        
        # 如果檔案被永久刪除，直接跳過
        if removed:
            print(f"File {file_info.get('name')} is permanently removed, skipping.")
            continue
        
        # 如果檔案已移至垃圾桶，建立 trash_photo 任務
        if trashed:
            task_data = {
                'file_id': file_info['id'],
                'file_name': file_info['name'],
                'parents': file_info.get('parents', [])
            }
            add_task('trash_photo', task_data)
            print(f"Task added for trashed file: {file_info.get('name')}")
            continue
        
        # 如果檔案不是垃圾桶，檢查是否為 jpg 或 png
        lower_name = file_info.get('name', '').lower()
        if lower_name.endswith('.jpg') or lower_name.endswith('.png'):
            task_data = {
                'file_id': file_info['id'],
                'file_name': file_info['name'],
                'parents': file_info.get('parents', [])
            }
            add_task('organize_photos', task_data)
            print(f"Task added for file: {file_info.get('name')}")
        else:
            print(f"File {file_info.get('name')} is not JPG or PNG, skipping.")
    
    return new_page_token



if __name__ == '__main__':
    original_folder_id = '1OwWytWyxRXtr6LLAC0nyuvH6Z0NX7xNd'
    service = get_service_for_change()
    saved_page_token = get_saved_page_token(TOKEN_FILE)
    if not saved_page_token:
        token_response = service.changes().getStartPageToken().execute()
        saved_page_token = token_response.get('startPageToken')
        print("No saved token found, using new token:", saved_page_token)
    else:
        print("Using saved page token:", saved_page_token)
    
    new_token = scan_for_changes(original_folder_id, saved_page_token)
    print("\nNew page token:", new_token)
    save_page_token(TOKEN_FILE, new_token)

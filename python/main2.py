# main.py
import threading
import time
from drive_service import get_service_for_change, get_service_for_processing
from folder_cache import init_folder_cache_db, print_folder_cache
from scanner import scan_for_changes, get_saved_page_token, save_page_token
from drive_photo_organizer import DrivePhotoOrganizer
from drive_csv_handler import DrivePhotoDatabase,  DriveFolderDatabase, DrivePhotographerDatabase
from task_queue import get_pending_tasks, mark_task_done, mark_task_failed
from threading import Event


# 主要資料夾 ID (根據你的需求替換)
ROOT_FILES = {}  # 儲存從主資料夾取得的檔案名稱與 id 的對應表

def init_drive_and_db():
    # 建立兩個服務物件
    service_change = get_service_for_change()
    drive_processing = get_service_for_processing()
    
    # 取得主資料夾中各檔案的 id（CSV、資料夾、其他）
    root_id = '<FOLDER_ID>'
    response = drive_processing.files().list(
        q=f"'{root_id}' in parents and trashed=false",
        fields="files(id, name)"
    ).execute()
    file_list = response.get('files', [])
    global ROOT_FILES
    ROOT_FILES = {file['name']: file['id'] for file in file_list}
    
    # 初始化 CSV 資料庫 (這裡使用 service_change 來操作 CSV 皆可)
    photo_data_id = ROOT_FILES['photo_data.csv']
    folder_data_id = ROOT_FILES['folder_data.csv']
    photographer_data_id = ROOT_FILES['photographer_data.csv']
    
    photo_db = DrivePhotoDatabase(drive_processing, photo_data_id)
    folder_db = DriveFolderDatabase(drive_processing, folder_data_id)
    photographer_db = DrivePhotographerDatabase(drive_processing, photographer_data_id)
    
    # 設定主要資料夾ID
    original_folder_id = ROOT_FILES['原始數據']
    organized_folder_id = ROOT_FILES['整理數據']
    processed_folder_id = ROOT_FILES['試看數據']
    
    # 建立 Organizer (內部包含 Processor)
    organizer = DrivePhotoOrganizer(
        drive = drive_processing,
        original_folder_id = original_folder_id,
        organized_folder_id = organized_folder_id,
        processed_folder_id = processed_folder_id,
        photo_database = photo_db,
        folder_database = folder_db,
        price_database = None,  # 若有價格資料庫，請實例化
        photographer_database = photographer_db,
        service = service_change
    )
    
    # 初始化快取資料庫 (folder_cache.db)
    init_folder_cache_db()
    
    return service_change, organizer, photo_db

def scanner_thread(service_change, original_folder_id):
    """定期掃描變更，並更新 start_page_token；掃描到新任務時，觸發 new_task_event"""
    from scanner import get_saved_page_token, save_page_token, scan_for_changes
    TOKEN_FILE = 'start_page_token.txt'
    SCAN_INTERVAL = 3600  # 例如 120 秒
    while True:
        saved_token = get_saved_page_token(TOKEN_FILE)
        if not saved_token:
            token_response = service_change.changes().getStartPageToken().execute()
            saved_token = token_response.get('startPageToken')
            print("No saved token found, using new token:", saved_token)
        else:
            print("Using saved page token:", saved_token)
        
        new_token = scan_for_changes(original_folder_id, saved_token)
        print("Scanner: New page token:", new_token)
        save_page_token(TOKEN_FILE, new_token)
        
        # 檢查是否新增任務（這裡可由 scanner 模組在 add_task 時觸發 new_task_event）
        # 假設 scan_for_changes 在建立任務時會呼叫 new_task_event.set()
        # 若未設計，也可以這裡直接呼叫 new_task_event.set() 表示有變更
        new_task_event.set()
        
        time.sleep(SCAN_INTERVAL)

# 假設 new_task_event 為全局 Event
new_task_event = Event()

def task_processor_thread(organizer):
    """定期處理待處理任務；若暫無任務則等待新任務通知"""
    PROCESS_INTERVAL = 5  # 任務處理完成後稍作延遲
    while True:
        tasks = get_pending_tasks(limit=10)
        if tasks:
            # 當有任務時，先清除事件旗標（確保後續等待正常）
            new_task_event.clear()
            for task in tasks:
                task_id = task['id']
                task_type = task['task_type']
                task_data = task['task_data']
                try:
                    if task_type == 'organize_photos':
                        organizer.organize_photo_from_change(task_data)
                    elif task_type == 'trash_photo':
                        organizer.trash_photo_from_change(task_data)
                    mark_task_done(task_id)
                except Exception as e:
                    print(f"Error processing task {task_id}: {e}")
                    mark_task_failed(task_id)
            # 任務處理完後稍作延遲，再重新檢查
            time.sleep(PROCESS_INTERVAL)
        else:
            # 若無任務，僅在第一次進入時輸出一次提示訊息
            if not new_task_event.is_set():
                print("Task Processor: 暫無待處理任務, waiting for new tasks.")
            # 阻塞等待直到 scanner 設置事件（新任務到達）
            new_task_event.wait()
            # 等待返回後清除旗標以便下次正確等待
            new_task_event.clear()
        
def resume_pending_tasks():
    # 從持久化任務佇列中讀取未完成的任務
    pending_tasks = get_pending_tasks(limit=100)
    if pending_tasks:
        print(f"重啟後檢測到 {len(pending_tasks)} 筆未完成任務，開始處理...")
        for task in pending_tasks:
            try:
                # 根據任務類型調用相應處理函數
                if task['task_type'] == 'organize_photos':
                    organizer.organize_photo_from_change(task['task_data'])
                    mark_task_done(task['id'])
            except Exception as e:
                print(f"任務 {task['id']} 處理失敗: {e}")
                # 可以進行重試或標記為失敗
                mark_task_failed(task['id'])
    else:
        print("重啟後，無未完成任務。")

def main():
    service_change, organizer, photo_db = init_drive_and_db()
    original_folder_id = ROOT_FILES['原始數據']
    
    # 啟動掃描線程 (用服務帳戶取得變更)
    scanner = threading.Thread(target=scanner_thread, args=(service_change, original_folder_id), daemon=True)
    # 啟動任務處理線程 (用 OAuth 取得高權限操作)
    processor = threading.Thread(target=task_processor_thread, args=(organizer,), daemon=True)
    
    scanner.start()
    processor.start()
    
    # 重啟後先恢復未完成任務
    resume_pending_tasks()
    
    # 主線程可等待或持續運行，這裡用無限迴圈等待
    try:
        while True:
            time.sleep(10)
    except KeyboardInterrupt:
        print("程序中斷，檢查是否需要強制上傳剩餘 CSV")
        photo_db.force_upload()
        print("退出程序。")
    
    # 除錯：輸出目前快取內容
    print("\nCurrent folder cache:")
    from folder_cache import print_folder_cache
    print_folder_cache()

if __name__ == '__main__':
    main()

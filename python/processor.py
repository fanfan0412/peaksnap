# processor.py
from task_queue import get_pending_tasks, mark_task_done, mark_task_failed
from drive_photo_organizer import DrivePhotoOrganizer
from drive_service import get_drive_service
from drive_csv_handler import DrivePhotoDatabase, DriveFolderDatabase, DrivePhotographerDatabase, DriveCSVBase

def process_tasks(original_folder_id, organized_folder_id, processed_folder_id,
                  photo_data_id, folder_data_id, price_data_id, photographer_data_id):
    service = get_drive_service()
    # 初始化各個 CSV 數據管理物件
    photo_db = DrivePhotoDatabase(service, photo_data_id, file_name='photo_data.csv')
    folder_db = DriveFolderDatabase(service, folder_data_id, file_name='folder_data.csv')
    price_db = DriveCSVBase(service, price_data_id, file_name='price_data.csv')
    photographer_db = DrivePhotographerDatabase(service, photographer_data_id, file_name='photographer_data.csv')
    organizer = DrivePhotoOrganizer(service, original_folder_id, organized_folder_id, processed_folder_id,
                                     photo_db, folder_db, price_db, photographer_db)
    tasks = get_pending_tasks(limit=5)
    for task in tasks:
        task_id = task['id']
        task_type = task['task_type']
        task_data = task['task_data']
        if task_type == 'organize_photos':
            date = task_data.get('date')
            if date:
                try:
                    print(f"Processor: 正在處理日期 {date} 的任務 (任務 ID: {task_id})")
                    organizer.organize_photos(date)
                    mark_task_done(task_id)
                    print(f"Processor: 任務 {task_id} 完成")
                except Exception as e:
                    print(f"Processor: 任務 {task_id} 處理失敗 → {e}")
                    mark_task_failed(task_id)

if __name__ == '__main__':
    # 測試時請替換各個 ID
    original_folder_id = 'YOUR_ORIGINAL_FOLDER_ID'
    organized_folder_id = 'YOUR_ORGANIZED_FOLDER_ID'
    processed_folder_id = 'YOUR_PROCESSED_FOLDER_ID'
    photo_data_id = 'YOUR_PHOTO_DATA_CSV_ID'
    folder_data_id = 'YOUR_FOLDER_DATA_CSV_ID'
    price_data_id = 'YOUR_PRICE_DATA_CSV_ID'
    photographer_data_id = 'YOUR_PHOTOGRAPHER_DATA_CSV_ID'
    
    process_tasks(original_folder_id, organized_folder_id, processed_folder_id,
                  photo_data_id, folder_data_id, price_data_id, photographer_data_id)

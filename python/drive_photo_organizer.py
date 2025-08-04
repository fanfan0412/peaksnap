import os
import time
import random
import shutil
import json
from drive_photo_processor import DrivePhotoProcessor
import os
import io
from googleapiclient.http import MediaIoBaseDownload
from googleapiclient.http import MediaFileUpload
import mimetypes



class DrivePhotoOrganizer:
    def __init__(self, drive, original_folder_id, organized_folder_id, processed_folder_id, photo_database, folder_database, price_database, photographer_database, service):
        self.drive = drive
        self.original_folder_id = original_folder_id
        self.organized_folder_id = organized_folder_id
        self.processed_folder_id = processed_folder_id
        self.photo_database = photo_database
        self.folder_database = folder_database
        self.price_database = price_database
        self.processor = DrivePhotoProcessor(drive, organized_folder_id, processed_folder_id, photo_database, folder_database)
        self.photographer_database = photographer_database
        self.service = service
        
    def generate_photo_id(self):
        """生成唯一照片ID"""
        timestamp = int(time.time() * 1000)
        random_number = random.randint(1000, 9999)
        return f"{timestamp}{random_number}"

    def get_all_jpg_files(self, folder_id, location=None, photographer=None):
        """遞迴獲取指定文件夾中的所有 JPG 文件"""
        jpg_files = []
        file_list = self.drive.ListFile({'q': f"'{folder_id}' in parents and trashed=false"}).GetList()
        for file in file_list:
            if file['mimeType'] == 'application/vnd.google-apps.folder':
                # 如果是文件夾，則進行遞迴檢索
                if location is None:  # 當前層是地點層
                    jpg_files.extend(self.get_all_jpg_files(file['id'], location=file['title']))
                elif photographer is None:  # 當前層是攝影師層
                    jpg_files.extend(self.get_all_jpg_files(file['id'], location, photographer=file['title']))
                else:  # 當前層是照片層
                    jpg_files.extend(self.get_all_jpg_files(file['id'], location, photographer))
            elif file['title'].lower().endswith(('.jpg', '.png')):
                # 如果是 JPG 文件，記錄其地點和攝影師
                jpg_files.append({
                    'title': file['title'],
                    'id': file['id'],
                    'location': location,
                    'photographer': photographer
                })
        return jpg_files

    def get_or_create_folder(self, parent_id, date=None, location=None):
        """
        根據指定的父資料夾 parent_id，
        如果提供 date，則先查找或建立以 date 為名稱的資料夾，
        如果再提供 location，則在 date 資料夾中查找或建立以 location 為名稱的資料夾。
        最後回傳最內層資料夾的 ID。
        使用 google-api-python-client 的方式進行操作。
        """
        current_parent_id = parent_id
    
        if date:
            # 搜尋位於 current_parent_id 之下，且名稱為 date 的資料夾
            q = f"'{current_parent_id}' in parents and trashed=false and mimeType='application/vnd.google-apps.folder' and name='{date}'"
            response = self.drive.files().list(q=q, fields="files(id,name)").execute()
            file_list = response.get('files', [])
            if file_list:
                current_parent_id = file_list[0]['id']
            else:
                # 如果不存在，建立資料夾
                folder_metadata = {
                    'name': date,
                    'mimeType': 'application/vnd.google-apps.folder',
                    'parents': [current_parent_id]
                }
                new_folder = self.drive.files().create(body=folder_metadata, fields='id').execute()
                current_parent_id = new_folder.get('id')
    
        if location:
            # 搜尋位於 current_parent_id 之下，且名稱為 location 的資料夾
            q = f"'{current_parent_id}' in parents and trashed=false and mimeType='application/vnd.google-apps.folder' and name='{location}'"
            response = self.drive.files().list(q=q, fields="files(id,name)").execute()
            file_list = response.get('files', [])
            if file_list:
                return file_list[0]['id']
            else:
                folder_metadata = {
                    'name': location,
                    'mimeType': 'application/vnd.google-apps.folder',
                    'parents': [current_parent_id]
                }
                new_folder = self.drive.files().create(body=folder_metadata, fields='id').execute()
                return new_folder.get('id')
    
        return current_parent_id


    def upload(self, parent_id, date, location, title, file_path):
        """上傳文件到指定文件夾 (使用 google-api-python-client)"""
        folder_id = self.get_or_create_folder(parent_id, date=date, location=location)
        
        # 自動猜測 MIME 類型，預設為 'application/octet-stream'
        mime_type, _ = mimetypes.guess_type(file_path)
        if mime_type is None:
            mime_type = 'application/octet-stream'
            
        media = MediaFileUpload(file_path, mimetype=mime_type, resumable=True)
        file_metadata = {
            'name': title,
            'parents': [folder_id]
        }
        uploaded_file = self.drive.files().create(
            body=file_metadata,
            media_body=media,
            fields='id'
        ).execute()
        return uploaded_file.get('id')

    def organize_photos(self, date):
        """整理指定日期的照片"""
        self.orangized_photos = self.photo_database.load_organized_photos(date)
        folder_id = self.get_or_create_folder(self.original_folder_id, date=date)

        # 遍歷原始數據文件夾
        for files in self.get_all_jpg_files(folder_id):
            if files['title'] in self.orangized_photos['name']:
                continue  # 跳過已整理的照片

            location = files['location']
            photographer = files['photographer']
            
            #獲取照片價格
            try:
                price = self.price_database.find_records({'photographer': photographer})[0].get('price')
            except:
                price = 10
                
            # 獲取或創建整理數據的資料夾 ID
            organized_id, _ = self.folder_database.get_folder_ids(date, location)
            if not organized_id:
                organized_id = self.get_or_create_folder(self.organized_folder_id, date=date, location=location)
                self.folder_database.update_folder_ids(date, location, organized_id=organized_id)

            # 生成唯一照片 ID 和新文件名
            photo_id = self.generate_photo_id()
            ext = os.path.splitext(files['title'])[1]  # 取得原始後綴 (.jpg 或 .png)
            new_filename = f"{photo_id}{ext}"

            # 下載原始照片
            root_directory = 'download/original'
            date_folder = os.path.join(root_directory, date)
            location_folder = os.path.join(date_folder, location)
            photographer_folder = os.path.join(location_folder, photographer)
            os.makedirs(photographer_folder, exist_ok=True)
            file_path = os.path.join(photographer_folder, files['title'])
            file_to_download = self.drive.CreateFile({'id': files['id']})
            file_to_download.GetContentFile(file_path)

            # 上傳到整理數據資料夾
            organized_file_id = self.upload(self.organized_folder_id, date, location, new_filename, file_path)

            # 更新照片數據庫
            self.photo_database.upsert_record(
                {'photo_id': photo_id},
                {
                    'photo_id': photo_id,
                    'original_name': files['title'],
                    'date': date,
                    'location': location,
                    'photographer': photographer,
                    'price': price,
                    'organized_id': organized_file_id,
                    'original_id': files['id']
                }
            )

            # 處理照片並生成試看數據
            self.processor.process_photo({'photo_id': photo_id})
            #照片數量紀錄
            self.folder_database.increment_photo_num(date, location)
            
            # 更新 photographer_data.csv
            self.photographer_database.update_photographer_data(date, photographer, 'uploads')
            
            print(f"整理完成: {files['title']}，ID: {photo_id}")
            
    def organize_photo_from_change(self, task_data):
        """
        針對單一張照片進行整理，從 task 取得基本資訊，再利用 folder_cache 取得完整的父層資訊，
        並依序完成 organize → identify → process。
        
        task_data 是一個字典，應包含：
          - task_data['file_id']: 原始照片的檔案 ID
          - task_data['file_name']: 檔案原始名稱
          - task_data['parents']: 直接父資料夾的 ID 列表
        """
        file_id = task_data.get('file_id')
        file_name = task_data.get('file_name')
        parents = task_data.get('parents', [])
        print('file_id:', file_id)
        
        if not file_id or not file_name or not parents:
            print("Task data 不完整，無法處理。")
            return
    
        # 從父資料夾取得完整父層資訊（這裡假設 get_full_parent_chain_dict 使用 self.drive）
        from folder_cache import get_full_parent_chain_dict
        parent_info = get_full_parent_chain_dict(file_id, self.drive)
        if not parent_info:
            print("無法取得父資料夾完整資訊，跳過該任務。")
            return
    
        print('parent_info: ', parent_info)
        date = parent_info.get('date')
        location = parent_info.get('location')
        photographer = parent_info.get('photographer')
        if not (date and location and photographer):
            parts = parent_info.get('name', '').split('_')
            if len(parts) >= 3:
                date, location, photographer = parts[0], parts[1], parts[2]
            else:
                print("父資料夾資訊不足，無法解析日期、地點、攝影師。")
                return
    
        # 檢查是否已整理過
        organized_photos = self.photo_database.load_organized_photos(date)
        if file_name in organized_photos['name']:
            print(f"照片 {file_name} 已整理過，跳過。")
            # 可在這裡更新 task 狀態為 'organized'
            return
    
        try:
            price = self.price_database.find_records({'photographer': photographer})[0].get('price')
        except Exception:
            price = 10
    
        # 獲取或創建整理後資料夾 ID
        organized_id, _ = self.folder_database.get_folder_ids(date, location)
        if not organized_id:
            organized_id = self.get_or_create_folder(self.organized_folder_id, date=date, location=location)
            self.folder_database.update_folder_ids(date, location, organized_id=organized_id)
    
        # 生成唯一照片 ID 與新檔名
        photo_id = self.generate_photo_id()
        ext = os.path.splitext(file_name)[1]
        new_filename = f"{photo_id}{ext}"
    
        # 建立下載目錄結構
        root_directory = 'download/original'
        date_folder = os.path.join(root_directory, date)
        location_folder = os.path.join(date_folder, location)
        photographer_folder = os.path.join(location_folder, photographer)
        os.makedirs(photographer_folder, exist_ok=True)
        local_file_path = os.path.join(photographer_folder, file_name)
    
        # 使用 google-api-python-client 下載原始照片
        request = self.drive.files().get_media(fileId=file_id)
        fh = io.FileIO(local_file_path, 'wb')
        downloader = MediaIoBaseDownload(fh, request)
        done = False
        while not done:
            status, done = downloader.next_chunk()
        fh.close()
    
        # 上傳到整理資料夾，取得上傳後的 organized_file_id
        organized_file_id = self.upload(self.organized_folder_id, date, location, new_filename, local_file_path)
    
        # 新增照片資料記錄，狀態標記為 'organized'
        self.photo_database.upsert_record(
            {'photo_id': photo_id},
            {
                'photo_id': photo_id,
                'original_name': file_name,
                'date': date,
                'location': location,
                'photographer': photographer,
                'price': price,
                'organized_id': organized_file_id,
                'original_id': file_id,
                'status': 'organized'
            }
        )
    
        # 呼叫 Processor 進行後續處理（例如 identify、打水印、縮圖、上傳試看資料夾）
        self.processor.process_photo({'photo_id': photo_id})
        
        # 任務處理完後更新狀態為 'processed'
        self.photo_database.upsert_record(
            {'photo_id': photo_id},
            {'status': 'processed'}
        )
    
        # 更新統計數據
        self.folder_database.increment_photo_num(date, location)
        self.photographer_database.update_photographer_data(date, photographer, 'uploads')
        
        print(f"Organizer: 完成整理單張照片: {file_name}，新ID: {photo_id}")
        
        if self.photo_database.new_records_count >= 20:
            self.photo_database.upload_to_cloud()
            
    def trash_photo_from_change(self, task_data):
        """
        處理 trash_photo 任務：
          根據 task_data 中的 file_id，在 photo_data 中查找對應記錄，
          並將該記錄的 status 更新為 "removed"（表示下架）。
        """
        file_id = task_data.get('file_id')
        if not file_id:
            print("Task data 缺少 file_id，無法處理 trash_photo 任務。")
            return
    
        # 查找 photo_database 中 original_id 為 file_id 的記錄
        records = self.photo_database.find_records({'original_id': file_id})
        if records:
            # 更新該記錄的 status 為 "removed"
            self.photo_database.upsert_record({'original_id': file_id}, {'status': 'removed'})
            print(f"Photo {task_data.get('file_name')} status updated to 'removed'.")
        else:
            print(f"No photo record found for file_id {file_id}.")

        

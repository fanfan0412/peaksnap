# drive_photo_organizer.py
import os
import time
import random
import shutil
import json
from drive_photo_processor import DrivePhotoProcessor

class DrivePhotoOrganizer:
    def __init__(self, drive, original_folder_id, organized_folder_id, processed_folder_id,
                 photo_database, folder_database, price_database, photographer_database):
        self.drive = drive
        self.original_folder_id = original_folder_id
        self.organized_folder_id = organized_folder_id
        self.processed_folder_id = processed_folder_id
        self.photo_database = photo_database
        self.folder_database = folder_database
        self.price_database = price_database
        self.processor = DrivePhotoProcessor(drive, organized_folder_id, processed_folder_id,
                                              photo_database, folder_database)
        self.photographer_database = photographer_database
        
    def generate_photo_id(self):
        """生成唯一照片ID"""
        timestamp = int(time.time() * 1000)
        random_number = random.randint(1000, 9999)
        return f"{timestamp}{random_number}"

    def get_all_jpg_files(self, folder_id, location=None, photographer=None):
        """遞迴獲取指定文件夾中的所有 JPG 或 PNG 文件"""
        jpg_files = []
        file_list = self.drive.ListFile({'q': f"'{folder_id}' in parents and trashed=false"}).GetList()
        for file in file_list:
            if file['mimeType'] == 'application/vnd.google-apps.folder':
                if location is None:
                    jpg_files.extend(self.get_all_jpg_files(file['id'], location=file['title']))
                elif photographer is None:
                    jpg_files.extend(self.get_all_jpg_files(file['id'], location, photographer=file['title']))
                else:
                    jpg_files.extend(self.get_all_jpg_files(file['id'], location, photographer))
            elif file['title'].lower().endswith(('.jpg', '.png')):
                jpg_files.append({
                    'title': file['title'],
                    'id': file['id'],
                    'location': location,
                    'photographer': photographer
                })
        return jpg_files

    def get_or_create_folder(self, parent_id, date=None, location=None):
        """獲取或創建指定的日期/地點資料夾"""
        current_parent_id = parent_id
        if date:
            file_list = self.drive.ListFile({
                'q': f"'{current_parent_id}' in parents and trashed=false and mimeType='application/vnd.google-apps.folder' and title='{date}'"
            }).GetList()
            if file_list:
                current_parent_id = file_list[0]['id']
            else:
                new_folder = self.drive.CreateFile({
                    'title': date,
                    'mimeType': 'application/vnd.google-apps.folder',
                    'parents': [{'id': current_parent_id}]
                })
                new_folder.Upload()
                current_parent_id = new_folder['id']
        if location:
            file_list = self.drive.ListFile({
                'q': f"'{current_parent_id}' in parents and trashed=false and mimeType='application/vnd.google-apps.folder' and title='{location}'"
            }).GetList()
            if file_list:
                return file_list[0]['id']
            else:
                new_folder = self.drive.CreateFile({
                    'title': location,
                    'mimeType': 'application/vnd.google-apps.folder',
                    'parents': [{'id': current_parent_id}]
                })
                new_folder.Upload()
                return new_folder['id']
        return current_parent_id

    def upload(self, parent_id, date, location, title, file_path):
        """上傳文件到指定文件夾"""
        folder_id = self.get_or_create_folder(parent_id, date=date, location=location)
        file = self.drive.CreateFile({'title': title, 'parents': [{'id': folder_id}]})
        file.SetContentFile(file_path)
        file.Upload()
        return file['id']

    def organize_photos(self, date):
        """整理指定日期的照片"""
        organized_photos = self.photo_database.load_organized_photos(date)
        folder_id = self.get_or_create_folder(self.original_folder_id, date=date)
        for files in self.get_all_jpg_files(folder_id):
            if files['title'] in organized_photos['name']:
                continue  # 已整理過就跳過
            location = files['location']
            photographer = files['photographer']
            try:
                price = self.price_database.find_records({'photographer': photographer})[0].get('price')
            except:
                price = 10
            organized_id, _ = self.folder_database.get_folder_ids(date, location)
            if not organized_id:
                organized_id = self.get_or_create_folder(self.organized_folder_id, date=date, location=location)
                self.folder_database.update_folder_ids(date, location, organized_id=organized_id)
            photo_id = self.generate_photo_id()
            ext = os.path.splitext(files['title'])[1]
            new_filename = f"{photo_id}{ext}"
            root_directory = 'download/original'
            date_folder = os.path.join(root_directory, date)
            location_folder = os.path.join(date_folder, location)
            photographer_folder = os.path.join(location_folder, photographer)
            os.makedirs(photographer_folder, exist_ok=True)
            file_path = os.path.join(photographer_folder, files['title'])
            file_to_download = self.drive.CreateFile({'id': files['id']})
            file_to_download.GetContentFile(file_path)
            organized_file_id = self.upload(self.organized_folder_id, date, location, new_filename, file_path)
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
            # 呼叫 processor 處理照片（浮水印、縮圖等）
            self.processor.process_photo({'photo_id': photo_id})
            self.folder_database.increment_photo_num(date, location)
            self.photographer_database.update_photographer_data(date, photographer, 'uploads')
            print(f"Organizer: 整理完成: {files['title']}，ID: {photo_id}")
            
    def organize_photo_from_change(self, file_info):
        """
        針對單一張照片進行整理。
        file_info 是一個字典，包含以下鍵：
          - id: 照片的原始檔案ID
          - title: 照片原始檔名
          - date: 從父資料夾獲得的日期
          - location: 從父資料夾獲得的地點
          - photographer: 從父資料夾獲得的攝影師
        """
        # 假設 file_info 中包含 date, location, photographer
        date = file_info.get('date')
        location = file_info.get('location')
        photographer = file_info.get('photographer')

        # 檢查該照片是否已整理過（依據原始檔名）
        organized_photos = self.photo_database.load_organized_photos(date)
        if file_info['title'] in organized_photos['name']:
            print(f"照片 {file_info['title']} 已整理過，跳過。")
            return

        # 獲取照片價格
        try:
            price = self.price_database.find_records({'photographer': photographer})[0].get('price')
        except Exception:
            price = 10

        # 獲取或創建整理後資料夾
        organized_id, _ = self.folder_database.get_folder_ids(date, location)
        if not organized_id:
            organized_id = self.get_or_create_folder(self.organized_folder_id, date=date, location=location)
            self.folder_database.update_folder_ids(date, location, organized_id=organized_id)

        # 生成唯一照片ID與新檔名
        photo_id = self.generate_photo_id()
        ext = os.path.splitext(file_info['title'])[1]  # 保留原始後綴 (.jpg, .png)
        new_filename = f"{photo_id}{ext}"

        # 下載原始照片
        root_directory = 'download/original'
        date_folder = os.path.join(root_directory, date)
        location_folder = os.path.join(date_folder, location)
        photographer_folder = os.path.join(location_folder, photographer)
        os.makedirs(photographer_folder, exist_ok=True)
        file_path = os.path.join(photographer_folder, file_info['title'])
        file_to_download = self.drive.CreateFile({'id': file_info['id']})
        file_to_download.GetContentFile(file_path)

        # 上傳至整理資料夾
        organized_file_id = self.upload(self.organized_folder_id, date, location, new_filename, file_path)

        # 更新照片資料庫
        self.photo_database.upsert_record(
            {'photo_id': photo_id},
            {
                'photo_id': photo_id,
                'original_name': file_info['title'],
                'date': date,
                'location': location,
                'photographer': photographer,
                'price': price,
                'organized_id': organized_file_id,
                'original_id': file_info['id']
            }
        )

        # 進行後續照片處理（例如浮水印、縮圖）
        self.processor.process_photo({'photo_id': photo_id})

        # 更新資料夾與攝影師統計數據
        self.folder_database.increment_photo_num(date, location)
        self.photographer_database.update_photographer_data(date, photographer, 'uploads')

        print(f"Organizer: 完成整理單張照片: {file_info['title']}，新ID: {photo_id}")

if __name__ == '__main__':
    pass

# encoding=utf-8
import shutil
import os
from drive_photo_database import DrivePhotoDatabase

class DrivePhotoRecovery:
    def __init__(self, drive, original_folder_id, organized_folder_id, photo_database):
        self.original_folder_id = original_folder_id
        self.organized_folder_id = organized_folder_id
        self.database = photo_database
        
    def upload(self, target_id, date, location, title, file_path):
        date_folder_id = self.get_or_create_folder(target_id, date)
        location_folder_id = self.get_or_create_folder(date_folder_id, location)
        file = self.drive.CreateFile({'title': title, 'parents': [{'id': location_folder_id}]})
        file.SetContentFile(file_path)
        file.Upload()
        return file['id']

    def recover_photo(self, photo_info):
        """根據 photo_id 恢復誤刪的照片"""
        photo_data = self.database.find_photo(photo_info)
        
        if not photo_data:
            print(f"未找到資訊為 {photo_info} 的照片")
            return

        photo_id = photo_data[0]
        original_name = photo_data[1]
        date = photo_data[2]
        location = photo_data[3]
        photographer = photo_data[4]
        original_id = photo_data[-3]
        
        
        # 從原始資料夾中找到對應的照片
        original_photo_path = os.path.join('download/original', date, location, photographer, original_name)
        if not os.path.exists(original_photo_path):
            file_to_download = self.drive.CreateFile({'id': original_id})
            file_to_download.GetContentFile(original_photo_path)
            
        organized_id = self.upload(self.organized_folder_id, date, location, f'{photo_id}.jpg', original_photo_path)
        self.database.update_photo_data({'photo_id': photo_id, 'organized_id': organized_id})
            

        if not os.path.exists(original_photo_path):
            print(f"找不到原始照片 {original_name}，無法恢復")
            return

        # 將照片拷貝回整理資料夾中
        target_dir = os.path.join('download/organized', date, location)
        os.makedirs(target_dir, exist_ok=True)
        target_photo_path = os.path.join(target_dir, f"{photo_id}.jpg")

        shutil.copy(original_photo_path, target_photo_path)

        # 更新數據庫中的狀態
        self.database.update_status(photo_id, 'on')
        print(f"照片 {original_name} 已成功恢復至 {target_photo_path}")

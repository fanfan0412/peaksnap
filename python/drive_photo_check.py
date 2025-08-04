# encoding=utf-8
import csv
import pandas as pd
from datetime import datetime
from drive_photo_organizer import DrivePhotoOrganizer
from drive_photo_recovery import DrivePhotoRecovery
from drive_photo_processor import DrivePhotoProcessor
from drive_photo_database import DrivePhotoDatabase
from drive_folder_database import DriveFolderDatabase

class DrivePhotoCheck:
    def __init__(self, drive, original_folder_id, organized_folder_id, processed_folder_id, photo_database, folder_database):
        self.drive = drive
        self.original_folder_id = original_folder_id
        self.organized_folder_id = organized_folder_id
        self.processed_folder_id = processed_folder_id
        self.photo_database = photo_database
        self.folder_database = folder_database
        
    def get_all_jpg_files(self, folder_id, jpg_files_set=None):
        # 初始化集合，如果传入了jpg_files_set则继续添加
        if jpg_files_set is None:
            jpg_files_set = set()
        
        # 获取当前文件夹中的所有文件和文件夹
        file_list = self.drive.ListFile({'q': f"'{folder_id}' in parents and trashed=false"}).GetList()
    
        for file in file_list:
            if file['mimeType'] == 'application/vnd.google-apps.folder':
                # 如果是文件夹，则递归调用该函数
                self.get_all_jpg_files(file['id'], jpg_files_set)
            elif file['title'].endswith('.jpg'):
                # 如果是.jpg文件，则添加到集合中
                jpg_files_set.add(file['id'])
        
        return jpg_files_set
    
    def get_subfolders(self, parent_folder_id):
        # 查詢該資料夾下的所有子資料夾
        query = f"'{parent_folder_id}' in parents and mimeType='application/vnd.google-apps.folder' and trashed=false"
        file_list = self.drive.ListFile({'q': query}).GetList()
        
        # 建立字典存放子資料夾名稱和對應的 id
        subfolders = {folder['title']: folder['id'] for folder in file_list}
        
        return subfolders
        
    def check_folders(self, stop_date):
        """ 核對每個資料夾是否符合預期照片數量 """
        stop_date = datetime.strptime(stop_date, '%Y.%m.%d')
        
        #加載三個folder中既有的日期資料夾
        original_file_list = self.get_subfolders(self, self.original_folder_id)
        organized_file_list = self.get_subfolders(self, self.organized_folder_id)
        processed_file_list = self.get_subfolders(self, self.processed_folder_id)
        for file_date in original_file_list:
            try:
                current_date = datetime.strptime(file_date, '%Y.%m.%d')
            except:
                print(f'find a file named {file_date} in original_folder')
                continue
            if current_date >= stop_date:
                continue
            
            folder_data = self.folder_database.query_foldeer_data(file_date)
            
            folder_data = self.query_folder_data(file_date)
            original_ids = self.get_all_jpg_files(original_file_list[file_date])
            organized_ids = self.get_all_jpg_files(organized_file_list[file_date])
            processed_ids = self.get_all_jpg_files(processed_file_list[file_date])
            
            #從最後修改日期檢查
            # 檢查整理資料夾中的照片數量是否匹配紀錄
            if len(len(original_ids), len(organized_ids), len(processed_ids), folder_data['organized_count'], folder_data['processed_count']) == 1:
                print(f"Folder {file_date} is correct.")
                continue
            else:
                print(f'{file_date} not correct')
            
            # 確認缺失的照片或新增的照片
            date_records = self.photo_database.find_photo({'date': file_date})
            df_filtered = pd.DataFrame(date_records, columns=["date", "original_id", "organized_id", "processed_id"])

            # 获取符合日期的ID集合
            original_ids_db = set(df_filtered['original_id'])
            organized_ids_db = set(df_filtered['organized_id'])
            processed_ids_db = set(df_filtered['processed_id'])
            
            # original_id比對#新增turnoff
            original_missing_in_db = original_ids - original_ids_db
            
            if original_missing_in_db:
                organizer = DrivePhotoOrganizer(self.original_folder_id, self.organized_folder_id)
                organizer.organize_photos(file_date)
            
            # organized_id比對
            organized_missing_in_db = organized_ids - organized_ids_db
            db_missing_in_organized = organized_ids_db - organized_ids
            
            if organized_missing_in_db:
                for file_id in organized_missing_in_db:
                    file = self.drive.CreateFile({'id': file_id})
                    file.Delete()
            
            if db_missing_in_organized:
                recovery = DrivePhotoRecovery(self.drive, self.original_folder_id, self.organized_folder_id)
                for file_id in db_missing_in_organized:
                    recovery.recover_photo({'organized_id': file_id})
            
            # processed_id比對
            processed_missing_in_db = processed_ids - processed_ids_db
            db_missing_in_processed = processed_ids_db - processed_ids
            
            if processed_missing_in_db:
                for file_id in organized_missing_in_db:
                    file = self.drive.CreateFile({'id': file_id})
                    file.Delete()
            
            if db_missing_in_organized:
                processor = DrivePhotoProcessor(self.drive, self.organized_folder_id, self.processed_folder_id)
                for file_id in db_missing_in_organized:
                    processor.process_photo({'organized_id': file_id})            

    def get_recorded_photos(self, date):
        """ 從數據關係檔案中獲取已記錄的照片 """
        with open(self.data_relation_csv, 'r', encoding='utf-8') as csvfile:
            reader = csv.DictReader(csvfile)
            return [row['photo_id'] for row in reader if row['date'] == date]



if __name__ == '__main__':
    original_folder_id = '1OwWytWyxRXtr6LLAC0nyuvH6Z0NX7xNd'
    organized_folder_id = '1-mkmp7l4sLefjs8NS5ogJEf9yScvLAyS'
    processed_folder_id = '1gmQkx9bfWt_0oWrRTe8LWRZVgPmTiLXZ'
    folder_record_csv = 'folder_data.csv'
    data_relation_csv = 'photo_data.csv'
    check = DrivePhotoCheck(original_folder_id, organized_folder_id, processed_folder_id)
    check.check_folders('2024.10.08')
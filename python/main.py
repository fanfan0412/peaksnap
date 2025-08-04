import time
# -*- coding: utf-8 -*-
from pydrive.auth import GoogleAuth
from pydrive.drive import GoogleDrive
from drive_csv_handler import DrivePhotoDatabase, DriveFolderDatabase, DrivePhotographerDatabase, DriveCSVBase
from drive_photo_organizer import DrivePhotoOrganizer

gauth = GoogleAuth()
gauth.LoadCredentialsFile("mycreds.txt")
if gauth.credentials is None:
    gauth.LocalWebserverAuth()  # 第一次驗證時會彈出網頁進行授權
elif gauth.access_token_expired:
    gauth.Refresh()
else:
    gauth.Authorize()
gauth.SaveCredentialsFile("mycreds.txt")
drive = GoogleDrive(gauth)

# 獲取主資料夾中各個檔案的 id
root_id = '<FOLDER_ID>'
file_list = drive.ListFile({'q': f"'{root_id}' in parents and trashed=false"}).GetList()
files = {file['title']: file['id'] for file in file_list}

original_folder_id = files['原始數據']
organized_folder_id = files['整理數據']
processed_folder_id = files['試看數據']
photo_data_id = files['photo_data.csv']
folder_data_id = files['folder_data.csv']
order_data_id = files['order_data.csv']
price_data_id = files['price_data.csv']
photographer_data_id = files['photographer_data.csv']

photo_database = DrivePhotoDatabase(drive, photo_data_id, file_name='photo_data.csv')
folder_database =  DriveFolderDatabase(drive, folder_data_id, file_name='folder_data.csv')
price_database = DriveCSVBase(drive, price_data_id, file_name='price_data.csv')
photographer_database = DrivePhotographerDatabase(drive, photographer_data_id, file_name='photographer_data.csv')
organize = DrivePhotoOrganizer(drive, original_folder_id, organized_folder_id, processed_folder_id,
                                photo_database, folder_database, price_database, photographer_database)

# while True:
#     # 取得原始資料夾中所有檔案的列表，假設每個檔案的 title 是一個日期（例如 '2025.02.26'）
#     original_file_list = drive.ListFile({'q': f"'{original_folder_id}' in parents and trashed=false"}).GetList()
#     original_dates = [file['title'] for file in original_file_list]
    
#     # 針對每個日期進行照片整理
#     for date in original_dates:
#         organize.organize_photos(date)
    
#     # 每小時運行一次 (3600 秒)
#     time.sleep(3600)


# for date in original_files:
#     organize.organize_photos(date)
date = '2025.02.02'
organize.organize_photos(date)
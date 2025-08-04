from PIL import Image, ImageDraw, ImageFont
import os
from drive_photo_identify import DrivePhotoIdentify
import io
from googleapiclient.http import MediaIoBaseDownload
from googleapiclient.http import MediaFileUpload
import mimetypes



class DrivePhotoProcessor:
    def __init__(self, drive, organized_folder_id, processed_folder_id, photo_database, folder_database):
        self.drive = drive
        self.organized_folder_id = organized_folder_id
        self.processed_folder_id = processed_folder_id
        self.photo_database = photo_database
        self.folder_database = folder_database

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

    def process_photo(self, photo_query_info, watermark_text="PeakSnap"):
        """
        處理指定的照片：
         - 下載整理後的照片（若本地不存在）
         - 呼叫照片識別模組獲取特徵（這裡假設為固定返回）
         - 生成縮圖、加水印，並上傳到試看資料夾
         - 更新 photo_database 記錄
        """
        photo_info = self.photo_database.find_records(photo_query_info)[0]
        photo_id = photo_info.get('photo_id')
        date = photo_info.get('date')
        location = photo_info.get('location')
        photographer = photo_info.get('photographer')
        
        # 取得或建立處理後資料夾
        _, processed_id = self.folder_database.get_folder_ids(date, location)
        if not processed_id:
            processed_id = self.get_or_create_folder(self.processed_folder_id, date=date, location=location)
            self.folder_database.update_folder_ids(date, location, processed_id=processed_id)
        
        # 下載整理後照片（使用 google-api-python-client 下載）
        photo_path = f"download/organized/{date}/{location}/{photo_id}.jpg"
        if not os.path.exists(photo_path):
            os.makedirs(os.path.join("download/organized", date, location), exist_ok=True)
            request = self.drive.files().get_media(fileId=photo_info['organized_id'])
            fh = io.FileIO(photo_path, 'wb')
            downloader = MediaIoBaseDownload(fh, request)
            done = False
            while not done:
                status, done = downloader.next_chunk()
            fh.close()
        
        # 呼叫識別模組獲取照片特徵
        features = DrivePhotoIdentify(self.drive).identify_photo(photo_path)
        # 這裡假設 features 為字典，例如 {'helmet': 'red', 'jacket': 'blue', 'pants': 'black'}
        feature_parts = [f"{k} {v}" for k, v in features.items()]
        feature_str = "_".join(feature_parts)
        # 生成新檔名
        new_photo_name = f"{feature_str}_{photographer}_{photo_id}.jpg"
        
        file_parent_path = os.path.join("download/processed", date, location)
        processed_file_path = os.path.join(file_parent_path, new_photo_name)
        os.makedirs(file_parent_path, exist_ok=True)
        
        thumbnail = self.generate_thumbnail(photo_path)
        watermarked_photo = self.add_watermark(thumbnail, watermark_text)
        watermarked_photo.save(processed_file_path)
        
        processed_file_id = self.upload(self.processed_folder_id, date, location, new_photo_name, processed_file_path)
        
        update_info = {'photo_id': photo_id, 'processed_id': processed_file_id}
        update_info.update(features)
        self.photo_database.upsert_record({'photo_id': photo_id}, update_info)

    def generate_thumbnail(self, photo_path):
        """生成縮圖"""
        img = Image.open(photo_path)
        img.thumbnail((800, 600))
        return img

    def add_watermark(self, image, watermark_text="PeakSnap"):
        # 如果圖像不是RGBA，先轉換
        if image.mode != "RGBA":
            image = image.convert("RGBA")
        
        # 建立一個完全透明的覆蓋層
        overlay = Image.new('RGBA', image.size, (255, 255, 255, 0))
        draw = ImageDraw.Draw(overlay)
        font = ImageFont.load_default()
        width, height = image.size
        text_bbox = draw.textbbox((0, 0), watermark_text, font=font)
        text_width = text_bbox[2] - text_bbox[0]
        text_height = text_bbox[3] - text_bbox[1]
        
        # 調整填充色為深色（例如黑色半透明）
        for x in range(0, width, text_width + 50):
            for y in range(0, height, text_height + 50):
                draw.text((x, y), watermark_text, font=font, fill=(0, 0, 0, 128))
        
        # 將覆蓋層合成到原始圖像上
        watermarked_image = Image.alpha_composite(image, overlay)
        # 如果最終要保存成JPEG（不支援透明度），則轉回RGB
        return watermarked_image.convert("RGB")



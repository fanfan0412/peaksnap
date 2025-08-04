import os
import csv
import shutil
from datetime import datetime
from drive_photo_database import DrivePhotoDatabase
from drive_folder_database import DriveFolderDatabase
import pandas as pd
from googleapiclient.errors import HttpError

class DriveOrderProcessor:
    def __init__(self, drive, spreadsheet, order_data_csv_id, organized_data_dir, order_data_folder_id, price_data_csv_id):
        self.drive = drive
        self.spreadsheet = spreadsheet
        self.order_data_csv_id = order_data_csv_id
        self.organized_data_dir = organized_data_dir
        self.order_data_folder_id = order_data_folder_id
        self.price_data_csv_id = price_data_csv_id
        os.makedirs('database', exist_ok=True)
        self.order_file_path = 'database/order_data.csv'
        self.price_data_csv_path = 'database/price_data.csv'
        self.load_order_data()
        self.load_price_data()

    def load_order_data(self):
        """下載並加載訂單資料"""
        if not os.path.exists(self.order_file_path):
            file_to_download = self.drive.CreateFile({'id': self.order_data_csv_id})
            file_to_download.GetContentFile(self.order_file_path)
        self.order_df = pd.read_csv(self.order_file_path, dtype=str)

    def load_price_data(self):
        if not os.path.exists(self.price_data_csv_path):
            self.download_price_data()
        self.price_df = pd.read_csv(self.price_data_csv_path, dtype=str)

    def download_price_data(self):
        file_to_download = self.drive.CreateFile({'id': self.price_data_csv_id})
        file_to_download.GetContentFile(self.price_data_csv_path)

    def load_order_data(self):
        if not os.path.exists(self.order_file_path):
            self.download_order_data()
        self.order_df = pd.read_csv(self.order_file_path, dtype=str)

    def download_order_data(self):
        file_to_download = self.drive.CreateFile({'id': self.order_data_csv_id})
        file_to_download.GetContentFile(self.order_file_path)

    def upload_order_data(self):
        """上傳訂單資料到雲端"""
        self.order_df.to_csv(self.order_file_path, index=False)
        file = self.drive.CreateFile({'id': self.order_data_csv_id})
        file.SetContentFile(self.order_file_path)
        file.Upload()
        print("訂單資料已上傳")

    def detect_and_process_orders(self):
        """檢測並處理訂單，包括生成缺少的訂單 ID 和處理 status 為 'ok' 的訂單"""
        sheet_data = self.get_sheet_data()
        for row in sheet_data:
            if not row.get('order_id'):
                # 如果沒有訂單 ID，生成訂單 ID 並更新試算表
                order_id = self.generate_order_id()
                row['order_id'] = order_id
                self.update_sheet_order_id(row)
                print(f"Generated order ID {order_id} for new order.")
            
            if row.get('status') == 'ok' and row.get('order_id'):
                # 如果訂單狀態為 'ok'，且訂單已有 ID，則進行處理
                order_id, total_price, order_folder_id = self.process_order(row)
                print(f"Order {order_id} processed and recorded.")

    def get_sheet_data(self):
        """獲取 Google 試算表中的回應資料"""
        try:
            # 先獲取標題行（假設標題行位於 A1:H1）
            response = self.spreadsheet.values().get(
                spreadsheetId='1bIopJT2leaWfkvXO_IJsfndraX2-4H-Cb0LdoNYtNMU',
                range='A1:F1'
            ).execute()
            headers = response.get('values', [])[0]  # 獲取標題行

            # 找出每個欄位的索引
            header_index = {header: idx for idx, header in enumerate(headers)}

            # 獲取所有回應資料（從第二行開始）
            response = self.spreadsheet.values().get(
                spreadsheetId='1bIopJT2leaWfkvXO_IJsfndraX2-4H-Cb0LdoNYtNMU',
                range='A2:F'
            ).execute()
            values = response.get('values', [])

            sheet_data = []
            for row in values:
                # 使用標題行找到相應欄位的值
                sheet_data.append({
                    'order_date': row[header_index['時間戳記']] if header_index['時間戳記'] < len(row) else '',
                    'buyer_account': row[header_index['帳號']] if header_index['帳號'] < len(row) else '',
                    'buyer_email': row[header_index['電子郵件地址']] if header_index['電子郵件地址'] < len(row) else '',
                    'photo_ids': row[header_index['下單照片(一行一個id)']].split('\n') if header_index['下單照片(一行一個id)'] < len(row) else [],
                    'status': row[header_index['status']] if header_index['status'] < len(row) else '',
                    'order_id': row[header_index['order_id']] if header_index['order_id'] < len(row) else ''
                })

            return sheet_data
        except HttpError as error:
            print(f"An error occurred: {error}")
            return []

    def update_sheet_order_id(self, order_row):
        """更新 Google 試算表中的訂單 ID"""
        # 假設這裡透過 Google Sheets API 更新訂單 ID
        pass

    def process_order(self, order_row):
        """處理訂單，生成訂單資料夾並保存照片"""
        order_id = order_row['order_id']
        order_date = order_row['order_date']
        buyer_account = order_row['buyer_account']
        buyer_email = order_row['buyer_email']
        photo_ids = order_row['photo_ids']
        total_price = 0

        # 替換 '上午' 和 '下午'
        if '上午' in order_date:
            order_date = order_date.replace('上午', 'AM')
        elif '下午' in order_date:
            order_date = order_date.replace('下午', 'PM')

        # 解析訂單日期
        try:
            order_date_formatted = datetime.strptime(order_date, '%Y/%m/%d %p %I:%M:%S').strftime('%Y.%m.%d')
        except ValueError as e:
            print(f"日期解析失敗: {e}")
            return None, 0, None

        # 生成對應的日期資料夾
        date_folder_id = self.get_or_create_folder(self.order_data_folder_id, order_date_formatted)
        order_folder_id = self.get_or_create_folder(date_folder_id, order_id)

        # 讀取照片資料庫
        photo_db = DrivePhotoDatabase(self.drive)

        # 處理照片
        order_records = []
        for photo_id in photo_ids:
            photo_info = photo_db.find_photo({'photo_id': photo_id})
            if photo_info:
                photo_info = photo_info[0]
                photographer = photo_info.get('photographer')
                price = self.get_photo_price(photographer)
                total_price += price

                # 確認本地是否有該照片，若無則從整理數據下載
                local_photo_path = os.path.join('download/organized', photo_info['date'], photo_info['location'], f"{photo_id}.jpg")
                if not os.path.exists(local_photo_path):
                    # 如果本地没有该照片，则从云端下载
                    os.makedirs(os.path.dirname(local_photo_path), exist_ok=True)  # 确保目录存在
                    file_to_download = self.drive.CreateFile({'id': photo_info['organized_id']})
                    file_to_download.GetContentFile(local_photo_path)

                # 將照片上傳至訂單資料夾
                self.upload_photo_to_order_folder(order_folder_id, photo_id, local_photo_path)

                # 訂單記錄
                order_records.append({
                    "order_id": order_id,
                    "order_date": order_date,
                    "buyer_account": buyer_account,
                    "buyer_email": buyer_email,
                    "photo_id": photo_id,
                    "photo_date": photo_info['date'],
                    "location": photo_info['location'],
                    "photographer": photographer,
                    "price": price,
                    "total_price": total_price,  # 統一顯示為該訂單的總價
                    "download_url": order_folder_id  # 記錄資料夾的 ID
                })

        # 更新訂單記錄中的總價
        for record in order_records:
            record['total_price'] = total_price

        # 將訂單記錄保存至 CSV
        new_order_df = pd.DataFrame(order_records)
        self.order_df = pd.concat([self.order_df, new_order_df], ignore_index=True)
        self.upload_order_data()
        return order_id, total_price, order_folder_id

    def get_photo_price(self, photographer):
        """根據攝影師名稱從價格資料中獲取照片價格"""
        price_row = self.price_df[self.price_df['photographer'] == photographer]
        if not price_row.empty:
            return int(price_row['price'].iloc[0])
        return 0

    def generate_order_id(self):
        """生成唯一訂單號"""
        now = datetime.now()
        date_str = now.strftime('%y%m%d')
        seconds = now.hour * 3600 + now.minute * 60 + now.second
        second_str = str(seconds).zfill(5)
        return f"{date_str}{second_str}"

    def process_ok_orders(self):
        """檢測數據表中 status 為 'ok' 的訂單，並記錄到 order_data.csv"""
        sheet_data = self.get_sheet_data()
        for row in sheet_data:
            if row.get('status') == 'ok' and row.get('order_id'):
                # 如果訂單狀態為 'ok'，且訂單已有 ID，則進行處理
                order_id, total_price, order_folder_id = self.process_order(row)
                print(f"Order {order_id} processed and recorded.")

    def get_or_create_folder(self, parent_id, folder_name):
        """在 Google Drive 中查找或創建指定名稱的文件夾"""
        # 查詢父文件夾中的指定名稱的文件夾
        file_list = self.drive.ListFile({'q': f"'{parent_id}' in parents and trashed=false and mimeType='application/vnd.google-apps.folder' and title='{folder_name}'"}).GetList()
        
        if file_list:
            # 如果文件夾存在，則返回文件夾ID
            return file_list[0]['id']
        else:
            # 如果文件夾不存在，則創建新的文件夾
            new_folder = self.drive.CreateFile({'title': folder_name, 'mimeType': 'application/vnd.google-apps.folder', 'parents': [{'id': parent_id}]})
            new_folder.Upload()
            return new_folder['id']

    def upload_photo_to_order_folder(self, order_folder_id, photo_id, local_photo_path):
        """將照片上傳至訂單資料夾"""
        file = self.drive.CreateFile({'title': f"{photo_id}.jpg", 'parents': [{'id': order_folder_id}]})
        file.SetContentFile(local_photo_path)
        file.Upload()
        print(f"照片 {photo_id} 已成功上傳至訂單資料夾 {order_folder_id}")

# 使用範例
if __name__ == "__main__":
    from pydrive.auth import GoogleAuth
    from pydrive.drive import GoogleDrive
    from googleapiclient.discovery import build
    from google.oauth2 import service_account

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

    creds = service_account.Credentials.from_service_account_file('my-project-test-key.json')
    service = build('sheets', 'v4', credentials=creds)
    spreadsheet = service.spreadsheets()

    organized_data_dir = '整理數據'
    order_data_csv_id = '1oxLVjlFOv_uj8o-KYqzfSp4pg-Gx6oCw'
    order_data_folder_id = '1frz5x530mxrolXQtRRCct1-ql_sSWOwb'
    price_data_csv_id = '1McU5xcrIPImULLw4HNczkUvOzMDdcE3-'

    order_processor = DriveOrderProcessor(drive, spreadsheet, order_data_csv_id, organized_data_dir, order_data_folder_id, price_data_csv_id)
    order_processor.process_ok_orders()

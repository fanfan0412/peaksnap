# -*- coding: utf-8 -*-
import csv
import os
import shutil
from datetime import datetime

class OrderProcessor:
    def __init__(self, organized_data_dir, order_data_dir):
        self.organized_data_dir = organized_data_dir
        self.order_data_dir = order_data_dir
        self.order_data_path = 'order_data.csv'
        
        # 若 CSV 檔案不存在，建立新檔案
        if not os.path.exists(self.order_data_path):
            with open(self.order_data_path, 'w', newline='', encoding='utf-8') as csvfile:
                writer = csv.writer(csvfile)
                writer.writerow(["order_id", "order_date", "buyer_account", "buyer_email", "download_url", "photo_date", 
                                 "location", "photographer", "photo_id", "price", "total_price"])

    def generate_order_id(self):
        """生成唯一訂單號"""
        # 取得當前時間
        now = datetime.now()
        date_str = now.strftime('%y%m%d')  # yyMMdd格式
        seconds = now.hour * 3600 + now.minute * 60 + now.second  # 當天已過的秒數
        second_str = str(seconds).zfill(5)  # 秒數固定5位數，不足補0        

        # 組合生成訂單號
        order_id = f"{date_str}{second_str}"
        return order_id

    def process_order(self, order_date, buyer_account, buyer_email, photo_ids):
        """處理訂單，建立訂單資料夾，保存照片，並記錄訂單資訊"""
        total_price = 0
        order_id = self.generate_order_id()
        
        # 創建訂單資料夾
        order_folder = f"{self.order_data_dir}/{order_id}"
        os.makedirs(order_folder, exist_ok=True)

        # 讀取照片資料庫以獲取照片的詳細資訊
        from photo_database import PhotoDatabase
        photo_db = PhotoDatabase()

        # 訂單資料處理
        order_records = []
        for photo_id in photo_ids:
            photo_info = photo_db.find_photo_by_id(photo_id)
            if photo_info:
                price = int(photo_info[8])  # 獲取價格
                total_price += price
                order_records.append([
                    order_id, order_date, buyer_account, buyer_email, "", 
                    photo_info[2], photo_info[3], photo_info[4], photo_id, price, total_price
                ])
                
                # 複製照片到訂單資料夾
                original_photo_path = f"{self.organized_data_dir}/{photo_info[2]}/{photo_info[3]}/{photo_id}.jpg"
                print(original_photo_path)
                if os.path.exists(original_photo_path):
                    shutil.copy(original_photo_path, order_folder)

        # 將訂單記錄寫入 CSV 檔案
        with open(self.order_data_path, 'a', newline='', encoding='utf-8') as csvfile:
            writer = csv.writer(csvfile)
            writer.writerows(order_records)

        return order_id, total_price


if __name__ == "__main__":
    order_data_dir = 'C:\\Users\\User\\OneDrive\\桌面\\project\\訂單數據'
    organized_data_dir = 'C:\\Users\\User\\OneDrive\\桌面\\project\\整理數據'
    order = OrderProcessor(organized_data_dir, order_data_dir)
    order.process_order('2024.10.20', 'test', 'test@gmail.com', ['17293585394617287','17293585394798876'])

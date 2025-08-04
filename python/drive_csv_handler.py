import os
import pandas as pd
from googleapiclient.http import MediaIoBaseDownload, MediaFileUpload

class DriveCSVBase:
    def __init__(self, drive, csv_id, local_dir='database', file_name=None):
        self.drive = drive
        self.csv_id = csv_id
        os.makedirs(local_dir, exist_ok=True)
        self.df = pd.DataFrame()
        
        # 如果沒有提供 file_name，就使用 ID 作為檔案名
        self.file_name = file_name if file_name else f'{csv_id}.csv'
        self.file_path = os.path.join(local_dir, self.file_name)
        self.load_csv_data()

    def download_csv(self):
        """從雲端下載 CSV 檔案"""
        # 使用 google-api-python-client 下載檔案（這裡示範簡單寫法，可根據實際需求調整）
        request = self.drive.files().get_media(fileId=self.csv_id)
        with open(self.file_path, 'wb') as f:
            downloader = MediaIoBaseDownload(f, request)
            done = False
            while done is False:
                status, done = downloader.next_chunk()
        self.df = pd.read_csv(self.file_path, dtype=str)
        
    def load_csv_data(self):
        """加載 CSV 資料"""
        if not os.path.exists(self.file_path):
            self.download_csv()
        else:
            self.df = pd.read_csv(self.file_path, dtype=str)

    def upload_csv(self):
        """將 CSV 上傳到雲端 (使用 google-api-python-client)"""
        self.df.to_csv(self.file_path, index=False)
        media = MediaFileUpload(self.file_path, mimetype='text/csv')
        updated_file = self.drive.files().update(
            fileId=self.csv_id,
            media_body=media
        ).execute()
        print(f"資料已上傳至雲端 ({self.file_name})")

    def upsert_record(self, query_dict, record):
        """新增或更新一條記錄"""
        query = self.df[list(query_dict)].eq(pd.Series(query_dict)).all(axis=1)
        if query.any():
            # 更新存在的記錄
            update_index = self.df[query].index[0]
            for key, value in record.items():
                self.df.at[update_index, key] = value
            print(f"記錄已更新 ({self.file_name})")
        else:
            # 新增新的記錄
            new_row = pd.DataFrame([record])
            self.df = pd.concat([self.df, new_row], ignore_index=True)
            print(f"記錄已新增 ({self.file_name})")
        
        # 無論新增還是更新，皆需上傳 CSV
        self.upload_csv()

    def delete_record(self, query_dict):
        """刪除符合條件的記錄"""
        query = self.df[list(query_dict)].eq(pd.Series(query_dict)).all(axis=1)
        self.df = self.df[~query]
        self.upload_csv()
        print(f"記錄已刪除並上傳 ({self.file_name})")

    def find_records(self, query_dict):
        """查找符合條件的記錄"""
        query = self.df[list(query_dict)].eq(pd.Series(query_dict)).all(axis=1)
        return self.df[query].to_dict(orient='records')

class DrivePhotoDatabase(DriveCSVBase):
    def __init__(self, drive, csv_id, local_dir='database', file_name='photo_data.csv'):
        super().__init__(drive, csv_id, local_dir, file_name)
        self.new_records_count = 0

    def load_organized_photos(self, date):
        """根據日期加載已整理的相片列表"""
        filtered_df = self.df[self.df['date'] == date]
        name = set(filtered_df['original_name'])
        photo_id = set(filtered_df['photo_id'])
        return {'name': name, 'photo_id': photo_id}


class DriveFolderDatabase(DriveCSVBase):
    def __init__(self, drive, csv_id, local_dir='database', file_name='folder_data.csv'):
        super().__init__(drive, csv_id, local_dir, file_name)

    def get_folder_ids(self, date, location):
        """根據日期和地點獲取 organized_id 和 processed_id"""
        query_dict = {'date': date, 'location': location}
        result = self.find_records(query_dict)
        if result:
            return result[0].get('organized_id'), result[0].get('processed_id')
        return None, None

    def update_folder_ids(self, date, location, organized_id=None, processed_id=None):
        """更新或新增日期和地點對應的 organized_id 和 processed_id"""
        query_dict = {'date': date, 'location': location}
        record = self.find_records(query_dict)
        
        if record:
            # 如果記錄存在，更新指定的欄位
            record = record[0]
            if organized_id:
                record['organized_id'] = organized_id
            if processed_id:
                record['processed_id'] = processed_id
        else:
            # 如果記錄不存在，新增一條記錄
            record = {
                'date': date,
                'location': location,
                'organized_id': organized_id if organized_id else '',
                'processed_id': processed_id if processed_id else ''
            }
        self.upsert_record(query_dict, record)

    def increment_photo_num(self, date, location):
        """增加指定日期和地點的 photo_num"""
        record = self.find_records({'date': date, 'location': location})
        if record:
            record = record[0]
            photo_num = record.get('photo_num', 0)
            try:
                photo_num = int(photo_num)
            except ValueError:
                photo_num = 0
            record['photo_num'] = photo_num + 1
        else:
            # 如果沒有找到記錄，初始化一個新記錄
            record = {'date': date, 'location': location, 'organized_id': None, 'processed_id': None, 'photo_num': 1}
        self.upsert_record({'date': date, 'location': location}, record)
        
class DrivePhotographerDatabase(DriveCSVBase):
    def __init__(self, drive, csv_id, local_dir='database', file_name='photographer_data.csv'):
        super().__init__(drive, csv_id, local_dir, file_name)

    def update_photographer_data(self, date, photographer, update_type):
        """
        更新指定日期和攝影師的數據
        :param date: 日期 (YYYY.MM.DD)
        :param photographer: 攝影師名稱
        :param update_type: 更新類型 (uploads, sales, buyer)
        """
        # 確保攝影師列存在
        columns = self.df.columns
        if f"{photographer}_uploads" not in columns:
            # 如果攝影師相關列不存在，新增攝影師的 uploads, sales, buyer 列並初始化
            self.df[f"{photographer}_uploads"] = 0
            self.df[f"{photographer}_sales"] = 0
            self.df[f"{photographer}_buyer"] = 0
    
        # 查找指定日期的行
        if date not in self.df['date'].values:
            # 如果日期不存在，新增一行並初始化所有攝影師相關列
            new_row = {'date': date}
            for column in columns:
                if column != 'date':
                    new_row[column] = 0
            new_row[f"{photographer}_uploads"] = 1 if update_type == 'uploads' else 0
            new_row[f"{photographer}_sales"] = 1 if update_type == 'sales' else 0
            new_row[f"{photographer}_buyer"] = 1 if update_type == 'buyer' else 0
            self.df = pd.concat([self.df, pd.DataFrame([new_row])], ignore_index=True)
        else:
            # 如果日期存在，更新指定攝影師的數據
            row_index = self.df[self.df['date'] == date].index[0]
            # 確保相應列為數字類型
            self.df[f"{photographer}_uploads"] = pd.to_numeric(self.df[f"{photographer}_uploads"], errors='coerce').fillna(0)
            self.df[f"{photographer}_sales"] = pd.to_numeric(self.df[f"{photographer}_sales"], errors='coerce').fillna(0)
            self.df[f"{photographer}_buyer"] = pd.to_numeric(self.df[f"{photographer}_buyer"], errors='coerce').fillna(0)
            
            if update_type == 'uploads':
                self.df.at[row_index, f"{photographer}_uploads"] += 1
            elif update_type == 'sales':
                self.df.at[row_index, f"{photographer}_sales"] += 1
            elif update_type == 'buyer':
                self.df.at[row_index, f"{photographer}_buyer"] += 1
    
        # 上傳更新後的 CSV
        self.upload_csv()


    def get_photographer_data(self, date, photographer):
        """
        獲取指定日期和攝影師的數據
        :param date: 日期 (YYYY.MM.DD)
        :param photographer: 攝影師名稱
        :return: 包含 uploads, sales, buyer 的字典
        """
        if date in self.df['date'].values:
            row = self.df[self.df['date'] == date].iloc[0]
            return {
                'uploads': row.get(f"{photographer}_uploads", 0),
                'sales': row.get(f"{photographer}_sales", 0),
                'buyer': row.get(f"{photographer}_buyer", 0)
            }
        else:
            return {'uploads': 0, 'sales': 0, 'buyer': 0}



# 使用範例
if __name__ == "__main__":
    from pydrive.auth import GoogleAuth
    from pydrive.drive import GoogleDrive

    # Google 驗證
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

    # 初始化 DrivePhotoDatabase 和 DriveFolderDatabase
    photo_data_csv_id = 'photo_data_csv_id_here'
    folder_data_csv_id = 'folder_data_csv_id_here'
    
    photo_db = DrivePhotoDatabase(drive, photo_data_csv_id)
    folder_db = DriveFolderDatabase(drive, folder_data_csv_id)

    # 使用範例
    new_photo_record = {
        'photo_id': '12345',
        'original_name': 'photo.jpg',
        'date': '2024-11-09',
        'location': 'Mountain',
        'photographer': 'John Doe',
        'price': '100'
    }
    photo_db.upsert_record({'photo_id': '12345'}, new_photo_record)

    folder_db.increment_photo_num('2024-11-09', organized_count_delta=1)

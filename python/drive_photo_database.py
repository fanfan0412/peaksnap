import pandas as pd
import os

class DrivePhotoDatabase:
    def __init__(self, drive, csv_id='1xgB_2EU0xP9MNOSeFVVD2DA7m_12H-yq'):
        self.drive = drive
        self.csv_id = csv_id
        os.makedirs('database', exist_ok=True)
        self.file_path = 'database/photo_data.csv'
        self.load_photo_data()
        
    def download_photo_data(self):
        file_to_download = self.drive.CreateFile({'id': self.csv_id})
        file_to_download.GetContentFile(self.file_path)
        self.df = pd.read_csv(self.file_path, dtype={'photo_id': str, 'helmet_color': str, 'jacket_color': str, 'pants_color': str, 'processed_id': str})

    def load_photo_data(self):
        if not os.path.exists(self.file_path):
            file_to_download = self.drive.CreateFile({'id': self.csv_id})
            file_to_download.GetContentFile(self.file_path)
        self.df = pd.read_csv(self.file_path, dtype={'photo_id': str, 'helmet_color': str, 'jacket_color': str, 'pants_color': str, 'processed_id': str})

    def upload_photo_data(self):
        self.df.to_csv(self.file_path, index=False)
        file = self.drive.CreateFile({'id': self.csv_id})
        file.SetContentFile(self.file_path)
        file.Upload()
    
    def load_organized_photos(self, date):
        filtered_df = self.df[self.df['date'] == date]
        name = set(filtered_df['original_name'])
        photo_id = set(filtered_df['photo_id'])
        return {'name': name, 'photo_id': photo_id}

    def add_photo(self, photo_info):
        new_row = pd.DataFrame([photo_info])
        self.df = pd.concat([self.df, new_row], ignore_index=True)
        self.upload_photo_data()
        print('新增資料已上傳')
        
    def update_photo_data(self, update_data):
        update_id = update_data['photo_id']
        #根據 id 更新資料
        for key, value in update_data.items():
            if key != 'photo_id':  # 確保不更新 id 欄
                self.df.loc[self.df['photo_id'] == update_id, key] = value        
        #取得更新後的行，轉換為字典（排除 id 欄）
        updated_row = self.df.loc[self.df['photo_id'] == update_id].iloc[0].to_dict()
        updated_row.pop('photo_id')  # 移除 id 欄
        self.upload_photo_data()
        print('更新資料已上傳')

    def find_photo(self, query_dict):
        query = self.df[list(query_dict)].eq(pd.Series(query_dict)).all(axis=1)
        result = self.df.loc[query]
        result_list = result.to_dict(orient='records')
        return result_list

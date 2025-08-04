import os
import pandas as pd

class DriveFolderDatabase:
    def __init__(self, drive, csv_id='1Yi0_JM28R_LQQd81pBNb9eZIb_SFzcAw'):
        self.drive = drive
        self.csv_id = csv_id
        os.makedirs('database', exist_ok=True)
        self.file_path = 'database/folder_data.csv'
        self.load_folder_data()

    def download_folder_data(self):
        file_to_download = self.drive.CreateFile({'id': self.csv_id})
        file_to_download.GetContentFile(self.file_path)
        self.df = pd.read_csv(self.file_path, dtype={'photo_id': str})

    def load_folder_data(self):
        if not os.path.exists(self.file_path):
            file_to_download = self.drive.CreateFile({'id': self.csv_id})
            file_to_download.GetContentFile(self.file_path)
        self.df = pd.read_csv(self.file_path, dtype={'photo_id': str})
        
    def upload_folder_data(self):
        self.df.to_csv(self.file_path, index=False)
        file = self.drive.CreateFile({'id': self.csv_id})
        file.SetContentFile(self.file_path)
        file.Upload()
    
    def update_folder_data(self, date, organized_count_delta=0, processed_count_delta=0):
        if date in self.df['date'].values:
            # 更新已有日期的 organized_count 和 processed_count 欄位
            self.df.loc[self.df['date'] == date, 'organized_count'] += organized_count_delta
            self.df.loc[self.df['date'] == date, 'processed_count'] += processed_count_delta
        else:
            # 若日期不存在，則新增一列並設置初始值
            new_row = {'date': date, 'organized_count': organized_count_delta, 'processed_count': processed_count_delta}
            self.df = pd.concat([self.df, pd.DataFrame([new_row])], ignore_index=True)
        
        self.upload_folder_data()

    def query_folder_data(self, date):
        if date in self.df['date'].values:
        # 返回日期對應的列內容，以字典形式
            row = self.df.loc[self.df['date'] == date].iloc[0].to_dict()
            return row
        else:
            return None



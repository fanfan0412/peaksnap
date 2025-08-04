# folder_cache.py
import sqlite3
import json

DB_FILE = 'folder_cache.db'

def init_folder_cache_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS folders (
            folder_id TEXT PRIMARY KEY,
            name TEXT,
            parent_ids TEXT  -- 儲存 JSON 字串 (直接父資料夾 ID 列表)
        )
    ''')
    conn.commit()
    conn.close()

def get_folder_from_cache(folder_id):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('SELECT folder_id, name, parent_ids FROM folders WHERE folder_id = ?', (folder_id,))
    row = c.fetchone()
    conn.close()
    if row:
        return {
            'id': row[0],
            'name': row[1],
            'parents': json.loads(row[2]) if row[2] else []
        }
    return None

def store_folder_in_cache(folder_info):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    parent_ids_json = json.dumps(folder_info.get('parents', []))
    c.execute('''
        INSERT OR REPLACE INTO folders (folder_id, name, parent_ids)
        VALUES (?, ?, ?)
    ''', (folder_info['id'], folder_info.get('name'), parent_ids_json))
    conn.commit()
    conn.close()

def fetch_folder_info(folder_id, service):
    """
    使用 Drive API 取得單筆資料夾資訊，回傳包含 id, name, parents 的字典。
    """
    try:
        folder = service.files().get(
            fileId=folder_id,
            fields="id, name, parents, mimeType"
        ).execute()
        if folder.get('mimeType') == 'application/vnd.google-apps.folder':
            return folder
        else:
            return None
    except Exception as e:
        print(f"Error fetching folder {folder_id}: {e}")
        return None

def get_folder_info_recursive(folder_id, service):
    """
    取得指定資料夾的資訊：
      - 若已在快取中，直接回傳；
      - 若不在，則使用 API 取得，並遞迴取得其直接父資料夾（如果有）；
      - 最後存入快取並回傳。
    """
    folder_info = get_folder_from_cache(folder_id)
    if folder_info:
        return folder_info

    folder_info = fetch_folder_info(folder_id, service)
    if not folder_info:
        return None

    parents = folder_info.get('parents', [])
    resolved_parents = []
    for pid in parents:
        parent_info = get_folder_from_cache(pid)
        if not parent_info:
            parent_info = fetch_folder_info(pid, service)
            if parent_info:
                parent_info = get_folder_info_recursive(pid, service)
        if parent_info:
            resolved_parents.append(parent_info['id'])
    folder_info['parents'] = resolved_parents

    store_folder_in_cache(folder_info)
    return folder_info

def get_full_parent_chain_ids(file_id, service):
    """
    遞迴查詢 file_id 的完整父資料夾鏈結，回傳一個列表，
    包含從 immediate parent 到最上層（根）的資料夾 ID。
    """
    chain = []
    try:
        file_info = service.files().get(fileId=file_id, fields="id, parents").execute()
        parents = file_info.get('parents', [])
        if not parents:
            return chain
        parent_id = parents[0]
        chain.append(parent_id)
        chain.extend(get_full_parent_chain_ids(parent_id, service))
    except Exception as e:
        print(f"Error fetching parent chain for {file_id}: {e}")
    return chain

def get_full_parent_chain_dict(file_id, service):
    """
    遞迴查詢 file_id 的完整父資料夾鏈結後，
    回傳一個字典，格式如下：
       {'date': <日期資料夾名稱>, 'location': <地點資料夾名稱>, 'photographer': <攝影師資料夾名稱>}
    假設從檔案的 immediate parent 為攝影師，
    immediate parent's parent 為地點，
    immediate parent's parent's parent 為日期；若層級不足則用空字串表示。
    """
    # 取得完整的父資料夾 ID 列表，順序從 immediate parent 開始向上
    chain = get_full_parent_chain_ids(file_id, service)
    # chain[0] 為 immediate parent (攝影師)，chain[1] 為 location，chain[2] 為 date
    keys = ['photographer', 'location', 'date']
    result = {}
    for i, key in enumerate(keys):
        if i < len(chain):
            folder_id = chain[i]
            try:
                folder = service.files().get(fileId=folder_id, fields="name").execute()
                result[key] = folder.get('name', '')
            except Exception as e:
                print(f"Error fetching folder name for {folder_id}: {e}")
                result[key] = ''
        else:
            result[key] = ''
    return result


def update_cache_from_change(change, service):
    """
    當變更事件回傳新建資料夾的變更時，
    更新持久化快取（包含遞迴查詢所有祖先資料夾）。
    """
    if 'file' not in change:
        return
    file_info = change['file']
    if file_info.get('mimeType') != 'application/vnd.google-apps.folder':
        return
    folder_id = file_info['id']
    print(f"Updating cache for new folder: {file_info.get('name')} (ID: {folder_id})")
    full_chain = get_full_parent_chain_dict(folder_id, service)
    print("完整父資料夾鏈結:", full_chain)
    folder_info = get_folder_info_recursive(folder_id, service)
    print("Updated folder info in cache:", folder_info)

def print_folder_cache():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT folder_id, name, parent_ids FROM folders")
    rows = c.fetchall()
    for row in rows:
        folder_id, name, parent_ids = row
        print(f"Folder ID: {folder_id}")
        print(f"Name: {name}")
        print(f"Parents: {json.loads(parent_ids) if parent_ids else []}")
        print("-----------")
    conn.close()
    
# 示範使用
# 假設 service 是你建立好的 Drive API 服務物件
# file_id 為某個檔案的 ID
if __name__ == '__main__':
    from drive_service import get_service_for_change
    # 例如：
    test_file_id = '1DR-35y3aUlAbk3RPmyHtoZ--Ej3yKolv'
    service = get_service_for_change()  # 你需要先建立服務物件
    parent_info = get_full_parent_chain_dict(test_file_id, service)
    print("完整父資料夾資訊:", parent_info)
/**
 * 取得或建立攝影師上傳資料夾
 * @param {string} dateStr  日期字串，格式 "YYYY.MM.DD"
 * @param {string} location 地點名稱，例如 "第一滑雪場"
 * @param {string} photographerPublicName 攝影師公開名稱
 * @param {string} photographerEmail 攝影師的電子郵件
 * @return {Object} 包含 success、folderId、folderUrl 與 message
 */
function getPhotographerUploadFolder(dateStr, location, photographerPublicName, photographerEmail) {
  var SHEET_ID = "1GnqV_naz26uwPIkLXIgJjLJTx5hTE_wn1hqIMl7jKcg";
  var SHEET_NAME = "basic_data";

  // 取得攝影師資料表
  var sheet = SpreadsheetApp.openById(SHEET_ID).getSheetByName(SHEET_NAME);
  if (!sheet) {
    return { success: false, message: "Photographer data table not found." };
  }
  var data = sheet.getDataRange().getValues();
  var rowIndex = null;
  // 假設攝影師資料表欄位順序：
  // A: photographer, B: name, C: email, D: status, E: upload_folder
  // 我們根據 email 來找到對應的攝影師列
  for (var i = 1; i < data.length; i++) {
    if (data[i][2].toString().trim() === photographerEmail.trim()) {
      rowIndex = i + 1; // 試算表行號（第一行為表頭）
      break;
    }
  }
  if (rowIndex === null) {
    return { success: false, message: "No data found for this photographer." };
  }
  
  // 取得 upload_folder 欄位的儲存格（E 欄）
  var cell = sheet.getRange(rowIndex, 5);
  var folderDict = {};
  var currentValue = cell.getValue();
  if (currentValue && typeof currentValue === "string") {
    try {
      folderDict = JSON.parse(currentValue);
    } catch(e) {
      // 若解析失敗則初始化為空物件
      folderDict = {};
    }
  }
  
  var key = dateStr + "_" + location;
  if (folderDict[key]) {
    return { 
      success: true, 
      folderId: folderDict[key], 
      folderUrl: "https://drive.google.com/drive/folders/" + folderDict[key],
      message: "Upload folder already exists." 
    };
  } else {
    // 呼叫下方的函數進行檢查與建立
    var result = createOrGetUploadFolder(dateStr, location, photographerPublicName, photographerEmail);
    if (result.success) {
      // 將新建立的資料夾加入字典，然後更新攝影師資料表中的 upload_folder 欄位
      folderDict[key] = result.folderId;
      cell.setValue(JSON.stringify(folderDict));  // 更新儲存格內容
    }
    return result;
  }
}

/**
 * 檢查主雲端資料夾結構，取得或建立攝影師資料夾
 * @param {string} dateStr 日期字串 "YYYY.MM.DD"
 * @param {string} location 地點名稱
 * @param {string} photographerPublicName 攝影師公開名稱
 * @param {string} photographerEmail 攝影師電子郵件（可用於日誌記錄）
 * @return {Object} 包含 success、folderId、folderUrl 與 message
 */
function createOrGetUploadFolder(dateStr, location, photographerPublicName, photographerEmail) {
  // 主資料夾 ID
  var mainFolderId = "1OwWytWyxRXtr6LLAC0nyuvH6Z0NX7xNd";
  var mainFolder = DriveApp.getFolderById(mainFolderId);
  
  // 1. 取得或建立日期資料夾
  var dateFolders = mainFolder.getFoldersByName(dateStr);
  var dateFolder;
  if (dateFolders.hasNext()) {
    dateFolder = dateFolders.next();
  } else {
    dateFolder = mainFolder.createFolder(dateStr);
  }
  
  // 2. 在日期資料夾中取得或建立地點資料夾
  var locationFolders = dateFolder.getFoldersByName(location);
  var locationFolder;
  if (locationFolders.hasNext()) {
    locationFolder = locationFolders.next();
  } else {
    locationFolder = dateFolder.createFolder(location);
  }
  
  // 3. 在地點資料夾中取得或建立攝影師資料夾
  var photographerFolders = locationFolder.getFoldersByName(photographerPublicName);
  var photographerFolder;
  if (photographerFolders.hasNext()) {
    photographerFolder = photographerFolders.next();
  } else {
    photographerFolder = locationFolder.createFolder(photographerPublicName);
    // 新建立資料夾後，將攝影師的 Gmail 添加為編輯者
    photographerFolder.addEditor(photographerEmail);
  }
  
  var folderId = photographerFolder.getId();
  var folderUrl = "https://drive.google.com/drive/folders/" + folderId;
  
  return { success: true, folderId: folderId, folderUrl: folderUrl, message: "Successfully obtained the upload folder." };
}


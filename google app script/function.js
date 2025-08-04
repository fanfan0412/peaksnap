function listImages(date, location) {
  // 獲取 folder_data.csv 文件 ID
  var folderDataCsvId = '1E0uBlEIGkmEtY9ll4sIQn2zwK2PmKK--';
  var folderDataFile = DriveApp.getFileById(folderDataCsvId);
  var folderDataCsv = Utilities.parseCsv(folderDataFile.getBlob().getDataAsString());

  // 提取欄位索引
  var headers = folderDataCsv[0];
  var dateIndex = headers.indexOf('date');
  var locationIndex = headers.indexOf('location');
  var processedIdIndex = headers.indexOf('processed_id');

  if (dateIndex === -1 || locationIndex === -1 || processedIdIndex === -1) {
    throw new Error("Required fields are missing in folder_data.csv.");
  }

  // 找到目標資料夾的 processed_id
  var processedId = null;
  for (var i = 1; i < folderDataCsv.length; i++) {
    if (folderDataCsv[i][dateIndex] === date && folderDataCsv[i][locationIndex] === location) {
      processedId = folderDataCsv[i][processedIdIndex];
      break;
    }
  }

  // 如果找不到對應的資料夾，返回空結果
  if (!processedId) {
    return { images: [], totalImages: 0 };
  }

  // 定位目標資料夾
  var processedFolder = DriveApp.getFolderById(processedId);
  var files = processedFolder.getFilesByType(MimeType.JPEG);

  // 收集所有文件基本資料
  var fileList = [];
  while (files.hasNext()) {
    var file = files.next();
    fileList.push({
      name: file.getName(),
      driveId: file.getId(), // 僅返回基本信息，前端再請求詳細數據
    });
  }

  return { key: `${date}_${location}`, images: fileList, totalImages: fileList.length };
}

function getPhotoById(photoId) {
  var fileId = '<FILE_ID>'; // photo_data.csv 文件 ID
  var file = DriveApp.getFileById(fileId);
  var csvData = Utilities.parseCsv(file.getBlob().getDataAsString());
  var headers = csvData[0];
  var photoIdIndex = headers.indexOf('photo_id');
  var processedIdIndex = headers.indexOf('processed_id');
  var priceIndex = headers.indexOf('price');

  if (photoIdIndex === -1 || processedIdIndex === -1 || priceIndex === -1) {
    throw new Error("Some required columns are missing in the CSV file.");
  }

  for (var i = 1; i < csvData.length; i++) {
    if (csvData[i][photoIdIndex] === photoId) {
      var processedId = csvData[i][processedIdIndex];
      var price = parseFloat(csvData[i][priceIndex]) || 0;

      // 获取照片的 Blob 和 URL
      var imageFile = DriveApp.getFileById(processedId);
      var blob = imageFile.getBlob();
      var base64String = Utilities.base64Encode(blob.getBytes());
      var dataUrl = "data:image/jpeg;base64," + base64String;

      // 返回照片信息给前端
      return {
        name: imageFile.getName(),
        url: dataUrl,
        driveId: processedId,  // 将 driveId 返回给前端
        original_price: price,
        price: price - 2
      };
    }
  }

  return null; // 如果找不到则返回空
}

/**
 * 根據 photoData 計算銷售價格
 * @param {Object} photoData - 包含照片相關資訊的物件，格式如下：
 *    {
 *      photo_id: "001",
 *      data: "31.95",        // 基本價格，可為字串或數字
 *      photographer: "John Doe", 
 *      location: "NY"
 *    }
 * @returns {number} 計算後的銷售價格，精確到小數點後兩位
 */
function getSalePrice(photoData) {
  // 取得基本價格，假設 data 欄位存放的是基本價格
  var basePrice = parseFloat(photoData.data);
  if (isNaN(basePrice)) {
    throw new Error("無效的基本價格，請確認 photoData.data 內容");
  }

  //可自由新增條件句型

  // 最後，回傳經過四捨五入後的價格（小數點後兩位）
  return Math.round(basePrice -2);
}

function getPricesByPhotoIds(photoIds) {
  var fileId = '<FILE_ID>'; // photo_data.csv 文件 ID
  var file = DriveApp.getFileById(fileId);
  var csvData = Utilities.parseCsv(file.getBlob().getDataAsString());
  var headers = csvData[0];
  var photoIdIndex = headers.indexOf('photo_id');
  var priceIndex = headers.indexOf('price');

  if (photoIdIndex === -1 || priceIndex === -1) {
    throw new Error("Some required columns are missing in the CSV file.");
  }

  var prices = {};
  for (var i = 1; i < csvData.length; i++) {
    var photoId = csvData[i][photoIdIndex];
    if (photoIds.includes(photoId)) {
      prices[photoId] = parseFloat(csvData[i][priceIndex]) || 0;
    }
  }

  return prices;
}

/**
 * 從 folder_data.csv 搜尋指定日期的記錄
 * @param {string} date - 選擇的日期 (格式: YYYY-MM-DD)
 * @returns {Array} 包含該日期的所有記錄 [{date, location, photo_num}]
 */
function getPhotoCountsByDate(date) {
  const fileId = "1E0uBlEIGkmEtY9ll4sIQn2zwK2PmKK--"; // folder_data.csv 的 Drive ID
  const file = DriveApp.getFileById(fileId);
  const csvContent = file.getBlob().getDataAsString();
  const rows = Utilities.parseCsv(csvContent);

  // 將輸入的日期從 YYYY-MM-DD 轉換為 YYYY.MM.DD，並補齊雙數
  const formattedDate = formatDateToCsv(date);

  // 提取標題列
  const header = rows[0];
  const dateIndex = header.indexOf("date");
  const locationIndex = header.indexOf("location");
  const photoNumIndex = header.indexOf("photo_num");

  // 搜尋指定日期的記錄
  const results = rows
    .slice(1) // 忽略標題行
    .filter((row) => row[dateIndex] === formattedDate)
    .map((row) => ({
      date: row[dateIndex],
      location: row[locationIndex],
      photo_num: parseInt(row[photoNumIndex], 10) || 0,
    }));

  return results; // 回傳匹配的記錄
}

/**
 * 從 folder_data.csv 搜尋指定地點的記錄
 * @param {string} location - 選擇的地點
 * @returns {Array} 包含該地點所有日期的記錄 [{date, location, photo_num}]
 */
function getPhotoCountsByLocation(location) {
  const fileId = "1E0uBlEIGkmEtY9ll4sIQn2zwK2PmKK--"; // folder_data.csv 的 Drive ID
  const file = DriveApp.getFileById(fileId);
  const csvContent = file.getBlob().getDataAsString();
  const rows = Utilities.parseCsv(csvContent);

  // 提取標題列
  const header = rows[0];
  const dateIndex = header.indexOf("date");
  const locationIndex = header.indexOf("location");
  const photoNumIndex = header.indexOf("photo_num");

  // 搜尋指定地點的記錄
  const results = rows
    .slice(1) // 忽略標題行
    .filter((row) => row[locationIndex] === location)
    .map((row) => ({
      date: formatDateToFrontend(row[dateIndex]), // 將日期格式化為 YYYY-MM-DD
      location: row[locationIndex],
      photo_num: parseInt(row[photoNumIndex], 10) || 0,
    }));

  return results; // 回傳匹配的記錄
}

function getLocationLastUpdate(location) {
  const fileId = "1E0uBlEIGkmEtY9ll4sIQn2zwK2PmKK--"; // folder_data.csv 的 Drive ID
  const file = DriveApp.getFileById(fileId);
  const csvContent = file.getBlob().getDataAsString();
  const rows = Utilities.parseCsv(csvContent);

  const header = rows[0];
  const locationIndex = header.indexOf("location");
  const dateIndex = header.indexOf("date");

  // 過濾指定地點的所有記錄，並取得最新的日期
  const latestEntry = rows
    .slice(1)
    .filter(row => row[locationIndex] === location)
    .map(row => row[dateIndex])
    .sort((a, b) => new Date(b) - new Date(a))[0];

  return { lastUpdate: latestEntry || "No data available." };
}

var timezone = "America/Los_Angeles";

/**
 * 根據買家名稱查詢其歷史訂單記錄。
 * CSV 檔案中必須包含以下欄位：
 *   - buyer_account：買家名稱
 *   - order_id：訂單編號
 *   - photo_id：照片ID
 *   - price：照片單價
 *   - confirm_date：成單日期
 *   - download_url：訂單下載連結（若有）
 *   - total_price：訂單總價
 *   - quota_used：使用的免費額度
 *   - photo_date：照片日期
 *   - location：照片拍攝地點
 *
 * 回傳格式例如：
 * {
 *   "ORDER001": {
 *      download_url: "https://...",
 *      total_price: 150.00,
 *      confirm_date: "2024-01-15",
 *      quota_used: "1",
 *      details: [
 *         { photo_id: "P001", price: 50, photo_date: "2024-01-10", location: "台北" },
 *         { photo_id: "P002", price: 100, photo_date: "2024-01-10", location: "台中" }
 *      ]
 *   },
 *   "ORDER002": { ... }
 * }
 *
 * @param {string} buyerName 買家名稱
 * @returns {Object} 訂單記錄物件（僅包含符合條件的訂單）
 */
function getHistoryOrdersByBuyer(buyerName) {
  // CSV 檔案的 Drive ID
  var fileId = "<FILE_ID>";
  var file = DriveApp.getFileById(fileId);
  var csvContent = file.getBlob().getDataAsString();
  
  // 解析 CSV (假設 CSV 第一行為標題)
  var rows = Utilities.parseCsv(csvContent);
  if (rows.length < 2) {
    return {}; // 無資料
  }
  
  var header = rows[0];
  
  // 找出各欄位的索引位置
  var buyerIndex = header.indexOf("buyer_account");
  var orderIndex = header.indexOf("order_id");
  var photoIndex = header.indexOf("photo_id");
  var priceIndex = header.indexOf("price");
  var confirmDateIndex = header.indexOf("confirm_date");
  var downloadUrlIndex = header.indexOf("download_url");
  var totalPriceIndex = header.indexOf("total_price");
  var quotaUsedIndex = header.indexOf("quota_used");
  var photoDateIndex = header.indexOf("photo_date");
  var locationIndex = header.indexOf("location");
  var orderDateIndex = header.indexOf("order_date");
  
  // 如果必要的欄位找不到，則拋出錯誤
  if (buyerIndex === -1 || orderIndex === -1 || photoIndex === -1) {
    throw new Error("CSV fields are missing required information: buyer_account, order_id, and photo_id must be included.");
  }
  
  var orders = {};
  
  // 從第二行開始遍歷每一筆記錄
  for (var i = 1; i < rows.length; i++) {
    var row = rows[i];
    // 若買家名稱不符合則略過
    if (row[buyerIndex] !== buyerName) {
      continue;
    }
    
    var orderId = row[orderIndex];
    // 如果該訂單尚未建立，初始化訂單物件
    if (!orders[orderId]) {
      orders[orderId] = {
        download_url: (downloadUrlIndex !== -1 ? row[downloadUrlIndex] : ""),
        total_price: (totalPriceIndex !== -1 ? parseFloat(row[totalPriceIndex]) : 0),
        confirm_date: (confirmDateIndex !== -1 ? row[confirmDateIndex] : ""),
        quota_used: (quotaUsedIndex !== -1 ? row[quotaUsedIndex] : ""),
        order_date: (orderDateIndex !== -1 ? row[orderDateIndex] : ""),
        details: [],
        status: 'Completed'
      };
    }
    
    // 取得照片ID及價格（價格若非數字則視為 0）
    var photoId = row[photoIndex];
    var price = 0;
    if (priceIndex !== -1 && !isNaN(parseFloat(row[priceIndex]))) {
      price = parseFloat(row[priceIndex]);
    }
    
    // 讀取照片日期與地點
    var photoDate = (photoDateIndex !== -1 ? row[photoDateIndex] : "");
    var locationVal = (locationIndex !== -1 ? row[locationIndex] : "");
    
    orders[orderId].details.push({
      photo_id: photoId,
      price: price,
      photo_date: photoDate,
      location: locationVal
    });
  }
  
  return orders;
}

/**
 * 確認訂單，並計算總價（依據免費額度扣除最高價格照片）
 * 同時將 freeQuotaUsed 記錄到訂單表中，狀態與確認日期留空，
 * 並根據使用的免費額度更新用戶表中的 free_quota（扣減相應數量）。
 * 
 * 執行流程：
 * 1. 可回復操作階段：計算總價、建立訂單記錄（訂單表、訂單資料夾）、更新用戶免費額度。
 *    若該階段失敗，則嘗試回滾（刪除訂單行、刪除訂單資料夾、恢復用戶免費額度）。
 * 2. 不可回復操作階段：複製照片到訂單文件夾、最後發送確認郵件。
 *
 * @param {string} buyerAccount - 買家帳號
 * @param {string} buyerEmail - 買家電子郵件
 * @param {Array} photoIds - 照片 ID 列表
 * @param {Array} driveIds - 照片的 Drive URL 列表（或包含文件 ID 的字串）
 * @param {number} freeQuotaUsed - 本次訂單使用的免費額度數量
 * @returns {string} 生成的訂單號
 */
function confirmOrder(buyerAccount, buyerEmail, photoIds, driveIds, freeQuotaUsed) {
  var lock = LockService.getScriptLock();
  lock.waitLock(30000);
  
  // 用於回滾的紀錄變數
  var orderId, lastRow, orderFolder = null;
  var sheet = null;
  var buyerQuotaBefore;

  try {
    // -----------------------
    // 可回復操作階段
    // -----------------------
    var now = new Date();
    var dateStr = Utilities.formatDate(new Date(), timezone, "yyyy-MM-dd HH:mm:ss 'GMT'Z");
    var shortDate = dateStr.substring(2, 4) + dateStr.substring(5, 7) + dateStr.substring(8, 10);

    // 設定基準時間，例如今天的 09:00:06
    var baseline = new Date(now.getFullYear(), now.getMonth(), now.getDate(), 9, 0, 6);

    // 計算從基準時間到現在的秒數差
    var secondsDiff = Math.floor((now - baseline) / 1000);

    // 將秒數補滿 5 位數，不足補 0
    var secondStr = ('00000' + secondsDiff).slice(-5);
    var orderId = shortDate + secondStr;
    
    // 讀取 photo_data.csv 以計算總價
    var photoDataFileId = "<FILE_ID>"; 
    var photoDataFile = DriveApp.getFileById(photoDataFileId);
    var photoDataCsv = photoDataFile.getBlob().getDataAsString();
    var photoData = Utilities.parseCsv(photoDataCsv);
    var photoHeaders = photoData[0];
    var photoIdIndex = photoHeaders.indexOf("photo_id");
    var priceIndex = photoHeaders.indexOf("price");
    if (photoIdIndex === -1 || priceIndex === -1) {
      throw new Error("photo_data.csv is missing required fields: photo_id or price.");
    }
    
    // 根據 photoIds 找出價格
    var prices = [];
    for (var i = 0; i < photoIds.length; i++) {
      var pid = photoIds[i];
      for (var j = 1; j < photoData.length; j++) { // 從第 2 行開始
        if (photoData[j][photoIdIndex].toString().trim() === pid) {
          var price = parseFloat(photoData[j][priceIndex]) - 2 || 0;
          prices.push(price);
          break;
        }
      }
    }
    var totalSum = prices.reduce(function(a, b) { return a + b; }, 0);
    
    // 從高到低排序並計算折扣
    prices.sort(function(a, b) { return b - a; });
    var discount = 0;
    for (var k = 0; k < freeQuotaUsed && k < prices.length; k++) {
      discount += prices[k];
    }
    var finalTotalPrice = totalSum - discount;
    if (finalTotalPrice < 0) finalTotalPrice = 0;
    finalTotalPrice = Math.round(finalTotalPrice * 100) / 100;

    
    // 建立訂單資料夾與訂單表記錄
    var ordersSheetId = '<SHEET_ID>';
    sheet = SpreadsheetApp.openById(ordersSheetId).getSheetByName('Orders');
    lastRow = sheet.getLastRow() + 1;
    
    var orderDataFolderId = '<FOLDER_ID>';
    var orderDataFolder = DriveApp.getFolderById(orderDataFolderId);
    var orderDateStr = Utilities.formatDate(now, timezone, "yyyy.MM.dd");
    var dateFolder = null;
    var folders = orderDataFolder.getFolders();
    while (folders.hasNext()) {
      var folder = folders.next();
      if (folder.getName() === orderDateStr) {
        dateFolder = folder;
        break;
      }
    }
    if (!dateFolder) {
      dateFolder = orderDataFolder.createFolder(orderDateStr);
    }
    // 建立訂單資料夾
    orderFolder = dateFolder.createFolder(orderId);
    var orderFolderId = orderFolder.getId();
    // 新增：將買家 Gmail 加入訂單資料夾，設定為檢視者
    orderFolder.addViewer(buyerEmail);
    
    var photoIdsList = photoIds.map(String).join(', ');
    var orderDate = Utilities.formatDate(new Date(), timezone, "yyyy-MM-dd HH:mm:ss 'GMT'Z");
    
    // 寫入訂單表（表頭：order_id, order_date, buyer_account, buyer_email, download_url, photo_id, total_price, status, confirm_date, quota_used）
    sheet.getRange(lastRow, 1).setValue(orderId);
    sheet.getRange(lastRow, 2).setValue(orderDate);
    sheet.getRange(lastRow, 3).setValue(buyerAccount);
    sheet.getRange(lastRow, 4).setValue(buyerEmail);
    sheet.getRange(lastRow, 5).setValue(orderFolderId);
    sheet.getRange(lastRow, 6).setValue(photoIdsList);
    sheet.getRange(lastRow, 7).setValue(finalTotalPrice);
    sheet.getRange(lastRow, 8).setValue("pending");  // status 
    sheet.getRange(lastRow, 9).setValue("");  // confirm_date 留空
    sheet.getRange(lastRow, 10).setValue(freeQuotaUsed);
    
    // 更新用戶表中買家的免費額度：先讀取原有免費額度，再扣減
    buyerQuotaBefore = getBuyerFreeQuota(buyerEmail);
    updateBuyerFreeQuota(buyerEmail, freeQuotaUsed);
    
    // -----------------------
    // 不可回復的操作階段
    // -----------------------
    // 複製照片到訂單文件夾（若失敗，可透過刪除資料夾回滾）
    driveIds.forEach(function(driveId) {
      var fileIdMatch = driveId.match(/[-\w]{25,}/);
      if (fileIdMatch) {
        var fileId = fileIdMatch[0];
        try {
          var photoFile = DriveApp.getFileById(fileId);
          if (photoFile) {
            photoFile.makeCopy(orderFolder);
          }
        } catch (e) {
          Logger.log('Unable to copy file, File ID: ' + fileId + ',  Error: ' + e.message);
        }
      }
    });
    
    var emailSubject = 'Order Confirmation - Order Number:' + orderId;
    var emailBody = `
    Hello, ${buyerAccount}：

    Thank you for placing an order on our platform! Here are your order details:

    Order Number: ${orderId}
    Order Time: ${orderDate}
    Total Price: ${finalTotalPrice} USD
    Free Quota Used: ${freeQuotaUsed} images
    Photo ID: ${photoIdsList}

    Please scan the QR code attached to this email to complete your payment.
    After payment, please visit the order list page and enter your payment ID.
    For more details, please refer to the attached images.

    You can access your order folder through the following link: 
    https://drive.google.com/drive/folders/${orderFolderId}

    Please note that your order folder currently contains the photos you ordered.
    Once your payment is completed, the full-resolution photos will be added to this folder.

    If you have any questions, feel free to contact us at any time.

    Thanks!
    `;

    var qrCodeAttachment = DriveApp.getFileById("1RPj2q9_iQJYlA_WhwEVYIiVnDA-UberM").getBlob();
    var additionalAttachment1 = DriveApp.getFileById("1uXXDnkmiqCMJKNtLmaLAXCqdwGj_C9LI").getBlob();
    var additionalAttachment2 = DriveApp.getFileById("1619rG6olf1MyCH5w31WYWCKF0qJpEOq_").getBlob();

    MailApp.sendEmail({
      to: buyerEmail,
      subject: emailSubject,
      body: emailBody,
      attachments: [qrCodeAttachment, additionalAttachment1, additionalAttachment2]
    });
 
    return orderId;
    
  } catch (e) {
    Logger.log('生成订单号时出错: ' + e.message);
    // 回滾操作：刪除訂單文件夾、刪除訂單表行、恢復用戶免費額度
    if (orderFolder) {
      try {
        orderFolder.setTrashed(true);
      } catch (err) {
        Logger.log("无法删除订单文件夹: " + err.message);
      }
    }
    if (sheet && lastRow) {
      try {
        sheet.deleteRow(lastRow);
      } catch (err) {
        Logger.log("无法删除订单表行: " + err.message);
      }
    }
    if (buyerQuotaBefore !== undefined) {
      try {
        setBuyerFreeQuota(buyerEmail, buyerQuotaBefore);
      } catch (err) {
        Logger.log("无法恢复买家免费额度: " + err.message);
      }
    }
    throw new Error('生成订单号失败，请稍后再试。');
  } finally {
    lock.releaseLock();
  }
}


/**
 * 根據買家電子郵件從 Users 表中讀取目前的免費額度
 * @param {string} buyerEmail - 買家電子郵件
 * @returns {number} 目前的免費額度
 */
function getBuyerFreeQuota(buyerEmail) {
  var userSheetId = "<SHEET_ID>";
  var sheet = SpreadsheetApp.openById(userSheetId).getSheetByName("Users");
  var data = sheet.getDataRange().getValues();
  for (var i = 1; i < data.length; i++) {
    if (data[i][1].toString().trim() === buyerEmail.trim()) {
      return parseFloat(data[i][8]) || 0;
    }
  }
  return 0;
}

/**
 * 更新用戶表中買家的免費額度（free_quota）扣除 quotaUsed。
 * @param {string} buyerEmail - 買家電子郵件
 * @param {number} quotaUsed - 本次訂單使用的免費額度數量
 */
function updateBuyerFreeQuota(buyerEmail, quotaUsed) {
  var userSheetId = "<SHEET_ID>";
  var sheet = SpreadsheetApp.openById(userSheetId).getSheetByName("Users");
  var data = sheet.getDataRange().getValues();
  for (var i = 1; i < data.length; i++) {
    var email = data[i][1].toString().trim();
    if (email === buyerEmail.trim()) {
      var currentQuota = parseFloat(data[i][8]) || 0;
      var newQuota = currentQuota - quotaUsed;
      if (newQuota < 0) {
        newQuota = 0;
      }
      sheet.getRange(i + 1, 9).setValue(newQuota);
      break;
    }
  }
}

/**
 * 用於在回滾時恢復用戶表中買家的免費額度
 * @param {string} buyerEmail - 買家電子郵件
 * @param {number} quota - 要恢復的免費額度
 */
function setBuyerFreeQuota(buyerEmail, quota) {
  var userSheetId = "<SHEET_ID>";
  var sheet = SpreadsheetApp.openById(userSheetId).getSheetByName("Users");
  var data = sheet.getDataRange().getValues();
  for (var i = 1; i < data.length; i++) {
    if (data[i][1].toString().trim() === buyerEmail.trim()) {
      sheet.getRange(i + 1, 9).setValue(quota);
      break;
    }
  }
}

/**
 * 根據買家名稱搜尋訂單表中狀態為 "pending" 的訂單，
 * 並以 order history 格式回傳。
 *
 * 回傳格式例如：
 * {
 *   "ORDER001": {
 *      download_url: "https://...",
 *      total_price: 150.00,
 *      confirm_date: "", // pending 訂單 confirm_date 可能為空
 *      quota_used: "1",
 *      details: [
 *         { photo_id: "P001", price: 50 },
 *         { photo_id: "P002", price: 100 }
 *      ]
 *   },
 *   "ORDER002": { ... }
 * }
 *
 * @param {string} buyerName 買家名稱
 * @returns {Object} 訂單記錄物件（僅包含狀態為 pending 的訂單）
 */
function getPendingOrdersByBuyer(buyerName) {
  // 開啟訂單表
  var ordersSheetId = '<SHEET_ID>';
  var sheet = SpreadsheetApp.openById(ordersSheetId).getSheetByName('Orders');
  var data = sheet.getDataRange().getValues();
  
  var orders = {};
  // 預設表頭順序：
  // 0: order_id, 1: order_date, 2: buyer_account, 3: buyer_email, 4: download_url,
  // 5: photo_id, 6: total_price, 7: status, 8: confirm_date, 9: quota_used, 10: payment_id
  
  // 載入 photo_data.csv 並建立 photoInfoMap 物件，包含 price、photo_date 與 location
  var photoDataFileId = "<FILE_ID>";
  var photoDataFile = DriveApp.getFileById(photoDataFileId);
  var photoDataCsv = photoDataFile.getBlob().getDataAsString();
  var photoData = Utilities.parseCsv(photoDataCsv);
  var photoHeaders = photoData[0];
  var photoIdIndex = photoHeaders.indexOf("photo_id");
  var priceIndex = photoHeaders.indexOf("price");
  var photoDateIndex = photoHeaders.indexOf("date");
  var locationIndex = photoHeaders.indexOf("location");
  
  var photoInfoMap = {};
  for (var i = 1; i < photoData.length; i++) {
    var pid = photoData[i][photoIdIndex] ? photoData[i][photoIdIndex].toString().trim() : "";
    if (pid) {
      photoInfoMap[pid] = {
        price: parseFloat(photoData[i][priceIndex]) || 0,
        photo_date: photoData[i][photoDateIndex] ? photoData[i][photoDateIndex].toString().trim() : "",
        location: photoData[i][locationIndex] ? photoData[i][locationIndex].toString().trim() : ""
      };
    }
  }
  
  // 從第二行開始遍歷訂單表
  for (var i = 1; i < data.length; i++) {
    var row = data[i];
    var orderBuyer = row[2] ? row[2].toString().trim() : "";
    var status = row[7] ? row[7].toString().trim().toLowerCase() : "";
    if (orderBuyer === buyerName.trim() && status === "pending") {
      var orderId = row[0] ? row[0].toString().trim() : "";
      var download_url = row[4] ? row[4].toString().trim() : "";
      var total_price = row[6] ? parseFloat(row[6]) : 0;
      var confirm_date = row[1] ? row[1].toString().trim() : "";
      var quota_used = row[9] ? row[9].toString().trim() : "0";
      var payment_id = row[10] ? row[10].toString().trim() : "";
      
      // 解析照片ID，假設以逗號分隔
      var details = [];
      if (row[5]) {
        var photoIdsStr = row[5].toString();
        var photoIdsArr = photoIdsStr.split(",").map(function(pid){ return pid.trim(); });
        photoIdsArr.forEach(function(pid) {
          var info = photoInfoMap[pid] || {};
          details.push({
            photo_id: pid,
            price: info.price || 0,
            photo_date: info.photo_date || "",
            location: info.location || ""
          });
        });
      }
      
      orders[orderId] = {
        download_url: "https://drive.google.com/drive/folders/" + download_url,
        total_price: total_price,
        order_date: confirm_date,
        quota_used: quota_used,
        details: details,
        payment_id: payment_id
      };
    }
  }
  
  return orders;
}

function getCancelledOrdersByBuyer(buyerName) {
  // 開啟訂單表
  var ordersSheetId = '<SHEET_ID>';
  var sheet = SpreadsheetApp.openById(ordersSheetId).getSheetByName('Orders');
  var data = sheet.getDataRange().getValues();
  
  var orders = {};
  // 假設表頭順序：
  // 0: order_id, 1: order_date, 2: buyer_account, 3: buyer_email, 4: download_url,
  // 5: photo_id, 6: total_price, 7: status, 8: confirm_date, 9: quota_used, 10: payment_id
  
  // 載入 photo_data.csv 並建立 photoInfoMap，包含 price、photo_date 與 location
  var photoDataFileId = "<FILE_ID>";
  var photoDataFile = DriveApp.getFileById(photoDataFileId);
  var photoDataCsv = photoDataFile.getBlob().getDataAsString();
  var photoData = Utilities.parseCsv(photoDataCsv);
  var photoHeaders = photoData[0];
  var photoIdIndex = photoHeaders.indexOf("photo_id");
  var priceIndex = photoHeaders.indexOf("price");
  var photoDateIndex = photoHeaders.indexOf("photo_date");
  var locationIndex = photoHeaders.indexOf("location");
  
  var photoInfoMap = {};
  for (var i = 1; i < photoData.length; i++) {
    var pid = photoData[i][photoIdIndex] ? photoData[i][photoIdIndex].toString().trim() : "";
    if (pid) {
      photoInfoMap[pid] = {
        price: parseFloat(photoData[i][priceIndex]) || 0,
        photo_date: photoData[i][photoDateIndex] ? photoData[i][photoDateIndex].toString().trim() : "",
        location: photoData[i][locationIndex] ? photoData[i][locationIndex].toString().trim() : ""
      };
    }
  }
  
  // 從第二行開始遍歷訂單表
  for (var i = 1; i < data.length; i++) {
    var row = data[i];
    var orderBuyer = row[2] ? row[2].toString().trim() : "";
    var status = row[7] ? row[7].toString().trim().toLowerCase() : "";
    if (orderBuyer === buyerName.trim() && status === "cancel") {
      var orderId = row[0] ? row[0].toString().trim() : "";
      var download_url = row[4] ? row[4].toString().trim() : "";
      var total_price = row[6] ? parseFloat(row[6]) : 0;
      var orderDate = row[1] ? row[1].toString().trim() : "";  // 可視需求使用 order_date
      var quota_used = row[9] ? row[9].toString().trim() : "0";
      
      // 解析照片 ID，假設以逗號分隔
      var details = [];
      if (row[5]) {
        var photoIdsStr = row[5].toString();
        var photoIdsArr = photoIdsStr.split(",").map(function(pid){ return pid.trim(); });
        photoIdsArr.forEach(function(pid) {
          var info = photoInfoMap[pid] || {};
          details.push({
            photo_id: pid,
            price: info.price || 0,
            photo_date: info.photo_date || "",
            location: info.location || ""
          });
        });
      }
      
      orders[orderId] = {
        download_url: "https://drive.google.com/drive/folders/" + download_url,
        total_price: total_price,
        order_date: orderDate,
        quota_used: quota_used,
        details: details,
        status: 'cancel'
      };
    }
  }
  
  return orders;
}


/**
 * 根據訂單號與付款ID更新訂單表中的付款ID欄位。
 * 先確認是否已有相同的付款ID存在，若有則取消更新並回傳錯誤訊息。
 * 若該訂單狀態不是 pending，則不允許更新，並回傳訂單狀態訊息（例如 "completed" 或 "cancel"）。
 *
 * 訂單表表頭順序：
 * order_id | order_date | buyer_account | buyer_email | download_url | photo_id | total_price | status | confirm_date | quota_used | payment_id
 *
 * @param {string} orderId - 訂單號碼
 * @param {string} paymentId - 付款ID
 * @returns {Object} 回傳結果 { success: Boolean, message: String }
 */
function updatePaymentId(orderId, paymentId) {
  // 訂單表的 Drive ID 與工作表名稱
  var ordersSheetId = '<SHEET_ID>';
  var sheet = SpreadsheetApp.openById(ordersSheetId).getSheetByName('Orders');
  var dataRange = sheet.getDataRange();
  var data = dataRange.getValues();
  
  // 檢查是否有重複的付款ID，假設付款ID存放在第 11 欄 (索引 10)
  for (var i = 1; i < data.length; i++) {
    var existingPaymentId = data[i][10] ? data[i][10].toString().trim() : "";
    if (existingPaymentId === paymentId) {
      return { success: false, message: "Payment ID is duplicate, update failed." };
    }
  }
  
  // 找到訂單號碼所在的行，訂單號碼在第 1 欄 (索引 0)，並檢查狀態
  var targetRow = -1;
  for (var i = 1; i < data.length; i++) {
    var currentOrderId = data[i][0] ? data[i][0].toString().trim() : "";
    if (currentOrderId === orderId) {
      var status = data[i][7] ? data[i][7].toString().trim().toLowerCase() : "";
      if (status !== "pending") {
        if (status === "completed") {
          return { success: false, message: "The order is completed and cannot be updated with a new payment ID." };
        } else if (status === "cancel") {
          return { success: false, message: "The order has been canceled and the payment ID cannot be updated." };
        } else {
          return { success: false, message: "The order status is '" + status + "', and the payment ID cannot be updated." };
        }
      }
      targetRow = i + 1; // getRange 的行號從1開始
      break;
    }
  }
  
  if (targetRow === -1) {
    return { success: false, message: "No matching order number found." };
  }
  
  // 更新該行的付款ID（第 11 欄）
  sheet.getRange(targetRow, 11).setValue(paymentId);
  
  return { success: true, message: "Payment ID updated successfully." };
}
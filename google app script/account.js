const SHEET_ID = "<SHEET_ID>"; 
const SHEET_NAME = "Users"; // 
const Photographer_sheet_id = "<SHEET_ID>";

function loginUser(userName, userEmail, recaptchaToken) {
  // -------------------------------
  // 1. 驗證 reCAPTCHA
  // -------------------------------
  var secretKey = "<reCAPTCHA_secret_key>"; //reCAPTCHA secret key
  var verificationUrl = "https://www.google.com/recaptcha/api/siteverify";
  var payload = {
    secret: secretKey,
    response: recaptchaToken
  };
  var options = {
    method: "post",
    payload: payload
  };
  
  try {
    var response = UrlFetchApp.fetch(verificationUrl, options);
    var recaptchaResult = JSON.parse(response.getContentText());
    if (!recaptchaResult.success) {
      return { success: false, message: "CAPTCHA verification failed" };
    }
  } catch (e) {
    return { success: false, message: "reCAPTCHA verification error: " + e.toString() };
  }
  
  // -------------------------------
  // 2. 檢查用戶是否存在於用戶身分表中
  // -------------------------------
  var userSheet = SpreadsheetApp.openById('<SHEET_ID>').getSheets()[0];
  var userData = userSheet.getDataRange().getValues();
  var selectedImages = "";
  var inviteCode = "";
  var userFound = false;
  var userIndex = -1;
  var freeQuota = 0;
  
  // 從第二列開始遍歷（假設第一列為表頭）
  for (var i = 1; i < userData.length; i++) {
    if (userData[i][0].toString().trim() === userName.trim() &&
        userData[i][1].toString().trim() === userEmail.trim()) {
      selectedImages = userData[i][5] ? userData[i][5].toString().trim() : "";
      inviteCode = userData[i][6] ? userData[i][6].toString().trim() : "";
      freeQuota = parseFloat(userData[i][8]) || 0;
      userFound = true;
      userIndex = i; // 記錄該用戶所在的行號
      break;
    }
  }
  
  // -------------------------------
  // 3. 檢查攝影師身分（只讀攝影師身分表）
  // -------------------------------
  var photographerSheet = SpreadsheetApp.openById(Photographer_sheet_id).getSheets()[0];
  var photographerData = photographerSheet.getDataRange().getValues();
  var isPhotographer = false;
  var photographerPublicName = "";
  var photographerUploadFolder = "";
  for (var j = 1; j < photographerData.length; j++) {
    if (photographerData[j][1].toString().trim() === userName.trim() &&
        photographerData[j][2].toString().trim() === userEmail.trim()) {
      isPhotographer = true;
      photographerPublicName = photographerData[j][0].toString().trim();
      photographerUploadFolder = photographerData[j][4];
      break;
    }
  }
  
  // -------------------------------
  // 4. 若用戶在登入表中的攝影師欄位有資料，但攝影師資料表中無對應記錄，
  //    表示該用戶正在申請攝影師，因此設定 isPhotographer 為 "pending"
  // -------------------------------
  var pendingPhotographer = false;
  if (!isPhotographer && userIndex !== -1) {
    // 假設 "photographer" 欄位在第 11 列（索引 10）
    if (userData[userIndex][10] && userData[userIndex][10].toString().trim() !== "") {
      pendingPhotographer = true;
    }
  }
  
  if (!userFound) {
    return { success: false, message: "Login failed. Please check the entered information or register." };
  }
  
  // -------------------------------
  // 4. 取得歷史訂單記錄（新增步驟）
  // -------------------------------
  var historyOrders = getHistoryOrdersByBuyer(userName);
  
  // -------------------------------
  // 5. 回傳結果
  // -------------------------------
  var result = { 
    success: true, 
    message: "Login successful.", 
    userName: userName,
    selectedImages: selectedImages,
    inviteCode: inviteCode, // 加入邀請碼
    freeQuota: Math.floor(freeQuota),
    historyOrders: historyOrders,
  };
  
  if (isPhotographer) {
    result.isPhotographer = true;
    result.photographerPublicName = photographerPublicName;
    result.photographerUploadFolder = photographerUploadFolder;
  } else if (pendingPhotographer) {
    result.isPhotographer = "pending";
  } else {
    result.isPhotographer = false;
  }
  
  return result;
}

/**
 * 處理用戶註冊並發送驗證郵件
 */
function sendVerificationEmail(userName, userEmail) {
  try {
    const sheet = SpreadsheetApp.openById(SHEET_ID).getSheetByName(SHEET_NAME);
    if (!sheet) {
      throw new Error(`No sheet found with the name "${SHEET_NAME}"`);
    }

    // 獲取試算表資料
    const data = sheet.getDataRange().getValues();
    let existingRow = null;

    // 檢查是否已註冊
    const MailisAlreadyRegistered = data.some((row, index) => {
      if (row[1] === userEmail) {
        existingRow = { row, index };
        return true;
      }
      return false;
    });

    // 如果信箱已註冊，檢查是否名稱也匹配，且狀態為 pending
    if (MailisAlreadyRegistered) {
      if (
        existingRow.row[0] === userName && // 名稱匹配
        existingRow.row[3] === "pending" // 狀態為 pending
      ) {
        return { success: false, message: "A confirmation email has been sent. Please check your inbox." };
      }
      return { success: false, message: "This email has already been registered. Please use a different email." };
    }

    const NameisAlreadyRegistered = data.some((row) => row[0] === userName);
    if (NameisAlreadyRegistered) {
      return { success: false, message: "This nickname has already been registered. Please use a different nickname." };
    }

    const token = generateToken(); // 生成唯一驗證 Token
    const baseUrl = ScriptApp.getService().getUrl();
    const verificationLink = `${fixBaseUrl(baseUrl)}?v=verify&token=${token}`;
    const currentTime = new Date(); // 獲取當前時間

    // 將用戶信息保存到試算表，並記錄送出確認信的時間
    sheet.appendRow([userName, userEmail, token, "pending", currentTime]);

    // 發送電子郵件
    GmailApp.sendEmail(
      userEmail,
      "Verify Your Email,",
      "Hello " + userName + ",\n\n" +
      "Please click the following link to complete the verification:\n\n" +
      verificationLink + "\n\n" +
      "Note: This link will expire in 10 minutes.\n\n" +
      "Thank you for registering!",
      { name: "Peaksnap Team" }
    );

    return { success: true, message: "A verification email has been sent to your email address. Please check your inbox.\nNote: This link will expire in 10 minutes." };
  } catch (error) {
    console.error(error.message);
    return { success: false, message: "An issue occurred during the registration process. Please try again later." };
  }
}

/**
 * 清理註冊記錄：刪除狀態為 pending 且超過 10 分鐘未驗證的記錄
 */
function cleanUpPendingRegistrations() {
  // 取得試算表與數據
  const sheet = SpreadsheetApp.openById(SHEET_ID).getSheetByName(SHEET_NAME);
  const dataRange = sheet.getDataRange();
  const data = dataRange.getValues();
  const now = new Date();
  
  // 儲存待刪除的行號（注意：數組索引從 0 開始，但試算表行號從 1 開始，且第一行為表頭）
  let rowsToDelete = [];
  
  // 從第二行開始檢查（i = 1）
  for (let i = 1; i < data.length; i++) {
    const status = data[i][3].toString().trim();  // 驗證狀態所在欄位（第四欄）
    const regTime = data[i][4];  // 註冊時間所在欄位（第五欄），通常儲存為 Date 物件
    if (status === "pending" && regTime instanceof Date) {
      // 計算時間差（分鐘）
      const diffMinutes = (now - regTime) / (1000 * 60);
      if (diffMinutes > 10) {
        // 記錄需要刪除的行號（i+1 為試算表中的行號）
        rowsToDelete.push(i + 1);
      }
    }
  }
  
  // 從底部往上刪除，避免刪除後行號變動
  for (let j = rowsToDelete.length - 1; j >= 0; j--) {
    sheet.deleteRow(rowsToDelete[j]);
  }
}

function updateUserCart(username,selectedImagesData) {
  // 假設你已經知道當前用戶（例如依據 userEmail 或其他唯一識別）
  // 以下僅為範例：
  const sheet = SpreadsheetApp.openById(SHEET_ID).getSheetByName(SHEET_NAME);
  const data = sheet.getDataRange().getValues();
  
  for (let i = 1; i < data.length; i++) {
    if (data[i][0].toString().trim() === username.trim()) {
      // 假設 cart 欄位在第6欄（請根據實際情況調整）
      sheet.getRange(i + 1, 6).setValue(selectedImagesData);
      break;
    }
  }
}

/**
 * 統一處理用戶（含攝影師）註冊，驗證 reCAPTCHA 與電子郵件格式，
 * 檢查用戶是否已存在，並根據是否提供攝影師公開名稱來決定註冊類型。
 * 新增功能：生成唯一邀請碼（invite_code）、記錄邀請來源（invited_by），
 * 以及設定免費額度（free_quota = 1）。
 *
 * @param {string} userName               用戶名稱
 * @param {string} userEmail              用戶電子郵件
 * @param {string} recaptchaToken         reCAPTCHA 驗證令牌
 * @param {string} [photographerPublicName] 攝影師公開活動名稱（選填）
 * @param {string} [resume]               攝影師自傳（選填）
 * @param {string} [invitedBy]            他人提供的邀請碼（選填）
 * @return {Object}                       回傳 {success: Boolean, message: String}
 */
function registerUserWithRecaptchaUnified(userName, userEmail, recaptchaToken, photographerPublicName, resume, invitedBy) {
  // -------------------------------
  // 1. 驗證 reCAPTCHA
  // -------------------------------
  var secretKey = "<reCAPTCHA_secret_key>"; // 請替換為你的 reCAPTCHA secret key
  var verificationUrl = "https://www.google.com/recaptcha/api/siteverify";
  var payload = {
    secret: secretKey,
    response: recaptchaToken
  };
  var options = {
    method: "post",
    payload: payload
  };
  try {
    var response = UrlFetchApp.fetch(verificationUrl, options);
    var recaptchaResult = JSON.parse(response.getContentText());
    if (!recaptchaResult.success) {
      return { success: false, message: "CAPTCHA verification failed" };
    }
  } catch (e) {
    return { success: false, message: "reCAPTCHA verification error: " + e.toString() };
  }
  
  // -------------------------------
  // 2. 檢查電子郵件格式
  // -------------------------------
  var emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
  if (!emailRegex.test(userEmail.trim())) {
    return { success: false, message: "Please enter a valid email format." };
  }
  
  // -------------------------------
  // 3. 檢查用戶是否已存在於用戶資料表中
  // -------------------------------
  var sheet = SpreadsheetApp.openById(SHEET_ID).getSheetByName(SHEET_NAME);
  var data = sheet.getDataRange().getValues();
  // 從第二列開始遍歷（假設第一列為表頭）
  for (var i = 1; i < data.length; i++) {
    var existingName = data[i][0].toString().trim();
    var existingEmail = data[i][1].toString().trim();
    var existingStatus = data[i][3].toString().trim();  // 第四欄為狀態 ("pending" 或 "verified")
    
    if (existingName === userName.trim()) {
      if (existingStatus === "pending") {
        return { success: false, message: "This username is currently being registered. It is expected to be released in 10-20 minutes." };
      } else {
        return { success: false, message: "This username has already been registered. Please use a different name." };
      }
    }
    if (existingEmail === userEmail.trim()) {
      if (existingStatus === "pending") {
        return { success: false, message: "This email is currently being registered. It is expected to be released in 10-20 minutes." };
      } else {
        return { success: false, message: "This email has already been registered." };
      }
    }
  }
  
  // -------------------------------
  // 4. 如果傳入攝影師公開名稱，進行額外檢查
  // -------------------------------
  if (photographerPublicName && photographerPublicName.trim() !== "") {
    // 假設攝影師資料儲存在另一個試算表中
    var photographerSheet = SpreadsheetApp.openById(Photographer_sheet_id).getSheets()[0];
    var photographerData = photographerSheet.getDataRange().getValues();
    for (var j = 1; j < photographerData.length; j++) {
      var existingPublicName = photographerData[j][0].toString().trim();
      if (existingPublicName === photographerPublicName.trim()) {
        return { success: false, message: "This display name is already in use. Please choose a different display name." };
      }
    }
  }
  
  // -------------------------------
  // 新增：檢查邀請碼是否存在（若提供）
  // -------------------------------
  if (invitedBy && invitedBy.trim() !== "") {
    var validInvite = false;
    // 假設用戶資料表中的第七欄為邀請碼
    for (var k = 1; k < data.length; k++) {
      var existingInviteCode = data[k][6].toString().trim();
      if (existingInviteCode === invitedBy.trim()) {
        validInvite = true;
        break;
      }
    }
    if (!validInvite) {
      return { success: false, message: "Invalid invitation code. Please check the code and try again." };
    }
  }
  
  // -------------------------------
  // 5. 通過所有檢查，生成驗證 Token 與 邀請碼，寫入試算表、發送驗證郵件
  // -------------------------------
  var token = generateToken(); // 生成唯一驗證 Token
  var inviteCode = generateInviteCode(); // 生成唯一邀請碼
  var baseUrl = ScriptApp.getService().getUrl();
  var verificationLink = fixBaseUrl(baseUrl) + "?v=verify&token=" + token;
  var currentTime = new Date();
  // 計算驗證連結的有效截止時間（目前時間 + 10 分鐘）
  var expirationTime = new Date(currentTime.getTime() + 10 * 60 * 1000);
  var formattedExpirationTime = Utilities.formatDate(expirationTime, Session.getScriptTimeZone(), "yyyy-MM-dd HH:mm:ss");
  
  // 預設免費照片額度
  var freeQuota = 1;
  // 預設 cart 與 purchased 欄位（根據需求可調整，例如預設為空 JSON 或空字串）
  var defaultCart = "{}";
  var defaultPurchased = "";
  
  if (photographerPublicName && photographerPublicName.trim() !== "") {
  // 攝影師註冊：寫入試算表的相應欄位
  sheet.appendRow([
    userName.trim(),
    userEmail.trim(),
    token,
    "pending",
    currentTime,
    defaultCart,
    inviteCode,
    invitedBy ? invitedBy.trim() : "",
    freeQuota,
    defaultPurchased,
    photographerPublicName.trim(),
    resume ? resume.trim() : ""
  ]);
  
  // 發送針對攝影師的驗證郵件
  var contractFile = DriveApp.getFileById("<FILE_ID>");
    GmailApp.sendEmail(
      userEmail,
      "Verify Your Email and Photographer Application",
      "Hello " + userName + " (Photographer: " + photographerPublicName + "),\n\n" +
      "Thank you for your application.\n\n" +
      "In order to complete your full application, the following three steps are required:\n\n" +
      "1. To complete your registration as a regular user, please click the verification link below:\n" +
      verificationLink + "\n\n" +
      "2. If you wish to apply as a photographer, please review the attached contract carefully. " +
      "After reading, kindly sign the contract and reply to this email with your signed copy attached.\n\n" +
      "3. Please note that once we receive your reply with the signed contract, your application will be processed and you will receive a response within 3-5 working days.\n\n" +
      "Note: This verification link is valid until " + formattedExpirationTime + ". If you do not verify within 10 minutes, you will need to re-register.\n\n" +
      "Thank you for choosing Peaksnap.\n\n" +
      "Best regards,\n" +
      "Peaksnap Team",
      {
        name: "Peaksnap Team",
        ///attachments: [contractFile]///
      }
    );
    
  } else {
    // 普通用戶註冊：寫入試算表的相應欄位
    sheet.appendRow([
      userName.trim(),
      userEmail.trim(),
      token,
      "pending",
      currentTime,
      defaultCart,
      inviteCode,
      invitedBy ? invitedBy.trim() : "",
      freeQuota,
      defaultPurchased,
      "",  // photographer 為空
      ""   // resume 為空
    ]);
    
    // 發送普通用戶的驗證郵件
    GmailApp.sendEmail(
      userEmail,
      "Verify Your Email,",
      "Hello " + userName + ",\n\n" +
      "Please click the following link to complete the verification:\n\n" +
      verificationLink + "\n\n" +
      "Note: This verification link is valid until " + formattedExpirationTime + ". If you do not verify within 10 minutes, you will need to re-register.\n\n" +
      "Thank you for registering!",
      { name: "Peaksnap Team" }
    );
  }
  
  return { success: true, message: "A verification email has been sent to your inbox. If you don't receive it, please check your spam folder. The email is valid for ten minutes. If you miss the time, please register again." };
}


/**
 * 生成唯一邀請碼
 * 此處假設 generateToken() 可產生足夠唯一的字串，
 * 我們取其前8個字元作為邀請碼。
 *
 * @return {string} inviteCode
 */
function generateInviteCode() {
  var token = generateToken();
  return token.substring(0, 8);
}


/**
 * 驗證用戶點擊驗證鏈接：根據 Token 更新用戶狀態為 verified
 */
function verifyUser(token) {
  var sheet = SpreadsheetApp.openById(SHEET_ID).getSheetByName(SHEET_NAME);
  var rows = sheet.getDataRange().getValues();
  
  for (var i = 1; i < rows.length; i++) {
    if (rows[i][2] === token && rows[i][3] === "pending") {
      sheet.getRange(i + 1, 4).setValue("verified");
      return "Verification successful! Thank you for registering.";
    }
  }
  return "Verification failed. Please check if your verification link is correct.";
}

/**
 * 生成唯一驗證 Token
 */
function generateToken() {
  return Math.random().toString(36).substring(2) + Date.now().toString(36);
}

/**
 * 根據用戶電子郵件獲取該用戶的免費額度（free_quota）。
 *
 * 用戶表表頭：name, email, token, status, time, cart, invite_code, invited_by, free_quota, purchased, photographer, resume
 *
 * @param {string} userEmail 用戶電子郵件
 * @returns {number} 該用戶的免費額度；若未找到則返回 0。
 */
function getUserFreeQuota(userEmail) {
  var sheetId = "<SHEET_ID>";
  var sheet = SpreadsheetApp.openById(sheetId).getSheetByName("Users");
  var data = sheet.getDataRange().getValues();
  
  // 從第二行開始遍歷（假設第一行為表頭）
  for (var i = 1; i < data.length; i++) {
    var email = data[i][1] ? data[i][1].toString().trim() : "";
    if (email === userEmail.trim()) {
      // 取得 free_quota 欄位數值（第 9 欄，索引 8），若非數字則預設為 0
      return parseFloat(data[i][8]) || 0;
    }
  }
  return 0;
}

/**
 * 後端函式：applyForPhotographer
 * @param {string} email - 使用者 email
 * @param {string} name - 攝影師名稱
 * @param {string} intro - 自我介紹
 */
function applyForPhotographer(userName, userEmail, photographerPublicName, intro) {
  var sheet = SpreadsheetApp.openById(SHEET_ID).getSheetByName(SHEET_NAME);
  var data = sheet.getDataRange().getValues(); // 取得所有資料
  for (var i = 1; i < data.length; i++) {
    if (data[i][1] === userEmail) {
      sheet.getRange(i+1, 11).setValue(userName);   // 更新攝影師名稱
      sheet.getRange(i+1, 12).setValue(intro);  // 更新自我介紹
      var contractFile = DriveApp.getFileById("<FILE_ID>");

      GmailApp.sendEmail(
        userEmail,
        "Verify Your Email and Photographer Application",
        "Hello " + userName + " (Photographer: " + photographerPublicName + "),\n\n" +
        "Thank you for your photographer application.\n\n" +
        "Before proceeding, please carefully review the attached contract and confirm your commitment to abide by its terms.\n\n" +
        "If you wish to become a photographer, please sign the contract and reply to this email with your signed copy attached.\n\n" +
        "Please note that once we receive your reply, your application will be processed and you will receive a response within 3-5 working days.\n\n" +
        "Thank you for choosing Peaksnap.\n\n" +
        "Best regards,\n" +
        "Peaksnap Team",
        {
          name: "Peaksnap Team",
          ///attachments: [contractFile]///
        }
      );

      return "Success";
    }
  }
  throw new Error("找不到對應的使用者 Email。");
}

function fixBaseUrl(url) {
  if (!url.includes("/a/")) {
    // 例如：將 "https://script.google.com/" 替換為 "https://script.google.com/a/*/"
    return url.replace("https://script.google.com/", "https://script.google.com/a/*/");
  }
  return url;
}

function checkPhotographerStatus(userName, userEmail) {
  // 假設攝影師資料儲存在 Photographer_sheet_id 指定的試算表中
  var photographerSheet = SpreadsheetApp.openById(Photographer_sheet_id).getSheets()[0];
  var data = photographerSheet.getDataRange().getValues();
  
  // 從第二列開始遍歷（假設第一列為表頭）
  for (var i = 1; i < data.length; i++) {
    var sheetUserName = data[i][1].toString().trim();  // 假設第 2 欄是用戶名稱
    var sheetUserEmail = data[i][2].toString().trim();   // 假設第 3 欄是用戶 email
    if (sheetUserName === userName.trim() && sheetUserEmail === userEmail.trim()) {
      return true;
    }
  }
  return false;
}

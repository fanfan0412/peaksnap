/**
 * 主入口，用於處理 GET 請求並渲染對應頁面
 */
function doGet(e) {
  const page = e.parameter.v || "home";
  const token = e.parameter.token;
  var baseUrl = fixBaseUrl(ScriptApp.getService().getUrl());

  if (page === "verify" && token) {
    const result = verifyUser(token);
    // 假設登入頁面為當前 URL 加上 ?v=login    
    return HtmlService.createHtmlOutput(
      `<h1>${result}</h1>
      <p><a target="_top" href="${baseUrl}?v=login">Click here to login</a></p>`
    ).setTitle("驗證結果");
  }

  const template = HtmlService.createTemplateFromFile(page);
  template.baseUrl = baseUrl;
  template.invitedBy = e.parameter.invitedBy || "";

  // 讀取指定試算表中的 FAQ 與 location 資料
  var ss = SpreadsheetApp.openById("<SHEET_ID>");
  
  // 讀取 FAQ 工作表 (假設第一行為標題: Question, Answer, file, file_name)
  var faqSheet = ss.getSheetByName("FAQ");
  var faqValues = faqSheet.getDataRange().getValues();
  var faqData = [];
  for (var i = 1; i < faqValues.length; i++) {
    var row = faqValues[i];
    // 假設第三、第四欄為用逗號分隔的字串，可轉成陣列
    var files = row[2] ? JSON.parse(row[2]) : [];
    var fileNames = row[3] ? JSON.parse(row[3]) : [];
    faqData.push({
      question: row[0],
      answer: row[1],
      files: files,
      fileNames: fileNames
    });
  }
  template.faqData = faqData;

  // 讀取 location 工作表 (假設第一行為標題: location, photo)
  var locSheet = ss.getSheetByName("location");
  var locValues = locSheet.getDataRange().getValues();
  var locations = {};
  for (var j = 1; j < locValues.length; j++) {
    var locRow = locValues[j];
    var locName = locRow[0];
    var locPhoto = locRow[1];
    locations[locName] = locPhoto;
  }
  template.location = locations;

  // 讀取 carousel 資料 (假設第一列為標題，兩欄分別為 picture_name 與 url)
  var carouselSheet = ss.getSheetByName("carousel");
  var carouselValues = carouselSheet.getDataRange().getValues();
  var carouselData = [];
  for (var k = 1; k < carouselValues.length; k++) {
    var row = carouselValues[k];
    if (row[1]){
      carouselData.push({
        picture_name: row[0],
        url: row[1]
      });
    }
  }
  template.carouselData = carouselData;

  return template
    .evaluate()
    .setTitle("Peaksnap")
    .addMetaTag("viewport", "width=device-width, initial-scale=1");
}

/**
 * 動態生成導航欄
 * @param {string} activePage 當前頁面
 * @param {string} baseUrl 網站的基礎 URL
 * @param {string} userName 用戶名稱（若已登入則顯示名稱）
 * @return {string} HTML 字符串
 */
function getNavbar(activePage, baseUrl, userName) {
  const pages = [
    { name: "home", label: "Home" },
    { name: "selection", label: "Selection" },
    { name: userName ? "logout" : "login", label: userName ? `Logout (${userName})` : "Login" },
  ];

  return `
    <nav class="navbar">
      <div class="logo-container">
        <img src="https://theprojectbucket.s3.ap-southeast-2.amazonaws.com/Peaksnap%E5%AE%9A%E7%A8%BF-02-%E5%8E%BB%E8%83%8C.png" alt="公司圖標" class="logo">
        <span class="company-name">Peaksnap</span>
      </div>
      <div class="nav-buttons">
        ${pages
          .map(
            (page) => `
          <a class="nav-button ${activePage === page.name ? "active" : ""}" href="${baseUrl}?v=${page.name}">
            ${page.label}
          </a>
        `
          )
          .join("")}
      </div>
    </nav>`;
}

function fixBaseUrl(url) {
  if (!url.includes("/a/")) {
    // 例如：將 "https://script.google.com/" 替換為 "https://script.google.com/a/*/"
    return url.replace("https://script.google.com/", "https://script.google.com/a/*/");
  }
  return url;
}


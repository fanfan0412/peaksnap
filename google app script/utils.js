/**
 * 格式化日期為 YYYY.MM.DD 並補齊雙數
 * @param {string} date - 原始日期 (格式: YYYY-MM-DD)
 * @returns {string} 格式化後的日期 (格式: YYYY.MM.DD)
 */
function formatDateToCsv(date) {
  const [year, month, day] = date.split("-");
  const formattedMonth = month.padStart(2, "0"); // 補齊月份為雙數
  const formattedDay = day.padStart(2, "0"); // 補齊日期為雙數
  return `${year}.${formattedMonth}.${formattedDay}`;
}

/**
 * 將日期從 YYYY.MM.DD 格式轉換為 YYYY-MM-DD
 * @param {string} date - 後端的日期 (格式: YYYY.MM.DD)
 * @returns {string} 前端格式化的日期 (格式: YYYY-MM-DD)
 */
function formatDateToFrontend(date) {
  return date.replace(/\./g, "-"); // 將 "." 替換為 "-"
}

/**
 * 獲取腳本基礎 URL
 * @param {string} queryString (可選) 附加的查詢參數
 * @return {string} 完整的 URL
 */
function getScriptURL(queryString = "") {
  let url = ScriptApp.getService().getUrl();
  return queryString ? `${url}?${queryString}` : url;
}

// 引入共用 HTML 組件
function include(filename) {
  return HtmlService.createHtmlOutputFromFile(filename).getContent();
}

// 測試用函數：獲取應用的基礎 URL
function getAppBaseUrl() {
  return ScriptApp.getService().getUrl();
}

function testOpenById() {
  var ss = SpreadsheetApp.openById("<SHEET_ID>");
  Logger.log(ss.getName());
}
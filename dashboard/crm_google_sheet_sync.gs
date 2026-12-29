/**
 * MYB MEDIA - CẦU NỐI TỰ ĐỘNG CẬP NHẬT GOOGLE SHEET QUẢN TRỊ KHÁCH HÀNG & TIẾN ĐỘ 21:00 HÀNG NGÀY
 * File đích: https://docs.google.com/spreadsheets/d/1Y2F4XggyDguITOQ2wZO1bshwzIO76Lt1HWdVri8Esy0/edit
 * Hướng dẫn (30 giây):
 * 1. Trên file Google Sheet, bấm Tiện ích mở rộng (Extensions) -> Apps Script.
 * 2. Dán toàn bộ đoạn mã này vào Code.gs và bấm Lưu (Ctrl+S).
 * 3. Bấm Triển khai (Deploy) -> Triển khai mới (New deployment) -> Loại: Ứng dụng web (Web app)
 *    - Thực thi dưới dạng: Tôi (Me)
 *    - Ai có quyền truy cập: Bất kỳ ai (Anyone)
 * 4. Copy URL Web App (https://script.google.com/macros/s/.../exec) gửi vào nhóm Zalo cho Mỹ Linh.
 */

function doGet(e) {
  return ContentService.createTextOutput(JSON.stringify({ ok: true, service: "MYB_CRM_GSHEET_SYNC" }))
    .setMimeType(ContentService.MimeType.JSON);
}

function doPost(e) {
  try {
    var payload = JSON.parse(e.postData.contents);
    var ss = SpreadsheetApp.getActiveSpreadsheet();

    // Nếu gửi danh sách nhiều tab (full sync 4 tab)
    if (payload.tabs && Array.isArray(payload.tabs)) {
      for (var i = 0; i < payload.tabs.length; i++) {
        var t = payload.tabs[i];
        var sheet = ss.getSheetByName(t.name);
        if (!sheet) {
          sheet = ss.insertSheet(t.name);
        }
        if (t.clear !== false) {
          sheet.clearContents();
        }
        if (t.rows && t.rows.length > 0) {
          sheet.getRange(1, 1, t.rows.length, t.rows[0].length).setValues(t.rows);
          sheet.getRange(1, 1, 1, t.rows[0].length)
            .setFontWeight("bold")
            .setBackground("#1e3a8a")
            .setFontColor("#ffffff");
        }
      }
      return ContentService.createTextOutput(JSON.stringify({ ok: true, mode: "tabs_updated", count: payload.tabs.length }))
        .setMimeType(ContentService.MimeType.JSON);
    }

    // Nếu thêm 1 dòng nhật ký tiến độ hàng ngày (append daily log)
    var tabName = payload.tab || "2. Tiến Độ Hàng Ngày (21h)";
    var targetSheet = ss.getSheetByName(tabName) || ss.insertSheet(tabName);
    if (payload.row && Array.isArray(payload.row)) {
      targetSheet.appendRow(payload.row);
    }
    return ContentService.createTextOutput(JSON.stringify({ ok: true, mode: "row_appended", tab: tabName }))
      .setMimeType(ContentService.MimeType.JSON);
  } catch (err) {
    return ContentService.createTextOutput(JSON.stringify({ ok: false, error: String(err) }))
      .setMimeType(ContentService.MimeType.JSON);
  }
}

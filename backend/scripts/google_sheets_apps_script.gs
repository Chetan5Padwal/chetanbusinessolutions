/**
 * Chetan Business Solutions — Auto-Updatable Customer Enquiries Webhook
 *
 * Setup (takes ~60 seconds):
 * 1. Open your Google Sheet:
 *    https://docs.google.com/spreadsheets/d/1qUGk1CIEZeIlIULBeOaRhPRzB1ydbmzYz2gOpVF9Wi0/edit
 * 2. Click: Extensions -> Apps Script
 * 3. Delete any default code and paste this entire script.
 * 4. Replace WEBHOOK_SECRET below with the exact same secret you set for
 *    GOOGLE_SHEETS_WEBHOOK_SECRET in backend/.env.
 * 5. Click: Deploy -> New deployment -> Select type: Web app
 *      - Execute as: Me
 *      - Who has access: Anyone
 * 6. Authorize once and copy the generated Web App URL (ends with /exec)
 *    into GOOGLE_SHEETS_WEBHOOK_URL in backend/.env.
 */

const SHEET_NAME = 'Enquiries';
const WEBHOOK_SECRET = 'REPLACE_WITH_YOUR_SECRET';

function doPost(e) {
  try {
    const body = JSON.parse((e && e.postData && e.postData.contents) || '{}');

    if (WEBHOOK_SECRET && WEBHOOK_SECRET !== 'REPLACE_WITH_YOUR_SECRET') {
      if (body.secret !== WEBHOOK_SECRET) {
        return jsonResponse({ ok: false, error: 'Unauthorized webhook secret' });
      }
    }

    const ss = SpreadsheetApp.getActiveSpreadsheet();
    const sheet = ss.getSheetByName(SHEET_NAME) || ss.getSheets()[0];

    sheet.appendRow([
      body.reference_id || '',
      body.received_at_ist || new Date().toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' }),
      body.source || 'Website',
      body.name || '',
      body.business_name || '-',
      body.contact || '',
      body.message || '',
      body.email_alert || 'Not Configured',
      body.lead_status || 'New',
      body.notes || '',
    ]);

    return jsonResponse({ ok: true, row: sheet.getLastRow() });
  } catch (err) {
    return jsonResponse({ ok: false, error: String(err) });
  }
}

function doGet() {
  return jsonResponse({ ok: true, service: 'Chetan Business Solutions Enquiries Webhook' });
}

function jsonResponse(payload) {
  return ContentService.createTextOutput(JSON.stringify(payload)).setMimeType(
    ContentService.MimeType.JSON
  );
}

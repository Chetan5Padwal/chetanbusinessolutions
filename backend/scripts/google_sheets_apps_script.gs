/**
 * Chetan Business Solutions — Auto-Updatable Customer Enquiries Webhook
 *
 * Columns (Enquiries tab, A–M):
 *   A: Reference ID
 *   B: Received At (IST)
 *   C: Source
 *   D: Name
 *   E: Business Name
 *   F: Mobile No
 *   G: Email
 *   H: Message
 *   I: Email Alert
 *   J: WhatsApp Greeting   (Sent (Auto) / Pending (1-Click) / Sent (Manual) / Not Applicable)
 *   K: Quick WhatsApp Reply (Clickable "Send Greeting ↗" link that opens WhatsApp Business)
 *   L: Lead Status
 *   M: Follow-Up Notes
 *
 * After editing this script in Extensions -> Apps Script:
 *   Save -> Deploy -> Manage deployments -> Edit (pencil) -> Version: New version -> Deploy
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

    const quickReplyCell = body.whatsapp_reply_url
      ? '=HYPERLINK("' + String(body.whatsapp_reply_url).replace(/"/g, '%22') + '", "Send Greeting ↗")'
      : '';

    sheet.appendRow([
      body.reference_id || '',
      body.received_at_ist || new Date().toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' }),
      body.source || 'Website',
      body.name || '',
      body.business_name || '-',
      body.mobile || body.contact || '',
      body.email || '',
      body.message || '',
      body.email_alert || 'Not Configured',
      body.whatsapp_greeting || 'Not Applicable',
      quickReplyCell,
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

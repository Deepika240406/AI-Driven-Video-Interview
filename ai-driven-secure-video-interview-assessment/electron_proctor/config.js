module.exports = {
  BACKEND_API_BASE: 'http://127.0.0.1:8000/api/v1',
  FRONTEND_URL: 'http://localhost:5173',

  FORBIDDEN_PROCESSES: [
    'anydesk.exe',
    'teamviewer.exe',
    'ultraviewer.exe',
    'zoom.exe',
    'obs64.exe',
    'obs32.exe',
    'screenrec.exe',
    'camtasia.exe',
    'bandicam.exe',
    'parsecd.exe',
    'discord.exe',
    'telegram.exe',
    'whatsapp.exe',
    'parakeet.exe',
    'chrome.exe',
    'msedge.exe',
    'firefox.exe',
    'brave.exe'
  ],

  FORBIDDEN_WINDOW_KEYWORDS: [
    'chatgpt',
    'gemini',
    'perplexity',
    'claude',
    'copilot',
    'google',
    'youtube',
    'stackoverflow',
    'github',
    'parakeet',
    'anydesk',
    'teamviewer',
    'ultraviewer',
    'remote',
    'screen sharing',
    'whatsapp',
    'telegram',
    'discord'
  ],

  CHECK_INTERVAL_MS: 3000
};
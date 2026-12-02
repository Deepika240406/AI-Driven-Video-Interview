const { app, BrowserWindow, ipcMain, screen, dialog } = require('electron');
const axios = require('axios');
const activeWin = require('active-win');
const psList = require('ps-list');
const si = require('systeminformation');

const {
  BACKEND_API_BASE,
  FRONTEND_URL,
  FORBIDDEN_PROCESSES,
  FORBIDDEN_WINDOW_KEYWORDS,
  CHECK_INTERVAL_MS
} = require('./config');

let mainWindow;
let monitorTimer = null;
let session = {
  active: false,
  interviewId: null,
  accessToken: null,
  lastViolations: {}
};

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1400,
    height: 900,
    fullscreen: true,
    kiosk: false,
    alwaysOnTop: false,
    autoHideMenuBar: true,
    webPreferences: {
      preload: __dirname + '/preload.js',
      nodeIntegration: false,
      contextIsolation: true,
      webSecurity: true
    }
  });

  mainWindow.loadURL(`${FRONTEND_URL}/login`);

  mainWindow.on('blur', () => {
    if (session.active) {
      sendViolation('window_blur', {
        message: 'Candidate moved focus away from secure interview window'
      });
    }
  });

  mainWindow.on('leave-full-screen', () => {
    if (session.active) {
      sendViolation('fullscreen_exit', {
        message: 'Candidate exited fullscreen mode'
      });

      setTimeout(() => {
        mainWindow.setFullScreen(true);
      }, 800);
    }
  });

  mainWindow.webContents.on('will-navigate', (event, url) => {
    if (session.active && !url.startsWith(FRONTEND_URL)) {
      event.preventDefault();
      sendViolation('external_navigation', {
        url
      });
      mainWindow.loadURL(`${FRONTEND_URL}/interview/${session.interviewId}`);
    }
  });

  mainWindow.webContents.setWindowOpenHandler(({ url }) => {
    if (session.active) {
      sendViolation('new_window_attempt', {
        url
      });
      return { action: 'deny' };
    }

    return { action: 'deny' };
  });
}

function nowSeconds() {
  return Date.now() / 1000;
}

function shouldThrottle(key, seconds = 10) {
  const now = Date.now();

  if (!session.lastViolations[key]) {
    session.lastViolations[key] = now;
    return false;
  }

  if (now - session.lastViolations[key] > seconds * 1000) {
    session.lastViolations[key] = now;
    return false;
  }

  return true;
}

async function sendViolation(type, metadata = {}, penaltyHint = 1) {
  if (!session.active || !session.interviewId || !session.accessToken) {
    return;
  }

  if (shouldThrottle(type, 8)) {
    return;
  }

  try {
    await axios.post(
      `${BACKEND_API_BASE}/misuse/interviews/${session.interviewId}/observations?background=false`,
      {
        event_type: 'browser_security',
        category: 'desktop_proctor',
        timestamp_seconds: nowSeconds(),
        duration_seconds: 1,
        measurement_value: penaltyHint,
        confidence_score: 1,
        screenshot_path: null,
        metadata: {
          violation: type,
          source: 'electron_desktop_proctor',
          ...metadata
        }
      },
      {
        headers: {
          Authorization: `Bearer ${session.accessToken}`
        }
      }
    );
  } catch (error) {
    console.error('Failed to send violation:', error.message);
  }
}

async function checkProcesses() {
  const processes = await psList();

  const forbidden = processes.filter((proc) =>
    FORBIDDEN_PROCESSES.includes(proc.name.toLowerCase())
  );

  for (const proc of forbidden) {
    await sendViolation('forbidden_process', {
      process_name: proc.name,
      pid: proc.pid
    }, 5);
  }
}

async function checkActiveWindow() {
  const active = await activeWin();

  if (!active) return;

  const title = `${active.title || ''}`.toLowerCase();
  const owner = `${active.owner?.name || ''}`.toLowerCase();

  const fullText = `${title} ${owner}`;

  const found = FORBIDDEN_WINDOW_KEYWORDS.find((word) =>
    fullText.includes(word.toLowerCase())
  );

  if (found) {
    await sendViolation('forbidden_active_window', {
      keyword: found,
      window_title: active.title,
      app_name: active.owner?.name
    }, 4);
  }

  if (session.active && mainWindow && !mainWindow.isFocused()) {
    await sendViolation('interview_window_not_focused', {
      active_window: active.title,
      active_app: active.owner?.name
    }, 2);
  }
}

async function checkDisplays() {
  const displays = screen.getAllDisplays();

  if (displays.length > 1) {
    await sendViolation('multiple_displays_detected', {
      display_count: displays.length
    }, 3);
  }
}

async function checkScreenSharingIndicators() {
  try {
    const graphics = await si.graphics();

    const displays = graphics.displays || [];

    if (displays.length > 1) {
      await sendViolation('multiple_displays_detected', {
        display_count: displays.length
      }, 3);
    }
  } catch {
    // ignore
  }
}

async function monitorLoop() {
  if (!session.active) return;

  try {
    await checkProcesses();
    await checkActiveWindow();
    await checkDisplays();
    await checkScreenSharingIndicators();
  } catch (error) {
    console.error('Monitor loop error:', error.message);
  }
}

function startMonitoring() {
  if (monitorTimer) {
    clearInterval(monitorTimer);
  }

  monitorTimer = setInterval(monitorLoop, CHECK_INTERVAL_MS);
}

function stopMonitoring() {
  if (monitorTimer) {
    clearInterval(monitorTimer);
    monitorTimer = null;
  }
}

ipcMain.on('START_SESSION', (event, data) => {
  session.active = true;
  session.interviewId = data.interviewId;
  session.accessToken = data.accessToken;
  session.lastViolations = {};

  startMonitoring();

  if (mainWindow) {
    mainWindow.setFullScreen(true);
  }
});

ipcMain.on('STOP_SESSION', () => {
  session.active = false;
  session.interviewId = null;
  session.accessToken = null;
  session.lastViolations = {};

  stopMonitoring();
});

ipcMain.handle('GET_STATUS', () => {
  return session;
});

app.whenReady().then(() => {
  createWindow();
});

app.on('window-all-closed', () => {
  stopMonitoring();

  if (process.platform !== 'darwin') {
    app.quit();
  }
});
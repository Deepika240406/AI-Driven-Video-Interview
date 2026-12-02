const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('secureInterview', {
  startSession: (data) => ipcRenderer.send('START_SESSION', data),
  stopSession: () => ipcRenderer.send('STOP_SESSION'),
  getStatus: () => ipcRenderer.invoke('GET_STATUS')
});
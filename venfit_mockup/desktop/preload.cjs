// 웹 앱이 데스크톱 기능을 쓰는 통로(window.venfit). 브라우저에서 열면 없음
const { contextBridge, ipcRenderer } = require('electron')

contextBridge.exposeInMainWorld('venfit', {
  notify: (n) => ipcRenderer.send('venfit:notify', n),
  open: (href) => ipcRenderer.send('venfit:open', href),
  hover: (on) => ipcRenderer.send('venfit:hover', on),
  drag: (phase) => ipcRenderer.send('venfit:drag', phase),
  onNotice: (fn) => ipcRenderer.on('venfit:notice', (_, n) => fn(n)),
})
ipcRenderer.on('venfit:go', (_, href) => { location.hash = href })

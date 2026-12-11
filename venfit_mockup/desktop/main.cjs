// 벤핏 데스크톱: 앱 창 + 바탕화면 위 마스코트 오버레이(항상 위, 투명, 테두리 없음)
// 앱 창에서 다른 앱으로 넘어가면 마스코트가 화면 구석에 나오고, 알림을 말풍선으로 띄움. 누르면 앱 창으로 돌아옴
const { app, BrowserWindow, ipcMain, screen } = require('electron')
const path = require('node:path')

const APP_URL = process.env.VENFIT_URL || 'http://localhost:5180'
const BUDDY = { width: 340, height: 260 }
let win
let buddy

function createWindows() {
  const prefs = { preload: path.join(__dirname, 'preload.cjs'), backgroundThrottling: false }
  win = new BrowserWindow({ width: 1440, height: 900, minWidth: 960, minHeight: 640, title: 'Ven:Fit', webPreferences: prefs })
  win.loadURL(`${APP_URL}/#/home`)

  const { workArea } = screen.getPrimaryDisplay()
  buddy = new BrowserWindow({
    ...BUDDY,
    x: workArea.x + workArea.width - BUDDY.width - 12,
    y: workArea.y + workArea.height - BUDDY.height - 12,
    frame: false, transparent: true, hasShadow: false, resizable: false, movable: false,
    skipTaskbar: true, focusable: false, show: false, alwaysOnTop: true,
    webPreferences: prefs,
  })
  buddy.setAlwaysOnTop(true, 'floating')
  buddy.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true })
  buddy.setIgnoreMouseEvents(true, { forward: true }) // 마스코트·말풍선 위에서만 클릭을 받음
  buddy.loadURL(`${APP_URL}/#/buddy`)

  // 앱 창을 보고 있으면 숨기고, 다른 앱으로 가거나 최소화하면 나옴
  const away = () => { if (!buddy.isDestroyed()) buddy.showInactive() }
  const back = () => { if (!buddy.isDestroyed()) buddy.hide() }
  win.on('blur', away)
  win.on('minimize', away)
  win.on('hide', away)
  win.on('focus', back)
  win.on('closed', () => { win = null; app.quit() })
}

ipcMain.on('venfit:notify', (_, n) => buddy?.webContents.send('venfit:notice', n))
ipcMain.on('venfit:hover', (_, on) => buddy?.setIgnoreMouseEvents(!on, { forward: true }))
ipcMain.on('venfit:open', (_, href) => {
  if (!win) return
  if (win.isMinimized()) win.restore()
  win.show()
  win.focus()
  app.focus({ steal: true })
  if (typeof href === 'string' && href.startsWith('#/')) win.webContents.send('venfit:go', href)
})

app.whenReady().then(createWindows)
app.on('window-all-closed', () => app.quit())

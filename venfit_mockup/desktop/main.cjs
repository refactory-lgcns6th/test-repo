// 벤핏 데스크톱: 앱 창 + 바탕화면 위 마스코트 오버레이(항상 위, 투명, 테두리 없음)
// 앱 창에서 다른 앱으로 넘어가면 마스코트가 화면 구석에 나오고, 알림을 말풍선으로 띄움. 누르면 앱 창으로 돌아옴
const { app, BrowserWindow, ipcMain, screen } = require('electron')
const path = require('node:path')
const fs = require('node:fs')

const APP_URL = process.env.VENFIT_URL || 'http://localhost:5180'
const BUDDY = { width: 340, height: 260 }
let win
let buddy
let dragFrom

// 마스코트 자리: 끌어서 옮긴 위치를 기억함. 화면(작업 영역) 밖으로는 못 나감
const posFile = () => path.join(app.getPath('userData'), 'buddy.json')
const clamp = (x, y) => {
  const { workArea: a } = screen.getDisplayNearestPoint({ x: Math.round(x + BUDDY.width / 2), y: Math.round(y + BUDDY.height / 2) })
  return [Math.round(Math.min(Math.max(x, a.x), a.x + a.width - BUDDY.width)), Math.round(Math.min(Math.max(y, a.y), a.y + a.height - BUDDY.height))]
}
function startPos() {
  try { const { x, y } = JSON.parse(fs.readFileSync(posFile(), 'utf8')); return clamp(x, y) } catch {}
  const { workArea: a } = screen.getPrimaryDisplay()
  return [a.x + a.width - BUDDY.width - 12, a.y + a.height - BUDDY.height - 12]
}

function createWindows() {
  const prefs = { preload: path.join(__dirname, 'preload.cjs'), backgroundThrottling: false }
  win = new BrowserWindow({ width: 1440, height: 900, minWidth: 960, minHeight: 640, title: 'Ven:Fit', webPreferences: prefs })
  win.loadURL(`${APP_URL}/#/home`)

  const [x, y] = startPos()
  buddy = new BrowserWindow({
    ...BUDDY, x, y,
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
// 끌기: 이동량은 실제 커서 위치로 계산함(창이 따라 움직여도 좌표가 꼬이지 않게). 화면은 신호만 보냄
ipcMain.on('venfit:drag', (_, phase) => {
  if (!buddy) return
  if (phase === 'start') dragFrom = { win: buddy.getPosition(), cursor: screen.getCursorScreenPoint() }
  else if (phase === 'move' && dragFrom) {
    const c = screen.getCursorScreenPoint()
    buddy.setPosition(...clamp(dragFrom.win[0] + c.x - dragFrom.cursor.x, dragFrom.win[1] + c.y - dragFrom.cursor.y))
  }
  else if (phase === 'end') {
    dragFrom = null
    const [x, y] = buddy.getPosition()
    fs.writeFile(posFile(), JSON.stringify({ x, y }), () => {})
  }
})
ipcMain.on('venfit:open', (_, href) => {
  if (!win) return
  if (win.isMinimized()) win.restore()
  win.show()
  win.focus()
  app.focus({ steal: true })
  if (typeof href === 'string' && href.startsWith('#/')) win.webContents.send('venfit:go', href)
})

// 한 번만 뜸: 다시 실행하면 새로 띄우지 않고 떠 있는 앱 창을 앞으로 가져옴
if (!app.requestSingleInstanceLock()) app.quit()
else {
  app.on('second-instance', () => { if (win) { if (win.isMinimized()) win.restore(); win.show(); win.focus() } })
  app.whenReady().then(createWindows)
}
app.on('window-all-closed', () => app.quit())

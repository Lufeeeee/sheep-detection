import { spawn } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { dirname, join, resolve } from 'node:path'
import { existsSync, writeFileSync } from 'node:fs'

const __filename = fileURLToPath(import.meta.url)
const __dirname = dirname(__filename)
const projectRoot = resolve(__dirname, '..')
const tunnelInfoFile = resolve(projectRoot, 'public', 'tunnel-url.json')

let viteProcess = null
let cloudflaredProcess = null

function writeTunnelInfo(url = '', status = 'idle') {
  const payload = {
    url,
    status,
    updatedAt: new Date().toISOString(),
  }
  writeFileSync(tunnelInfoFile, JSON.stringify(payload, null, 2), 'utf-8')
}

function resolveCloudflaredCommand() {
  if (process.platform !== 'win32') return 'cloudflared'

  const candidates = [
    join(process.env.LOCALAPPDATA || '', 'Microsoft', 'WinGet', 'Links', 'cloudflared.exe'),
    join(process.env.ProgramFiles || '', 'Cloudflare', 'Cloudflared', 'cloudflared.exe'),
    join(process.env['ProgramFiles(x86)'] || '', 'Cloudflare', 'Cloudflared', 'cloudflared.exe'),
    join(process.env.USERPROFILE || '', 'scoop', 'shims', 'cloudflared.exe'),
  ].filter(Boolean)

  const found = candidates.find((p) => existsSync(p))
  return found || 'cloudflared.exe'
}

function startVite() {
  if (process.platform === 'win32') {
    viteProcess = spawn('npm run dev:vite', {
      cwd: projectRoot,
      stdio: 'inherit',
      shell: true,
    })
  } else {
    viteProcess = spawn('npm', ['run', 'dev:vite'], {
      cwd: projectRoot,
      stdio: 'inherit',
    })
  }

  viteProcess.on('error', (err) => {
    console.error(`[vite] 启动失败: ${err.message}`)
    process.exit(1)
  })

  viteProcess.on('exit', (code) => {
    if (code !== 0) process.exit(code ?? 1)
  })
}

function startCloudflared() {
  writeTunnelInfo('', 'starting')

  const cloudflaredCmd = resolveCloudflaredCommand()
  cloudflaredProcess = spawn(cloudflaredCmd, ['tunnel', '--url', 'http://localhost:5173'], {
    cwd: projectRoot,
    shell: process.platform === 'win32',
  })

  const onData = (chunk) => {
    const text = chunk.toString()
    process.stdout.write(`[cloudflared] ${text}`)

    const match = text.match(/https:\/\/[a-z0-9-]+\.trycloudflare\.com/i)
    if (match) {
      writeTunnelInfo(match[0], 'ready')
    }
  }

  cloudflaredProcess.stdout.on('data', onData)
  cloudflaredProcess.stderr.on('data', onData)

  cloudflaredProcess.on('error', (err) => {
    if (err.code === 'ENOENT') {
      console.error('[cloudflared] 未检测到 cloudflared。请先安装，或重启终端后再试。')
      console.error('[cloudflared] 安装命令：winget install --id Cloudflare.cloudflared -e')
      writeTunnelInfo('', 'cloudflared_not_found')
      return
    }
    console.error(`[cloudflared] 启动失败: ${err.message}`)
    writeTunnelInfo('', 'error')
  })

  cloudflaredProcess.on('exit', () => {
    writeTunnelInfo('', 'stopped')
  })
}

function shutdown() {
  writeTunnelInfo('', 'stopped')
  if (cloudflaredProcess && !cloudflaredProcess.killed) cloudflaredProcess.kill()
  if (viteProcess && !viteProcess.killed) viteProcess.kill()
  process.exit(0)
}

process.on('SIGINT', shutdown)
process.on('SIGTERM', shutdown)

startVite()
startCloudflared()

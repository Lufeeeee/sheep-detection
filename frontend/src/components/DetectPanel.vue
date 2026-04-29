<script setup>
import { ref, onBeforeUnmount } from 'vue'
import { detectExpression } from '../api/index.js'

const detectMode = ref('upload')

const uploadedFile = ref(null)
const previewUrl = ref(null)
const fileInputRef = ref(null)
const isDragOver = ref(false)

const isDetecting = ref(false)
const detectResult = ref(null)
const errorMsg = ref('')

const videoRef = ref(null)
const canvasRef = ref(null)
const streamRef = ref(null)
const isCameraRunning = ref(false)
const realtimeTimer = ref(null)
const isFrameRequesting = ref(false)
const realtimeIntervalMs = 600

function switchMode(mode) {
  if (detectMode.value === mode) return
  detectMode.value = mode
  errorMsg.value = ''
  detectResult.value = null
  if (mode === 'upload') stopRealtime()
}

function handleFile(file) {
  if (!file) return
  const allowedTypes = ['image/jpeg', 'image/png', 'image/jpg', 'image/webp']
  if (!allowedTypes.includes(file.type)) {
    errorMsg.value = '请上传 JPG / PNG / WebP 格式的图片'
    return
  }
  if (file.size > 20 * 1024 * 1024) {
    errorMsg.value = '图片大小不能超过 20MB'
    return
  }
  errorMsg.value = ''
  detectResult.value = null
  uploadedFile.value = file
  if (previewUrl.value) URL.revokeObjectURL(previewUrl.value)
  previewUrl.value = URL.createObjectURL(file)
}

function triggerUpload() { fileInputRef.value?.click() }
function onFileChange(e) { handleFile(e.target.files[0]) }
function onDragOver(e) { e.preventDefault(); isDragOver.value = true }
function onDragLeave() { isDragOver.value = false }
function onDrop(e) { e.preventDefault(); isDragOver.value = false; handleFile(e.dataTransfer.files[0]) }

async function startDetect() {
  if (!uploadedFile.value || isDetecting.value) return
  isDetecting.value = true
  detectResult.value = null
  errorMsg.value = ''
  try {
    detectResult.value = await detectExpression(uploadedFile.value)
  } catch (err) {
    errorMsg.value = `检测失败: ${err.message}`
  } finally {
    isDetecting.value = false
  }
}

async function startRealtime() {
  if (isCameraRunning.value) return
  errorMsg.value = ''
  detectResult.value = null
  try {
    const stream = await navigator.mediaDevices.getUserMedia({
      video: {
        facingMode: { ideal: 'environment' },
        width: { ideal: 1280 },
        height: { ideal: 720 },
      },
      audio: false,
    })
    streamRef.value = stream
    if (videoRef.value) {
      videoRef.value.srcObject = stream
      await videoRef.value.play()
    }
    isCameraRunning.value = true
    realtimeTimer.value = setInterval(captureAndDetectFrame, realtimeIntervalMs)
  } catch {
    errorMsg.value = '无法打开摄像头，请检查浏览器权限或使用 HTTPS 环境访问'
    stopRealtime()
  }
}

function stopRealtime() {
  if (realtimeTimer.value) {
    clearInterval(realtimeTimer.value)
    realtimeTimer.value = null
  }
  if (streamRef.value) {
    streamRef.value.getTracks().forEach((track) => track.stop())
    streamRef.value = null
  }
  if (videoRef.value) videoRef.value.srcObject = null
  isCameraRunning.value = false
  isFrameRequesting.value = false
}

async function captureAndDetectFrame() {
  if (!isCameraRunning.value || isFrameRequesting.value || !videoRef.value || !canvasRef.value) return
  if (!videoRef.value.videoWidth || !videoRef.value.videoHeight) return

  isFrameRequesting.value = true
  isDetecting.value = true
  try {
    const canvas = canvasRef.value
    const video = videoRef.value
    const ctx = canvas.getContext('2d')
    canvas.width = 224
    canvas.height = 224
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height)
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/jpeg', 0.75))
    if (!blob) throw new Error('帧采样失败')

    const frameFile = new File([blob], `frame_${Date.now()}.jpg`, { type: 'image/jpeg' })
    detectResult.value = await detectExpression(frameFile)
    errorMsg.value = ''
  } catch (err) {
    errorMsg.value = `实时检测失败: ${err.message}`
  } finally {
    isFrameRequesting.value = false
    isDetecting.value = false
  }
}

function isAbnormal(pred) {
  if (!pred) return false
  const p = pred.toLowerCase()
  return p.includes('pain') || p.includes('aphtha')
}
function isRealModel(result) { return result?.detail?.mode === 'yolov11' }

onBeforeUnmount(() => {
  if (previewUrl.value) URL.revokeObjectURL(previewUrl.value)
  stopRealtime()
})
</script>

<template>
  <div class="flex flex-col h-full">
    <div class="flex items-center gap-3 mb-5">
      <div class="w-9 h-9 rounded-xl bg-green-500/15 flex items-center justify-center">
        <svg class="w-5 h-5 text-green-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0zM2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z"/>
        </svg>
      </div>
      <div>
        <h2 class="text-base font-semibold text-white">图像识别检测</h2>
        <p class="text-xs text-slate-400 mt-0.5">羊面部表情异常智能分析 · YOLOv11</p>
      </div>
    </div>

    <div class="flex gap-2 mb-4">
      <button @click="switchMode('upload')" class="px-4 py-2 rounded-lg text-sm border transition-all" :class="detectMode === 'upload' ? 'bg-emerald-500/15 border-emerald-400/40 text-emerald-300' : 'border-slate-700 text-slate-400 hover:border-slate-600 hover:text-slate-200'">上传识别</button>
      <button @click="switchMode('realtime')" class="px-4 py-2 rounded-lg text-sm border transition-all" :class="detectMode === 'realtime' ? 'bg-blue-500/15 border-blue-400/40 text-blue-300' : 'border-slate-700 text-slate-400 hover:border-slate-600 hover:text-slate-200'">实时识别（摄像头）</button>
    </div>

    <template v-if="detectMode === 'upload'">
      <div class="relative border-2 border-dashed rounded-xl transition-all duration-200 cursor-pointer select-none" :class="isDragOver ? 'border-green-400 bg-green-500/10' : 'border-slate-600 bg-slate-800/40 hover:border-slate-500'" @click="triggerUpload" @dragover="onDragOver" @dragleave="onDragLeave" @drop="onDrop">
        <input ref="fileInputRef" type="file" accept="image/jpeg,image/png,image/webp" class="hidden" @change="onFileChange" />
        <div v-if="!previewUrl" class="py-12 text-center">
          <p class="text-sm text-slate-300 font-medium">点击上传或拖拽图片至此处</p>
          <p class="text-xs text-slate-500 mt-1">支持 JPG、PNG、WebP，最大 20MB</p>
        </div>
        <div v-else class="p-3">
          <img :src="previewUrl" alt="预览图" class="w-full max-h-56 object-contain rounded-lg" />
          <p class="text-xs text-slate-500 text-center mt-2">点击可重新上传</p>
        </div>
      </div>

      <button v-if="previewUrl" @click.stop="startDetect" :disabled="isDetecting" class="mt-4 w-full py-2.5 rounded-xl font-medium text-sm transition-all duration-200 flex items-center justify-center gap-2" :class="isDetecting ? 'bg-slate-700 text-slate-400 cursor-not-allowed' : 'bg-green-500 hover:bg-green-400 text-white shadow-lg shadow-green-500/20'">
        <span>{{ isDetecting ? 'YOLOv11 推理中，请稍候…' : '开始检测' }}</span>
      </button>
    </template>

    <template v-else>
      <div class="rounded-xl border border-slate-700 bg-slate-800/45 p-3">
        <div class="relative rounded-lg overflow-hidden bg-black">
          <video ref="videoRef" playsinline autoplay muted class="w-full max-h-[360px] object-cover"></video>
          <div v-if="isCameraRunning" class="absolute top-2 left-2 px-2 py-1 rounded bg-black/60 text-emerald-300 text-xs">实时识别中</div>
          <div v-if="!isCameraRunning" class="absolute inset-0 flex items-center justify-center text-slate-400 text-sm bg-slate-900/40">点击“开始实时识别”后调用摄像头</div>
        </div>
        <canvas ref="canvasRef" class="hidden"></canvas>
        <div class="mt-3 flex flex-wrap gap-2">
          <button @click="startRealtime" :disabled="isCameraRunning" class="px-4 py-2 rounded-lg text-sm font-medium border transition-all" :class="isCameraRunning ? 'border-slate-700 text-slate-500 cursor-not-allowed' : 'bg-blue-500 hover:bg-blue-400 text-white border-blue-400/30'">开始实时识别</button>
          <button @click="stopRealtime" :disabled="!isCameraRunning" class="px-4 py-2 rounded-lg text-sm font-medium border transition-all" :class="!isCameraRunning ? 'border-slate-700 text-slate-500 cursor-not-allowed' : 'bg-slate-700 hover:bg-slate-600 text-slate-100 border-slate-500/50'">停止</button>
          <span class="text-xs text-slate-500 self-center">识别频率：约 {{ (1000 / realtimeIntervalMs).toFixed(1) }} FPS</span>
        </div>
      </div>
    </template>

    <div v-if="errorMsg" class="mt-3 px-4 py-3 rounded-xl bg-red-500/10 border border-red-500/30">
      <p class="text-sm text-red-400">{{ errorMsg }}</p>
    </div>

    <transition name="fade-slide">
      <div v-if="detectResult" class="mt-4 p-4 rounded-xl border transition-all duration-300" :class="isAbnormal(detectResult.prediction) ? 'bg-red-500/10 border-red-500/40' : 'bg-green-500/10 border-green-500/40'">
        <div class="flex items-center justify-between mb-3">
          <span class="text-sm font-semibold" :class="isAbnormal(detectResult.prediction) ? 'text-red-300' : 'text-green-300'">检测完成</span>
          <span class="text-xs px-2 py-0.5 rounded-full font-medium" :class="isRealModel(detectResult) ? 'bg-blue-500/20 text-blue-300' : 'bg-slate-600/50 text-slate-400'">{{ isRealModel(detectResult) ? 'YOLOv11' : 'Mock' }}</span>
        </div>
        <div class="mb-3">
          <p class="text-xs text-slate-400 mb-1">预测类别</p>
          <p class="text-lg font-bold" :class="isAbnormal(detectResult.prediction) ? 'text-red-300' : 'text-green-300'">{{ detectResult.prediction }}</p>
        </div>
        <div class="mb-3">
          <div class="flex justify-between mb-1">
            <span class="text-xs text-slate-400">置信度</span>
            <span class="text-xs font-semibold text-white">{{ (detectResult.confidence * 100).toFixed(1) }}%</span>
          </div>
          <div class="h-2 bg-slate-700 rounded-full overflow-hidden">
            <div class="h-full rounded-full transition-all duration-300" :class="isAbnormal(detectResult.prediction) ? 'bg-red-400' : 'bg-green-400'" :style="{ width: (detectResult.confidence * 100) + '%' }"/>
          </div>
        </div>
      </div>
    </transition>
  </div>
</template>

<style scoped>
.fade-slide-enter-active { transition: all 0.35s ease-out; }
.fade-slide-enter-from { opacity: 0; transform: translateY(12px); }
</style>

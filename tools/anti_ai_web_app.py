#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
=============================================================================
NOVA AI - ANTI-AI MEDIA CLEANER WEB PORTAL
Cổng Web Khử Nhãn AI Nội Bộ Cho Toàn Thể Nhân Sự Công Ty Nova
=============================================================================

Giao diện Web trực quan kéo thả:
- Kéo thả 1 hoặc hàng loạt ảnh/video cùng lúc.
- Tùy chọn Profile máy ảnh: iPhone 16 Pro, iPhone 15 Pro Max, Sony A7M4.
- Tải về tức thì từng ảnh hoặc trọn bộ file ZIP.
"""

from __future__ import annotations

import io
import os
import sys
import zipfile
from pathlib import Path
from typing import List

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, Response, StreamingResponse
import uvicorn

# Đường dẫn thư mục
TOOLS_DIR = Path(__file__).resolve().parent
ROOT_DIR = TOOLS_DIR.parent
SERVER_DIR = ROOT_DIR / "server"
EXPORTS_DIR = ROOT_DIR / "brains" / "Brain Default" / "exports" / "anti_ai_web"
EXPORTS_DIR.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(SERVER_DIR))
sys.path.insert(0, str(ROOT_DIR))
from server.anti_ai_cleaner import clean_image_anti_ai, CAMERA_PROFILES
from tools.anti_ai_media_cleaner import clean_video_anti_ai

app = FastAPI(title="NOVA Anti-AI Media Cleaner Portal")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

HTML_PAGE = """<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>NOVA Anti-AI Cleaner | Cổng Khử Nhãn AI Nội Bộ</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
    body { font-family: 'Plus Jakarta Sans', sans-serif; }
    .glass-card {
      background: rgba(255, 255, 255, 0.95);
      backdrop-filter: blur(12px);
      border: 1px solid rgba(226, 232, 240, 0.8);
    }
  </style>
</head>
<body class="bg-slate-50 min-h-screen text-slate-800">
  <!-- Header -->
  <header class="bg-white border-b border-slate-200 sticky top-0 z-50">
    <div class="max-w-6xl mx-auto px-4 py-4 flex items-center justify-between">
      <div class="flex items-center space-x-3">
        <div class="w-10 h-10 rounded-xl bg-gradient-to-tr from-rose-500 to-indigo-600 flex items-center justify-center text-white shadow-md shadow-rose-200">
          <i class="fa-solid fa-shield-halved text-lg"></i>
        </div>
        <div>
          <h1 class="font-bold text-lg text-slate-900 leading-tight">NOVA Anti-AI Cleaner</h1>
          <p class="text-xs text-slate-500">Cổng Tẩy Rửa Nhãn AI 100% Cho Nhân Sự Nova</p>
        </div>
      </div>
      <div class="flex items-center space-x-2 text-xs font-semibold px-3 py-1.5 bg-emerald-50 text-emerald-700 border border-emerald-200 rounded-full">
        <span class="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
        <span>Hệ Thống Sẵn Sàng 24/7</span>
      </div>
    </div>
  </header>

  <!-- Main Container -->
  <main class="max-w-4xl mx-auto px-4 py-8">
    <!-- Intro Banner -->
    <div class="bg-gradient-to-r from-slate-900 via-indigo-950 to-slate-900 rounded-2xl p-6 text-white mb-8 shadow-xl relative overflow-hidden">
      <div class="relative z-10 max-w-2xl">
        <span class="px-2.5 py-1 bg-rose-500/20 text-rose-300 border border-rose-500/30 text-xs font-bold rounded-lg uppercase tracking-wider">Chuẩn Meta & TikTok 2026</span>
        <h2 class="text-2xl font-extrabold mt-3 leading-snug">Khử Nhãn "Made with AI" Trong 1 Giây</h2>
        <p class="text-slate-300 text-sm mt-2 leading-relaxed">
          Tẩy sạch siêu dữ liệu C2PA, IPTC, XMP, triệt tiêu watermark SynthID và nạp EXIF Camera thật (Apple iPhone 16 Pro / Sony A7M4). Thoải mái đăng Facebook, TikTok, Reels, chạy Ads không lo bị bóp tương tác.
        </p>
      </div>
      <div class="absolute right-0 bottom-0 opacity-10 pointer-events-none transform translate-x-12 translate-y-8">
        <i class="fa-solid fa-camera-retro text-9xl text-white"></i>
      </div>
    </div>

    <!-- Upload Card -->
    <div class="glass-card rounded-2xl p-6 shadow-sm mb-8">
      <form id="uploadForm" class="space-y-6">
        <!-- Settings Bar -->
        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label class="block text-xs font-bold text-slate-700 uppercase tracking-wider mb-2">
              <i class="fa-solid fa-camera text-indigo-500 mr-1"></i> Hồ Sơ Camera Giả Lập EXIF
            </label>
            <select id="profileSelect" name="profile" class="w-full bg-slate-50 border border-slate-300 rounded-xl px-3 py-2.5 text-sm font-medium focus:ring-2 focus:ring-indigo-500 focus:outline-none">
              <option value="iphone_16_pro" selected>Apple iPhone 16 Pro (iOS 18.1 - Mặc định)</option>
              <option value="iphone_15_pro_max">Apple iPhone 15 Pro Max (iOS 17.5.1)</option>
              <option value="sony_a7m4">Sony Alpha A7M4 (Chuẩn Studio / Sản phẩm)</option>
            </select>
          </div>
          <div>
            <label class="block text-xs font-bold text-slate-700 uppercase tracking-wider mb-2">
              <i class="fa-solid fa-sliders text-indigo-500 mr-1"></i> Mức Độ Khử Dấu Vết
            </label>
            <div class="flex items-center space-x-2 text-xs text-slate-600 bg-slate-50 border border-slate-300 rounded-xl px-3 py-2.5">
              <i class="fa-solid fa-circle-check text-emerald-500 text-sm"></i>
              <span>4 Tầng Tẩy Rửa: Metadata + Lanczos + CMOS Noise + EXIF</span>
            </div>
          </div>
        </div>

        <!-- Dropzone -->
        <div id="dropzone" class="border-2 border-dashed border-indigo-200 hover:border-indigo-400 bg-indigo-50/30 rounded-2xl p-8 text-center cursor-pointer transition-all">
          <input type="file" id="fileInput" name="files" multiple accept="image/*,video/*" class="hidden">
          <div class="w-16 h-16 mx-auto rounded-full bg-indigo-100 flex items-center justify-center text-indigo-600 mb-3 text-2xl">
            <i class="fa-solid fa-cloud-arrow-up"></i>
          </div>
          <h3 class="font-bold text-slate-800 text-base">Kéo thả ảnh hoặc video vào đây</h3>
          <p class="text-xs text-slate-500 mt-1">Hỗ trợ JPG, PNG, WEBP, MP4, MOV (Chọn được nhiều tệp cùng lúc)</p>
          <button type="button" onclick="document.getElementById('fileInput').click()" class="mt-4 px-4 py-2 bg-white border border-slate-300 rounded-xl text-xs font-bold text-slate-700 shadow-sm hover:bg-slate-50">
            Duyệt Tệp Từ Máy Tính
          </button>
        </div>

        <!-- Selected Files List -->
        <div id="selectedFilesBox" class="hidden space-y-2">
          <div class="flex items-center justify-between text-xs font-bold text-slate-600">
            <span>Danh sách tệp đã chọn (<span id="fileCount">0</span>):</span>
            <button type="button" onclick="clearFiles()" class="text-rose-500 hover:underline">Xóa tất cả</button>
          </div>
          <div id="fileList" class="max-h-40 overflow-y-auto space-y-1 pr-2"></div>
        </div>

        <!-- Submit Button -->
        <button type="submit" id="submitBtn" class="w-full py-3.5 bg-gradient-to-r from-indigo-600 to-rose-600 hover:from-indigo-700 hover:to-rose-700 text-white font-bold rounded-xl shadow-lg shadow-indigo-200 flex items-center justify-center space-x-2 transition-all">
          <i class="fa-solid fa-wand-magic-sparkles"></i>
          <span>Bắt Đầu Khử Nhãn AI 100%</span>
        </button>
      </form>
    </div>

    <!-- Processing & Results Area -->
    <div id="resultArea" class="hidden glass-card rounded-2xl p-6 shadow-sm">
      <div id="processingIndicator" class="flex items-center justify-center space-x-3 py-8">
        <div class="w-8 h-8 border-4 border-indigo-600 border-t-transparent rounded-full animate-spin"></div>
        <span class="font-bold text-slate-700 text-sm">Đang tẩy rửa metadata và nạp EXIF Camera thật...</span>
      </div>

      <div id="successContent" class="hidden space-y-4">
        <div class="flex items-center justify-between pb-3 border-b border-slate-200">
          <div class="flex items-center space-x-2 text-emerald-600 font-bold text-sm">
            <i class="fa-solid fa-circle-check text-lg"></i>
            <span>Khử Nhãn AI Hoàn Tất!</span>
          </div>
          <button id="downloadZipBtn" class="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-xs rounded-xl shadow-md flex items-center space-x-1.5">
            <i class="fa-solid fa-file-zipper"></i>
            <span>Tải Toàn Bộ (ZIP)</span>
          </button>
        </div>
        <div id="downloadCards" class="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2"></div>
      </div>
    </div>
  </main>

  <script>
    let filesArr = [];
    const fileInput = document.getElementById('fileInput');
    const dropzone = document.getElementById('dropzone');
    const selectedFilesBox = document.getElementById('selectedFilesBox');
    const fileList = document.getElementById('fileList');
    const fileCount = document.getElementById('fileCount');

    ['dragenter', 'dragover'].forEach(eventName => {
      dropzone.addEventListener(eventName, (e) => { e.preventDefault(); dropzone.classList.add('border-indigo-500', 'bg-indigo-50'); });
    });
    ['dragleave', 'drop'].forEach(eventName => {
      dropzone.addEventListener(eventName, (e) => { e.preventDefault(); dropzone.classList.remove('border-indigo-500', 'bg-indigo-50'); });
    });

    dropzone.addEventListener('drop', (e) => {
      const dt = e.dataTransfer;
      handleFiles(dt.files);
    });

    fileInput.addEventListener('change', (e) => {
      handleFiles(e.target.files);
    });

    function handleFiles(files) {
      for (let f of files) filesArr.push(f);
      updateFileList();
    }

    function updateFileList() {
      if (filesArr.length === 0) {
        selectedFilesBox.classList.add('hidden');
        return;
      }
      selectedFilesBox.classList.remove('hidden');
      fileCount.innerText = filesArr.length;
      fileList.innerHTML = filesArr.map((f, i) => `
        <div class="flex items-center justify-between text-xs p-2 bg-slate-100 rounded-lg">
          <span class="truncate max-w-xs font-medium text-slate-700">${f.name} (${(f.size/1024).toFixed(1)} KB)</span>
          <button type="button" onclick="removeFile(${i})" class="text-slate-400 hover:text-rose-500"><i class="fa-solid fa-xmark"></i></button>
        </div>
      `).join('');
    }

    function removeFile(index) {
      filesArr.splice(index, 1);
      updateFileList();
    }

    function clearFiles() {
      filesArr = [];
      updateFileList();
    }

    document.getElementById('uploadForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      if (filesArr.length === 0) {
        alert('Vui lòng chọn ít nhất 1 tệp ảnh hoặc video!');
        return;
      }

      const resultArea = document.getElementById('resultArea');
      const processing = document.getElementById('processingIndicator');
      const success = document.getElementById('successContent');
      const cards = document.getElementById('downloadCards');
      const profile = document.getElementById('profileSelect').value;

      resultArea.classList.remove('hidden');
      processing.classList.remove('hidden');
      success.classList.add('hidden');

      const formData = new FormData();
      formData.append('profile', profile);
      for (let f of filesArr) formData.append('files', f);

      try {
        const resp = await fetch('/api/clean-batch', { method: 'POST', body: formData });
        if (!resp.ok) throw new Error('Xử lý thất bại');
        const data = await resp.json();

        processing.classList.add('hidden');
        success.classList.remove('hidden');

        cards.innerHTML = data.items.map(item => `
          <div class="p-3 bg-slate-50 border border-slate-200 rounded-xl flex items-center justify-between">
            <div class="truncate pr-2">
              <p class="text-xs font-bold text-slate-800 truncate">${item.filename}</p>
              <p class="text-[10px] text-slate-500">EXIF: ${item.profile}</p>
            </div>
            <a href="${item.download_url}" download class="px-3 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white font-bold text-xs rounded-lg shrink-0 flex items-center space-x-1">
              <i class="fa-solid fa-download"></i> <span>Tải</span>
            </a>
          </div>
        `).join('');

        document.getElementById('downloadZipBtn').onclick = () => {
          window.location.href = `/api/download-zip?token=${data.batch_token}`;
        };

      } catch (err) {
        processing.classList.add('hidden');
        alert('Có lỗi xảy ra: ' + err.message);
      }
    });
  </script>
</body>
</html>
"""

@app.get("/", response_class=HTMLResponse)
async def home_page():
    return HTMLResponse(content=HTML_PAGE)

import uuid

_BATCH_STORE = {}

@app.post("/api/clean-batch")
async def clean_batch(profile: str = Form("iphone_16_pro"), files: List[UploadFile] = File(...)):
    batch_token = str(uuid.uuid4())[:8]
    batch_items = []
    zip_buffer = io.BytesIO()

    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zip_file:
        for idx, file in enumerate(files):
            orig_name = file.filename or f"media_{idx}"
            ext = Path(orig_name).suffix.lower()
            temp_in = EXPORTS_DIR / f"temp_{batch_token}_{idx}_{orig_name}"
            clean_name = f"{Path(orig_name).stem}_clean.jpg"
            if ext in (".mp4", ".mov", ".mkv"):
                clean_name = f"{Path(orig_name).stem}_clean.mp4"
            temp_out = EXPORTS_DIR / f"{batch_token}_{clean_name}"

            with open(temp_in, "wb") as f_out:
                f_out.write(await file.read())

            if ext in (".mp4", ".mov", ".mkv"):
                clean_video_anti_ai(str(temp_in), str(temp_out))
            else:
                clean_image_anti_ai(str(temp_in), str(temp_out), profile_name=profile, quality=96)

            # Đóng gói vào zip
            zip_file.write(temp_out, arcname=clean_name)

            batch_items.append({
                "filename": clean_name,
                "profile": profile,
                "download_url": f"/api/download-file?path={temp_out.name}"
            })

            if temp_in.exists():
                try: temp_in.unlink()
                except: pass

    zip_buffer.seek(0)
    _BATCH_STORE[batch_token] = zip_buffer.getvalue()

    return {
        "ok": True,
        "batch_token": batch_token,
        "items": batch_items
    }

@app.get("/api/download-file")
async def download_file(path: str):
    file_path = EXPORTS_DIR / Path(path).name
    if not file_path.exists():
        return Response("Tệp không tồn tại", status_code=404)
    media_type = "image/jpeg" if file_path.suffix.lower() == ".jpg" else "video/mp4"
    return StreamingResponse(
        open(file_path, "rb"),
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{file_path.name}"'}
    )

@app.get("/api/download-zip")
async def download_zip(token: str):
    data = _BATCH_STORE.get(token)
    if not data:
        return Response("Phiên tải đã hết hạn", status_code=404)
    return StreamingResponse(
        io.BytesIO(data),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="NOVA_Anti_AI_Cleaned_{token}.zip"'}
    )

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 7890))
    print(f"🚀 Cổng Web Khử Nhãn AI đang khởi động tại: http://0.0.0.0:{port}")
    uvicorn.run(app, host="0.0.0.0", port=port)

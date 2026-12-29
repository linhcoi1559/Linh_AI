# CIT Voice Studio & VieNeu-TTS Dual-Adapter Tool (`tools/cit-voice-tts`)

Bộ công cụ tổng hợp giọng đọc AI tiếng Việt **48 kHz**, nhân bản giọng Zero-shot (3-8 giây) và đồng bộ phụ đề `.srt` theo kiến trúc **Dual-Adapter** chuẩn **ADR-0002** cho hệ thống NOVA.

> **Lưu ý quan trọng**: Toàn bộ các luồng sản xuất video hiện tại của Nova (`form-video-tin-tuc-1`, `nova-video-editor`, `nova-recruitment-video`, `nova-product-demo-video`, `replicate-doctor-video`) **vẫn giữ nguyên Vbee AIVoice làm mặc định**. Bộ công cụ này đóng vai trò là động cơ TTS offline 0 đồng sẵn sàng kích hoạt theo yêu cầu hoặc chạy dự phòng khi Vbee hết hạn mức.

## Kiến trúc 3 thành phần

1. **`CitStudioLocalApiAdapter` (`dual_adapter.py`)**:
   - Gọi trực tiếp Local API `http://127.0.0.1:8001` của ứng dụng `CIT Voice Studio` (chặn kết nối HTTP LAN không mã hóa theo chuẩn bảo mật ADR-0002).
   - Tự động kích hoạt `cleanup_cit_history()` sau mỗi tác vụ để dọn thư mục `%LOCALAPPDATA%\CitVoiceStudio\history\` (xóa file cũ hơn 24 giờ hoặc vượt ngưỡng 2 GB), chống tràn ổ `C:` trên Windows Production Server 24/24.
2. **`VieNeuHeadlessAdapter` (`dual_adapter.py`)**:
   - Nhúng trực tiếp engine mã nguồn mở `pnnbao97/VieNeu-TTS` (`OnnxV3LiteEngine` 48 kHz INT8 trên CPU hoặc `VieNeuTTS` trên CUDA GPU) chạy **Headless 100%** không phụ thuộc giao diện `pywebview`, không bị treo bởi hộp thoại điều khoản (Terms Gate).
   - Mở khóa tính năng **Zero-shot Voice Cloning** trực tiếp bằng code từ file mẫu 3-8 giây (`--ref-audio`, `--ref-text`).
   - Hỗ trợ đọc kịch bản dài (tự động tách câu nhận biết ngoặc `<= 240` ký tự, xử lý thẻ `[nghỉ Xs]` / `[nghỉ Xms]`, đo khoảng lặng biên `-45 dB`) và lồng tiếng khớp phụ đề `.srt` (tự co giãn tốc độ tối đa `1.5x` và dịch mốc thời gian không cắt chữ).
3. **Chuẩn hóa WAV 48 kHz (`normalize_wav_48khz` & `write_wav_48khz`)**:
   - Đảm bảo mọi file âm thanh đầu ra đều ở chuẩn **WAV 48.000 Hz, 16-bit PCM mono, giới hạn biên độ đỉnh `<= 0.98`**.

## Các lệnh CLI thông dụng

```bash
# 1. Kiểm tra trạng thái kết nối Local API :8001 và môi trường Headless VieNeu-TTS
python -X utf8 C:/Users/Admin/Desktop/Nova\tools\cit-voice-tts\tts_cli.py --check-health

# 2. Tạo giọng đọc WAV 48kHz kèm phụ đề .srt khớp từng câu
python -X utf8 C:/Users/Admin/Desktop/Nova\tools\cit-voice-tts\tts_cli.py \
  --text "Xin chào! [nghỉ 500ms] Đây là bản tin công nghệ từ Nova." \
  --voice "Minh Đức" \
  --speed 1.05 \
  --out-audio output_voice.wav \
  --out-srt output_sub.srt

# 3. Lồng tiếng bám sát file phụ đề .srt có sẵn (SRT Dubbing)
python -X utf8 C:/Users/Admin/Desktop/Nova\tools\cit-voice-tts\tts_cli.py \
  --srt-input input_sub.srt \
  --voice "Mai Anh" \
  --out-audio dubbed_48k.wav \
  --out-srt synced_sub.srt

# 4. Nhân bản giọng Zero-shot từ mẫu 3-8 giây (chạy qua Headless Adapter)
python -X utf8 C:/Users/Admin/Desktop/Nova\tools\cit-voice-tts\tts_cli.py \
  --mode headless \
  --ref-audio C:/Users/Admin/Desktop/Nova\tools\cit-voice-tts\voices\sample_mc.wav \
  --ref-text "Xin chào quý vị khán giả của Nova." \
  --text-file script.txt \
  --out-audio cloned_voice_48k.wav \
  --out-srt cloned_sub.srt

# 5. Dọn dẹp thư mục history của CIT Voice Studio và file tạm
python -X utf8 C:/Users/Admin/Desktop/Nova\tools\cit-voice-tts\cleanup_history.py --max-age-hours 24 --max-mb 2048
```

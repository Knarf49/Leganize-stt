# Thai Speech-to-Text API

# Powered by OpenAI Whisper + Flask

## วิธี Deploy ใน Render

### 1. เตรียม GitHub Repository

```bash
git init
git add .
git commit -m "Initial commit"
git remote add origin https://github.com/YOUR_USERNAME/stt_thai.git
git push -u origin main
```

### 2. เปิด Render.com

- ไปที่ https://render.com
- สมัครสมาชิก (ลิงค์ GitHub)
- New+ → Web Service

### 3. ตั้งค่า Web Service

- **Repository**: เลือก `stt_thai`
- **Environment**: Docker
- **Plan**: Free (หรือ Paid ถ้าต้องการ)

### 4. ตั้งค่า Environment Variables

ใน Render Dashboard → Web Service → Environment:

```
OPENAI_API_KEY = sk-xxxxxxxxxxxx
FLASK_ENV = production
```

### 5. Deploy

- กด "Create Web Service"
- รอ 2-5 นาทีให้ build เสร็จ
- ได้ URL ประมาณ: `https://your-service.onrender.com`

## วิธีใช้ API

### Upload audio file:

```bash
curl -X POST -F "file=@test.wav" https://your-service.onrender.com/transcribe
```

### Response:

```json
{
  "success": true,
  "transcript_file": "transcripts/meeting_transcript_...txt",
  "text": "ข้อความ transcribe ทั้งหมด",
  "segments": [
    {
      "start": 0.0,
      "end": 1.5,
      "text": "ข้อความแรก"
    }
  ]
}
```

## ข้อสำคัญ

⚠️ **ปัญหาที่อาจเจอ:**

1. **ไฟล์ใหญ่** - Render limit 10MB ต่อ request (ข้างต้น 25MB limit แล้ว)
2. **Build timeout** - ฟรี version อาจช้า ต้องรอ
3. **Disk storage** - Render ไม่มี persistent storage ฟรี ต้องใช้ External Volume

💾 **ถ้าต้องการเก็บ transcript:**

- ใช้ AWS S3 หรือ Supabase
- หรือ upgrade Render เป็น paid

📌 **ตัวอย่าง workflow ทั้งหมด:**

```python
# ตัวอย่างใช้จาก Python
import requests

files = {'file': open('test.wav', 'rb')}
response = requests.post('https://your-service.onrender.com/transcribe', files=files)
print(response.json())
```

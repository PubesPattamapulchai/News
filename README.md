# Football Intelligence Hub

เว็บสรุปข่าวฟุตบอลภาษาไทยสำหรับ GitHub Pages โดยเน้นแหล่งข่าวที่น่าเชื่อถือและแสดงระดับความมั่นใจอย่างโปร่งใส

## ทีมที่ตั้งค่าไว้

Manchester United, Manchester City, Liverpool, Tottenham Hotspur, Arsenal, Chelsea, Newcastle United, Aston Villa, Real Madrid, Barcelona, Bayern Munich และทีมชาติ England, Spain, Germany, France, Argentina, Brazil, Portugal, Netherlands, Italy และ Thailand

## แหล่งข่าว

- Official club และสมาคมฟุตบอล
- Reuters, Associated Press, BBC Sport
- The Athletic, Sky Sports, The Guardian, ESPN
- The Telegraph, The Times และสำนักข่าวระดับประเทศใน Allowlist
- Trusted Journalist Watchlist แยกตามทีมและลีก

แหล่งนอก Allowlist จะไม่เข้าสู่ Feed แม้ Google News จะค้นพบก็ตาม

## ฟังก์ชัน

- สรุปข่าวเป็นภาษาไทยด้วย GitHub Models และ `GITHUB_TOKEN`
- ไม่ต้องสร้าง OpenAI API Key เพิ่ม
- Trust score และ Official / Tier 1 / Tier 2
- ข่าวซื้อขายแยกเป็น Official, Confirmed, Strong report, Developing และ Rumor
- ข่าวล่าสุด, Transfer Intelligence, Long reads และทีมชาติ
- เลือกทีมโปรด
- Bookmark และ Read history เก็บใน Browser
- Source transparency และ Journalist watchlist
- PWA และ Offline shell

## วิธี Deploy

1. สร้าง Repo ใหม่และอัปโหลดไฟล์ทั้งหมด รวมโฟลเดอร์ `.github`
2. ไปที่ **Settings → Pages**
3. ใน **Build and deployment → Source** เลือก **GitHub Actions**
4. เปิดแท็บ **Actions**
5. เลือก **Build Football News**
6. กด **Run workflow**
7. เมื่อสำเร็จ GitHub Pages จะ Deploy พร้อม `data/news.json`

Workflow จะอัปเดตทุก 6 ชั่วโมง และสามารถกดรันเองได้ตลอด

## วิธีทำงาน

GitHub Actions ดึง RSS จาก BBC, Guardian และ ESPN รวมกับ Google News RSS queries แล้วกรองด้วย Source Allowlist จากนั้น GitHub Models จะสรุปเฉพาะหัวข้อและข้อความย่อใน Feed เป็นภาษาไทย ก่อน Deploy เว็บพร้อมข้อมูลใหม่

## ลิขสิทธิ์และความถูกต้อง

เว็บเก็บเฉพาะหัวข้อ ข้อความย่อจาก Feed สรุปสั้น Metadata และลิงก์ต้นฉบับ ไม่คัดลอกบทความเต็ม ข่าวซื้อขายที่ยังไม่มีประกาศจะไม่ถูกเรียกว่าเป็นการยืนยัน

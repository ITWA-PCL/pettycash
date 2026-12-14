# AGENTS.md — Petty Cash Engineering & Docs-as-Code Rules

## 1. Session Startup Protocol (บังคับทุกครั้ง)
1. ทุกครั้งก่อนเริ่มงาน ต้อง (ก) อ่าน `HANDOFF.md`, (ข) ดึงและซิงก์โค้ดล่าสุดจาก `origin/main` เข้า branch `Sec1` (`git fetch origin` และ `git merge --ff-only origin/main` / `git pull origin main` พร้อมรัน `manage.py migrate` หากมี migration ใหม่), และ (ค) **แจ้งยืนยันให้ผู้ใช้ทราบว่าได้อ่าน `HANDOFF.md` และ Pull จาก `main` เรียบร้อยแล้วก่อนเริ่มลงมือพัฒนาทุกครั้ง**
2. ก่อนตอบคำถามหรือแก้ไขโค้ด ต้องอ่านไฟล์ที่เกี่ยวข้องใน `docs/blueprint/*.md` เพื่อทำความเข้าใจสถาปัตยกรรมและข้อจำกัดเดิม

## 2. Post-Modification Rule (No Doc, No Done)
ทุกครั้งที่มีการเพิ่มหรือแก้ไข API Route, Database Model, Middleware, Service, Function หรือ Business Flow:
- ต้องอัปเดตไฟล์ที่เกี่ยวข้องใน `docs/blueprint/*.md` (`01-architecture.md` ถึง `05-decisions-and-gotchas.md`) ให้ตรงกับโค้ดจริง 100% ก่อน `git commit`
- ต้องอัปเดต `handoff.md` และ `memory.md` ด้วยภาษาไทยพร้อมระบุคำสั่งทดสอบและผลลัพธ์จริง

## 3. Security & ISO 27001 Zero-Secrets Rule
- ห้ามใส่รหัสผ่าน, Secret Key, API Key, Token หรือ Connection String จริงลงใน `docs/blueprint/*.md`, `handoff.md`, `memory.md` หรือ test fixtures (ใช้ placeholder ที่ชัดเจนเพื่อไม่ให้ติด secret scanner)
- ทุก `TransactionLog` ต้องระบุ `ip_address` เสมอ (ผ่าน `request=request`, `ip_address=...`, หรือค่า default `'127.0.0.1 (SYSTEM)'`)

## 4. Git & Push SOP
- ทำงานและ push เฉพาะบน branch `Sec1` (`git push -u origin Sec1`) ห้าม push เข้า `main` โดยตรง
- ตรวจ `git status`, `git diff --check`, `manage.py check`, `manage.py makemigrations --check --dry-run` และชุดทดสอบที่เกี่ยวข้องให้ผ่านก่อนส่งงานเสมอ

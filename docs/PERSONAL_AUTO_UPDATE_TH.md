# ติดตั้งตัวอัปเดต Codex Desktop Personal

> ทีมเผยแพร่ [v2.2.0](https://github.com/Suppacha/team-engineering-skills-plugin/releases/tag/v2.2.0) แล้ว แต่ **ยังไม่เปิดใช้งานทั้งทีม** ระหว่างรอผล pilot จริง คู่มือนี้ใช้กับตัวอัปเดตที่ทีมดูแลสำหรับ Codex Desktop Personal เมื่อผู้ดูแลแจก ZIP ที่ตรวจ checksum แล้ว
>
> หากติดตั้งตัวอัปเดตและเปิดใช้งานไว้แล้ว ให้รอการเผยแพร่ 2.3.0 บน `stable` และรอบตรวจถัดไป ไม่ต้องติดตั้ง UI Journey Review แยก ตรวจ `status` แล้วเปิดแชตใหม่ตามขั้นตอนด้านล่าง

## ก่อนติดตั้ง

ต้องใช้ macOS หรือ Windows, Python 3.11+, Git, Codex Desktop บัญชี Personal และ Codex client ที่ capability probe รองรับ ติดตั้งต่อผู้ใช้ OS/เครื่อง; เปลี่ยนเครื่องหรือเปลี่ยนผู้ใช้ OS ต้องติดตั้งใหม่ ข้อมูล local นี้ไม่แยกตามบัญชี Codex และไม่หายอัตโนมัติเมื่อสลับ Workspace. company Workspace rollout พักไว้

ผู้ดูแลต้องเผยแพร่ release จาก `Suppacha/team-engineering-skills-plugin` ช่อง `stable` ผ่าน protection/approval จริงก่อน ห้ามใช้ `main` หรือ feature branch แทน และห้ามเขียนทับ version ที่เคยเผยแพร่

## ติดตั้ง

1. รับ ZIP updater และ SHA-256 จาก Admin ผ่านช่องทางแจกซอฟต์แวร์ที่ทีมอนุมัติแยกจาก protected GitHub release ตรวจ checksum แล้วแตกไฟล์ไป directory ที่ผู้ใช้ OS คนนี้ควบคุม เปิด Terminal/PowerShell ที่ root ของไฟล์ที่แตก
2. หา absolute path จาก `PATH` ที่ผู้ใช้คนนี้ตั้งไว้ แล้วส่งให้ installer อย่างชัดเจน; หากหาไม่พบให้ติดตั้ง prerequisite หรือถามผู้ดูแล ห้ามเดา path:

   macOS:

   ```sh
   CODEX_BIN="$(command -v codex)" && GIT_BIN="$(command -v git)" && \
     sh ./scripts/install-updater.command --codex "$CODEX_BIN" --git "$GIT_BIN"
   ```

   Windows PowerShell:

   ```powershell
   $codexBin = (Get-Command codex -ErrorAction Stop).Source
   $gitBin = (Get-Command git -ErrorAction Stop).Source
   & .\scripts\install-updater.ps1 --codex $codexBin --git $gitBin
   ```

   ใช้ `sh` ตามตัวอย่างเพราะ ZIP แบบ portable ไม่รับประกัน executable bit ของ wrapper ใช้สิทธิ์ผู้ใช้ปกติ ไม่ใช้ root, Run as administrator หรือ highest privileges Wrapper ไม่ค้นหา Codex/Git เองและไม่รองรับการ double-click โดยไม่มี arguments
3. ยืนยัน profile ที่ Codex Desktop ใช้งาน: installer ผูกกับ `CODEX_HOME` ที่มีผล หรือ home ของผู้ใช้ OS + `.codex` หากไม่ได้ตั้งค่า; ใช้ `--codex-home <absolute-path>` เมื่อต้องระบุ custom profile แล้วเก็บ absolute binding ใช้ทุกคำสั่งภายหลัง ไม่คัดลอก/อ่าน credentials การ probe prerequisites ใช้ temporary profile แยกเท่านั้น ไม่ใช่ production target หากพบ marketplace/plugin ชื่อซ้ำจาก ZIP/local/Git เดิม ให้หยุดและขอ migration จากผู้ดูแล การผูก profile นี้ไม่ใช่หลักฐาน account isolation หรือ Desktop loading
4. initial check ต้องสำเร็จก่อน scheduler จึงเปิด: macOS ใช้ user LaunchAgent; Windows ใช้ Task Scheduler แบบ `InteractiveToken`/least privilege
5. refresh/restart Codex Desktop และเปิดแชตใหม่เพื่อพิสูจน์ loaded evidence

ตัวอัปเดตตรวจเมื่อ logon และทุก 4 ชั่วโมง เครื่องหลับ ปิด หรือ offline ทำให้รอบเลื่อนได้; เมื่อ session/network กลับมาจึงตรวจใหม่ โดยคง previous verified package ไว้เมื่อ update ล้มเหลว

## ใช้งานและตรวจสถานะ

เมื่อสำเร็จ installer พิมพ์ `management-command=... status ...` ที่มี Python, installed immutable entry point และ state directory ครบ ให้เก็บคำสั่งนี้ไว้เฉพาะเครื่อง แล้วเปลี่ยน `status` ท้ายคำสั่งเป็น `check`, `pause`, `resume` หรือ `uninstall-updater` ตามงาน `check` ใช้ gate เดียวกับ scheduler ไม่ bypass approval

- `status`: อ่าน enabled/paused, installed version/SHA, last check/result, available verified version และ reload-required
- `pause`: ปิดเฉพาะ scheduler ของทีม
- `resume`: เปิดหลังตรวจ source/capability; ถ้า `repair-required` ต้องซ่อมก่อน
- `uninstall-updater`: ถอนเฉพาะ scheduler และปิด updater; ไม่ลบ plugin, previous package, backup หรือ project files

Installed version ไม่พิสูจน์ session เดิม ให้ refresh/restart และเปิดแชตใหม่เสมอ Log อยู่ในเครื่องเท่านั้น เป็น metadata จำกัดไม่เกิน 5 ไฟล์ ไฟล์ละ 1 MiB ไม่มี telemetry, prompt, credential หรือ path งาน

คำสั่ง management ที่ installer พิมพ์บน Windows เป็น PowerShell invocation ที่มี `&` และ literal quoting ให้คงทั้งบรรทัดรวมเครื่องหมาย quote; wrapper ใช้ Python 3 ที่ติดตั้งอยู่แล้วและโปรแกรมตรวจขั้นต่ำ 3.11+ ไม่ดาวน์โหลด runtime

Updater runtime ไม่ self-update จาก plugin package การรันซ้ำต้องใช้ runtime/executable/profile binding เดิมทุก byte; หากเปลี่ยนจะหยุดด้วย `updater-runtime-migration-required` ไม่ swap ตัวที่กำลังทำงาน ผู้ดูแลต้องวางแผน migration แยก ดูขั้นตอน `repair-required`, `repair-verify`, duplicate source และการเก็บ previous package ใน [ภาคผนวกผู้ดูแล](MAINTAINER_APPENDIX_TH.md)

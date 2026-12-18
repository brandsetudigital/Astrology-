# ideologyby_osho — Astrology CRM Frontend

React + TypeScript + Vite web application integrated 100% with the live FastAPI backend (`astrology_crm_backend`) with zero mock data.

## Features
- **Staff Authentication:** Real JWT login (`/api/v1/auth/login`), automatic refresh rotation (`/api/v1/auth/refresh`), logout, and password change.
- **Telecaller Role Desk:** Live operational dashboard, Customer 360° intake, Birth Place geocoding & historical timezone resolution, 409 duplicate check handling, Problems/Consents/Document uploads, Astrologer workload assignment, Calls & Follow-ups, Approved PDF downloads.
- **Astrologer Role Desk:** Live assigned consultation queue, Janam Kundli & All 19 Astrology Systems matrix, real backend SVG charts (North/South/East/Western + Divisional Varga D1/D2/D4/D7/D9/D10/D24), Sampoorna Jeevan Vishleshan (Past/Present/Future/Life Areas/Problems/Q&A/Success), Remedies & Consultation Script editor/approval, Basic & 20+ page Hindi/English PDF generation & browser preview.
- **Direct Calculators & Monitor:** Run individual Vedic/KP/Jaimini/Lal Kitab/Western/Chinese/Numerology/Kundli Milan modules and inspect live API provider health & verified Knowledge Base.

## Run Locally (Windows)
1. Start FastAPI backend:
   ```powershell
   cd ..\astrology_crm_backend
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
   ```
2. Start React Vite frontend (proxies `/api` to `127.0.0.1:8000`):
   ```powershell
   cd ..\astrology_crm_frontend
   npm run dev
   ```
3. Open `http://127.0.0.1:3000`

## Staff eBook preview

Open **Generate eBook** and select an accessible customer with date of birth, coordinates and timezone. After Kundali calculation, select a package, topics, cover and start date. Astrologers can calculate the 3-, 6- or 12-month preview after current data-processing consent is recorded on the customer profile. Chapter notes stay in the wizard session. **Packages and pricing** stores staff-specific preview preferences on the current browser.

The existing **Generate consultation draft PDF** action still produces a consultation PDF. Monthly chapters and cover preferences are currently rendered in the wizard. Customer checkout, paid downloads and delivery require the later commerce APIs.


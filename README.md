# VEYRA

Medical document and patient safety platform (prototype).
Patients upload prescriptions, check the extracted medicines and control doctor access.

## Features in the frontend

- Patient and doctor portals
- Animated blue and white landing page, cursor effects and 3D objects
- A color theme for each page
- Reading medicines from typed PDF prescriptions (demo mode)

## Tech stack

- Frontend: React, TypeScript, Vite, Tailwind CSS
- Backend: FastAPI, PostgreSQL
- OCR engine: FastAPI, PaddleOCR
- Medical intelligence: Python service

## Run the frontend (demo mode)

    cd frontend
    npm install
    npm run dev

Open http://localhost:5173 and use the demo login.

## Project status

The demo uses sample data and needs no backend.
The backend, OCR engine and medical intelligence are separate modules.
Connecting the frontend to them is in progress and switched off by default.

## Folders

- frontend
- backend
- ocr-engine
- medical-intelligence

This is a prototype, not a medical device. Do not use real patient data.

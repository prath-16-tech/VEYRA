const PREFIX = 'veyra_demo_v1:';

export function seedDemoData(): void {
  // Idempotent browser seed: existing demo edits are retained across reloads.
  readDemoValue('demo-meta', { version: 1, synthetic: true, seededAt: '2026-12-24' });
  readDemoValue('accounts', [
    { email: 'aarav.kulkarni@example.com', role: 'PATIENT', password: 'veyra-demo', user: { id: 'pat_01', role: 'PATIENT', fullName: 'Aarav Kulkarni', username: 'aarav.k', email: 'aarav.kulkarni@example.com', dateOfBirth: '1996-08-14', contactNumber: '+91 98230 45120', bloodGroup: 'O+', allergies: ['Penicillin', 'Sulfa drugs'], chronicConditions: ['Mild Asthma', 'Vitamin D Deficiency'], createdAt: '2026-01-10T09:00:00Z' } },
    { email: 'priya.sharma@example.com', role: 'PATIENT', password: 'veyra-demo', user: { id: 'pat_02', role: 'PATIENT', fullName: 'Priya Sharma', username: 'priya.s', email: 'priya.sharma@example.com', dateOfBirth: '1982-06-03', contactNumber: '+91 98230 21033', bloodGroup: 'B+', allergies: [], chronicConditions: ['Hypothyroidism'], createdAt: '2026-01-12T09:00:00Z' } },
    { email: 'vikram.joshi@example.com', role: 'PATIENT', password: 'veyra-demo', user: { id: 'pat_03', role: 'PATIENT', fullName: 'Vikram Joshi', username: 'vikram.j', email: 'vikram.joshi@example.com', dateOfBirth: '1969-04-28', contactNumber: '+91 98230 44321', bloodGroup: 'A+', allergies: [], chronicConditions: ['Type 2 Diabetes', 'Hypertension'], createdAt: '2026-01-14T09:00:00Z' } },
    { email: 'ananya.deshmukh@veyra.health', role: 'DOCTOR', password: 'veyra-demo', user: { id: 'doc_01', role: 'DOCTOR', fullName: 'Dr. Ananya Deshmukh', username: 'dr.ananya', email: 'ananya.deshmukh@veyra.health', medicalRegistrationNumber: 'MMC-2018-04912', speciality: 'Internal Medicine', hospitalOrClinic: 'Sahyadri Multispeciality Clinic, Pune', verificationStatus: 'VERIFIED', createdAt: '2026-01-05T08:00:00Z' } },
    { email: 'rohan.mehta@veyra.health', role: 'DOCTOR', password: 'veyra-demo', user: { id: 'doc_02', role: 'DOCTOR', fullName: 'Dr. Rohan Mehta', username: 'dr.rohan', email: 'rohan.mehta@veyra.health', medicalRegistrationNumber: 'MMC-2017-02810', speciality: 'Pulmonology', hospitalOrClinic: 'Deenanath Care Centre', verificationStatus: 'VERIFIED', createdAt: '2026-01-08T08:00:00Z' } },
  ]);
  readDemoValue('consents', [
    { id: 'con_01', patientId: 'pat_01', doctorId: 'doc_01', doctorName: 'Dr. Ananya Deshmukh', doctorSpeciality: 'Internal Medicine', hospitalOrClinic: 'Sahyadri Multispeciality Clinic, Pune', categories: ['Prescriptions', 'Lab Reports', 'Medical Timeline', 'Medicine Safety Alerts'], grantedAt: '2026-12-01T09:00:00Z', expiresAt: '2027-01-15T23:59:59Z', status: 'ACTIVE' },
    { id: 'con_02', patientId: 'pat_02', doctorId: 'doc_02', doctorName: 'Dr. Rohan Mehta', doctorSpeciality: 'Pulmonology', hospitalOrClinic: 'Deenanath Care Centre', categories: ['Prescriptions', 'Lab Reports'], grantedAt: '2026-11-10T12:00:00Z', expiresAt: '2026-12-10T23:59:59Z', status: 'EXPIRED' },
    { id: 'con_03', patientId: 'pat_03', doctorId: 'doc_01', doctorName: 'Dr. Ananya Deshmukh', doctorSpeciality: 'Internal Medicine', hospitalOrClinic: 'Sahyadri Multispeciality Clinic, Pune', categories: ['Prescriptions', 'Lab Reports', 'Medical Timeline', 'Medicine Safety Alerts'], grantedAt: '2026-12-11T10:00:00Z', expiresAt: '2027-02-01T23:59:59Z', status: 'ACTIVE' },
  ]);
}

export function readDemoValue<T>(key: string, seed: T): T {
  try {
    const raw = localStorage.getItem(PREFIX + key);
    if (raw) return JSON.parse(raw) as T;
    localStorage.setItem(PREFIX + key, JSON.stringify(seed));
  } catch { /* private browsing may disable storage; the in-memory seed still works */ }
  return seed;
}

export function writeDemoValue<T>(key: string, value: T): void {
  try { localStorage.setItem(PREFIX + key, JSON.stringify(value)); }
  catch { throw new Error('Demo storage is unavailable. Enable browser storage and retry.'); }
}

export function currentDemoUserId(): string | null {
  try { return (JSON.parse(sessionStorage.getItem('veyra_session_v1') || 'null') as { user?: { id?: string } } | null)?.user?.id ?? null; }
  catch { return null; }
}

export async function saveDemoFile(id: string, file: File): Promise<void> {
  const db = await openDemoFiles();
  await new Promise<void>((resolve, reject) => {
    const tx = db.transaction('files', 'readwrite');
    tx.objectStore('files').put(file, id);
    tx.oncomplete = () => resolve(); tx.onerror = () => reject(tx.error);
  });
}

function openDemoFiles(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open('veyra-demo-files', 1);
    request.onupgradeneeded = () => request.result.createObjectStore('files');
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

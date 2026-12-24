import { apiClient, USE_MOCK_API } from './apiClient';
import type {
  ConsentAuditEntry,
  ConsentCategory,
  ConsentGrant,
} from '../types';
import { currentDemoUserId, readDemoValue, writeDemoValue } from './demoStore';

let mockGrants: ConsentGrant[] = readDemoValue('consents', [
  {
    id: 'con_01',
    patientId: 'pat_01',
    doctorId: 'doc_01',
    doctorName: 'Dr. Ananya Deshmukh',
    doctorSpeciality: 'Internal Medicine',
    hospitalOrClinic: 'Sahyadri Multispeciality Clinic, Pune',
    categories: [
      'Prescriptions',
      'Lab Reports',
      'Medical Timeline',
      'Medicine Safety Alerts',
    ],
    grantedAt: '2026-12-01T09:00:00Z',
    expiresAt: '2027-01-15T23:59:59Z',
    status: 'ACTIVE',
  },
  {
    id: 'con_02',
    patientId: 'pat_02',
    doctorId: 'doc_02',
    doctorName: 'Dr. Rohan Mehta',
    doctorSpeciality: 'Pulmonology',
    hospitalOrClinic: 'Deenanath Care Centre',
    categories: ['Prescriptions', 'Lab Reports'],
    grantedAt: '2026-11-10T12:00:00Z',
    expiresAt: '2026-12-10T23:59:59Z',
    status: 'EXPIRED',
  },
  {
    id: 'con_03', patientId: 'pat_03', doctorId: 'doc_01', doctorName: 'Dr. Ananya Deshmukh', doctorSpeciality: 'Internal Medicine',
    hospitalOrClinic: 'Sahyadri Multispeciality Clinic, Pune', categories: ['Prescriptions', 'Lab Reports', 'Medical Timeline', 'Medicine Safety Alerts'],
    grantedAt: '2026-12-11T10:00:00Z', expiresAt: '2027-02-01T23:59:59Z', status: 'ACTIVE',
  },
]);

let mockAuditLog: ConsentAuditEntry[] = readDemoValue('consent-audit', [
  {
    id: 'aud_01',
    action: 'ACCESSED',
    doctorName: 'Dr. Ananya Deshmukh',
    timestamp: '2026-12-14T16:22:00Z',
    details: 'Viewed Lab Reports & Medical Timeline under active consent.',
  },
  {
    id: 'aud_02',
    action: 'GRANTED',
    doctorName: 'Dr. Ananya Deshmukh',
    timestamp: '2026-12-01T09:00:00Z',
    details: 'Granted 45-day access to 4 record categories.',
  },
  {
    id: 'aud_03',
    action: 'EXPIRED',
    doctorName: 'Dr. Rohan Mehta',
    timestamp: '2026-12-10T23:59:59Z',
    details: '30-day temporary access automatically expired.',
  },
]);

export const AVAILABLE_DOCTORS = [
  {
    id: 'doc_01',
    name: 'Dr. Ananya Deshmukh',
    speciality: 'Internal Medicine',
    hospital: 'Sahyadri Multispeciality Clinic, Pune',
  },
  {
    id: 'doc_02',
    name: 'Dr. Rohan Mehta',
    speciality: 'Pulmonology',
    hospital: 'Deenanath Care Centre',
  },
  {
    id: 'doc_03',
    name: 'Dr. Kavita Nair',
    speciality: 'Endocrinology',
    hospital: 'Ruby Hall Clinic',
  },
];

export const consentService = {
  async listDoctors(): Promise<typeof AVAILABLE_DOCTORS> {
    if (!USE_MOCK_API) {
      const { data } = await apiClient.get<Array<{ id: string; name: string; speciality: string; hospital: string }>>('/consents/doctors');
      return data;
    }
    return AVAILABLE_DOCTORS;
  },

  async listGrants(): Promise<{
    grants: ConsentGrant[];
    auditLog: ConsentAuditEntry[];
  }> {
    if (!USE_MOCK_API) {
      const [consents, doctors, audits] = await Promise.all([
        apiClient.get<any[]>('/consents'), apiClient.get<any[]>('/consents/doctors'), apiClient.get<any[]>('/audit-logs'),
      ]);
      const grants = consents.data.map((c) => {
        const doctor = doctors.data.find((d) => d.id === c.doctor_id);
        const scopes = String(c.scope).split(',');
        const categories: ConsentCategory[] = [];
        if (scopes.includes('prescriptions:read')) categories.push('Prescriptions');
        if (scopes.includes('lab_reports:read')) categories.push('Lab Reports');
        if (scopes.includes('medical_timeline:read')) categories.push('Medical Timeline');
        if (scopes.includes('safety:read')) categories.push('Medicine Safety Alerts');
        if (scopes.includes('summary:read')) categories.push('AI Health Summary');
        return { id: c.id, doctorId: c.doctor_id, doctorName: doctor?.name ?? 'Verified doctor',
          doctorSpeciality: doctor?.speciality ?? '', hospitalOrClinic: doctor?.hospital ?? '', categories,
          grantedAt: c.created_at, expiresAt: c.expires_at, status: c.status.toUpperCase() } as ConsentGrant;
      });
      const auditLog = audits.data.filter((a) => String(a.action).startsWith('consent.')).map((a) => ({
        id: a.id, action: String(a.action).endsWith('revoke') ? 'REVOKED' : 'GRANTED',
        doctorName: 'Doctor access', timestamp: a.created_at, details: a.action,
      })) as ConsentAuditEntry[];
      return { grants, auditLog };
    }
    await new Promise((r) => setTimeout(r, 250));
    const patientId = currentDemoUserId();
    return {
      grants: mockGrants.filter((grant) => !grant.patientId || grant.patientId === patientId),
      auditLog: mockAuditLog,
    };
  },

  async grantAccess(params: {
    doctorId: string;
    categories: ConsentCategory[];
    durationDays: number;
  }): Promise<ConsentGrant> {
    if (!USE_MOCK_API) {
      const scopeNames: Record<ConsentCategory, string> = {
        Prescriptions: 'prescriptions:read', 'Lab Reports': 'lab_reports:read',
        'Medical Timeline': 'medical_timeline:read', 'Medicine Safety Alerts': 'safety:read', 'AI Health Summary': 'summary:read',
      };
      const expiresAt = new Date(Date.now() + params.durationDays * 86400000).toISOString();
      const { data } = await apiClient.post<any>('/consents', {
        doctor_id: params.doctorId, scope: params.categories.map((c) => scopeNames[c]).join(','), expires_at: expiresAt,
      });
      const { data: doctors } = await apiClient.get<any[]>('/consents/doctors');
      const doc = doctors.find((d) => d.id === params.doctorId);
      return { id: data.id, doctorId: data.doctor_id, doctorName: doc?.name ?? 'Verified doctor',
        doctorSpeciality: doc?.speciality ?? '', hospitalOrClinic: doc?.hospital ?? '', categories: params.categories,
        grantedAt: data.created_at, expiresAt: data.expires_at, status: data.status.toUpperCase() };
    }
    await new Promise((r) => setTimeout(r, 350));
    const doc =
      AVAILABLE_DOCTORS.find((d) => d.id === params.doctorId) ??
      AVAILABLE_DOCTORS[0];
    const now = new Date();
    const expires = new Date(
      now.getTime() + params.durationDays * 24 * 60 * 60 * 1000
    );

    const newGrant: ConsentGrant = {
      id: `con_${Date.now()}`,
      patientId: currentDemoUserId() ?? undefined,
      doctorId: doc.id,
      doctorName: doc.name,
      doctorSpeciality: doc.speciality,
      hospitalOrClinic: doc.hospital,
      categories: params.categories,
      grantedAt: now.toISOString(),
      expiresAt: expires.toISOString(),
      status: 'ACTIVE',
    };

    mockGrants = [newGrant, ...mockGrants];
    writeDemoValue('consents', mockGrants);
    mockAuditLog = [
      {
        id: `aud_${Date.now()}`,
        action: 'GRANTED',
        doctorName: doc.name,
        timestamp: now.toISOString(),
        details: `Granted ${params.durationDays}-day access to ${params.categories.join(', ')}.`,
      },
      ...mockAuditLog,
    ];
    writeDemoValue('consent-audit', mockAuditLog);
    return newGrant;
  },

  async revokeAccess(grantId: string): Promise<void> {
    if (!USE_MOCK_API) {
      await apiClient.post(`/consents/${grantId}/revoke`);
      return;
    }
    await new Promise((r) => setTimeout(r, 300));
    const target = mockGrants.find((g) => g.id === grantId);
    mockGrants = mockGrants.map((g) =>
      g.id === grantId ? { ...g, status: 'REVOKED' } : g
    );
    writeDemoValue('consents', mockGrants);
    if (target) {
      mockAuditLog = [
        {
          id: `aud_${Date.now()}`,
          action: 'REVOKED',
          doctorName: target.doctorName,
          timestamp: new Date().toISOString(),
          details: 'Patient revoked active record access.',
        },
        ...mockAuditLog,
      ];
      writeDemoValue('consent-audit', mockAuditLog);
    }
  },
};

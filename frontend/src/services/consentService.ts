import { apiClient, USE_MOCK_API } from './apiClient';
import type {
  ConsentAuditEntry,
  ConsentCategory,
  ConsentGrant,
} from '../types';

let mockGrants: ConsentGrant[] = [
  {
    id: 'con_01',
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
    doctorId: 'doc_02',
    doctorName: 'Dr. Rohan Mehta',
    doctorSpeciality: 'Pulmonology',
    hospitalOrClinic: 'Deenanath Care Centre',
    categories: ['Prescriptions', 'Lab Reports'],
    grantedAt: '2026-11-10T12:00:00Z',
    expiresAt: '2026-12-10T23:59:59Z',
    status: 'EXPIRED',
  },
];

let mockAuditLog: ConsentAuditEntry[] = [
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
];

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
  async listGrants(): Promise<{
    grants: ConsentGrant[];
    auditLog: ConsentAuditEntry[];
  }> {
    if (!USE_MOCK_API) {
      const { data } = await apiClient.get<{
        grants: ConsentGrant[];
        auditLog: ConsentAuditEntry[];
      }>('/consent');
      return data;
    }
    await new Promise((r) => setTimeout(r, 250));
    return {
      grants: [...mockGrants],
      auditLog: [...mockAuditLog],
    };
  },

  async grantAccess(params: {
    doctorId: string;
    categories: ConsentCategory[];
    durationDays: number;
  }): Promise<ConsentGrant> {
    if (!USE_MOCK_API) {
      const { data } = await apiClient.post<ConsentGrant>('/consent/grant', params);
      return data;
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
    return newGrant;
  },

  async revokeAccess(grantId: string): Promise<void> {
    if (!USE_MOCK_API) {
      await apiClient.post(`/consent/${grantId}/revoke`);
      return;
    }
    await new Promise((r) => setTimeout(r, 300));
    const target = mockGrants.find((g) => g.id === grantId);
    mockGrants = mockGrants.map((g) =>
      g.id === grantId ? { ...g, status: 'REVOKED' } : g
    );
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
    }
  },
};

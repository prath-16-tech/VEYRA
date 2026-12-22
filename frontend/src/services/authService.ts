import { apiClient, USE_MOCK_API } from './apiClient';
import { USE_REAL_CORE } from './apiClient';
import * as real from './realApi';
import type {
  AuthSession,
  DoctorUser,
  LoginPayload,
  PatientUser,
  RegisterPayload,
  UserRole,
} from '../types';

const MOCK_PATIENT: PatientUser = {
  id: 'pat_01',
  role: 'PATIENT',
  fullName: 'Aarav Kulkarni',
  username: 'aarav.k',
  email: 'aarav.kulkarni@example.com',
  dateOfBirth: '1996-08-14',
  contactNumber: '+91 98230 45120',
  bloodGroup: 'O+',
  emergencyContact: {
    name: 'Meera Kulkarni',
    relation: 'Mother',
    phone: '+91 98230 11890',
  },
  allergies: ['Penicillin', 'Sulfa drugs'],
  chronicConditions: ['Mild Asthma', 'Vitamin D Deficiency'],
  createdAt: '2026-01-10T09:00:00Z',
};

const MOCK_DOCTOR: DoctorUser = {
  id: 'doc_01',
  role: 'DOCTOR',
  fullName: 'Dr. Ananya Deshmukh',
  username: 'dr.ananya',
  email: 'ananya.deshmukh@veyra.health',
  medicalRegistrationNumber: 'MMC-2018-04912',
  speciality: 'Internal Medicine',
  hospitalOrClinic: 'Sahyadri Multispeciality Clinic, Pune',
  verificationStatus: 'VERIFIED',
  createdAt: '2026-01-05T08:00:00Z',
};

function delay(ms = 450) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

export const authService = {
  async login(payload: LoginPayload): Promise<AuthSession> {
    if (USE_REAL_CORE) return real.login(payload);
    if (!USE_MOCK_API) {
      const { data } = await apiClient.post<AuthSession>('/auth/login', payload);
      return data;
    }

    await delay(550);
    if (!payload.email || !payload.password) {
      throw new Error('Please enter both email and password.');
    }

    const role: UserRole =
      payload.role ??
      (payload.email.toLowerCase().includes('dr') ||
      payload.email.toLowerCase().includes('doc')
        ? 'DOCTOR'
        : 'PATIENT');

    const user = role === 'DOCTOR' ? MOCK_DOCTOR : MOCK_PATIENT;

    return {
      user: {
        ...user,
        email: payload.email,
      },
      accessToken: `mock-jwt-${role.toLowerCase()}-${Date.now()}`,
      isMockSession: true,
    };
  },

  async register(payload: RegisterPayload): Promise<AuthSession> {
    if (USE_REAL_CORE) return real.register(payload);
    if (!USE_MOCK_API) {
      const { data } = await apiClient.post<AuthSession>('/auth/register', payload);
      return data;
    }

    await delay(650);

    if (payload.role === 'PATIENT') {
      const user: PatientUser = {
        id: `pat_${Date.now()}`,
        role: 'PATIENT',
        fullName: payload.fullName,
        username: payload.username,
        email: payload.email,
        dateOfBirth: payload.dateOfBirth,
        contactNumber: payload.contactNumber,
        allergies: [],
        chronicConditions: [],
        createdAt: new Date().toISOString(),
      };
      return {
        user,
        accessToken: `mock-jwt-patient-${Date.now()}`,
        isMockSession: true,
      };
    }

    const doctorUser: DoctorUser = {
      id: `doc_${Date.now()}`,
      role: 'DOCTOR',
      fullName: payload.fullName,
      username: payload.username,
      email: payload.email,
      medicalRegistrationNumber: payload.medicalRegistrationNumber,
      speciality: payload.speciality,
      hospitalOrClinic: payload.hospitalOrClinic,
      verificationStatus: 'PENDING',
      createdAt: new Date().toISOString(),
    };

    return {
      user: doctorUser,
      accessToken: `mock-jwt-doctor-${Date.now()}`,
      isMockSession: true,
    };
  },

  async demoLogin(role: UserRole): Promise<AuthSession> {
    await delay(300);
    return {
      user: role === 'DOCTOR' ? MOCK_DOCTOR : MOCK_PATIENT,
      accessToken: `mock-demo-${role.toLowerCase()}`,
      isMockSession: true,
    };
  },

  async requestPasswordReset(email: string): Promise<{ message: string }> {
    if (!USE_MOCK_API) {
      const { data } = await apiClient.post<{ message: string }>(
        '/auth/forgot-password',
        { email }
      );
      return data;
    }
    await delay(450);
    return {
      message: `If an account exists for ${email}, a reset link has been queued (Demo Mode).`,
    };
  },
};

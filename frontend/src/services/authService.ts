import { apiClient, setApiAccessToken, setApiRefreshToken, USE_MOCK_API } from './apiClient';
import { readDemoValue, seedDemoData, writeDemoValue } from './demoStore';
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
  async restoreSession(session: AuthSession): Promise<AuthSession> {
    if (USE_MOCK_API) return session;
    setApiAccessToken(session.accessToken);
    setApiRefreshToken(session.refreshToken ?? null);
    try {
      await apiClient.get('/auth/me');
      return session;
    } catch (error) {
      if (!session.refreshToken) throw error;
      const { data } = await apiClient.post<{ access_token: string; refresh_token: string }>('/auth/refresh', { refresh_token: session.refreshToken });
      setApiAccessToken(data.access_token);
      setApiRefreshToken(data.refresh_token);
      return { ...session, accessToken: data.access_token, refreshToken: data.refresh_token };
    }
  },

  async logout(session: AuthSession | null): Promise<void> {
    if (!session || USE_MOCK_API) return;
    setApiAccessToken(session.accessToken);
    setApiRefreshToken(session.refreshToken ?? null);
    await apiClient.post('/auth/logout', { refresh_token: session.refreshToken ?? null }).catch(() => undefined);
  },

  async login(payload: LoginPayload): Promise<AuthSession> {
    if (!USE_MOCK_API) {
      const { data: tokens } = await apiClient.post<{ access_token: string; refresh_token: string }>('/auth/login', payload);
      setApiAccessToken(tokens.access_token);
      setApiRefreshToken(tokens.refresh_token);
      const { data: me } = await apiClient.get<any>('/auth/me');
      const profile = me.role === 'patient'
        ? (await apiClient.get<any>('/patients/me')).data
        : (await apiClient.get<any>('/doctors/me')).data;
      const user: AuthSession['user'] = me.role === 'doctor'
        ? { id: me.id, role: 'DOCTOR', fullName: me.full_name, username: me.email, email: me.email,
            medicalRegistrationNumber: profile.registration_number, speciality: profile.specialization,
            hospitalOrClinic: profile.hospital_affiliation ?? '', verificationStatus: profile.is_verified ? 'VERIFIED' : 'PENDING', createdAt: me.created_at ?? new Date().toISOString() }
        : { id: me.id, role: 'PATIENT', fullName: me.full_name, username: me.email, email: me.email,
            dateOfBirth: profile.date_of_birth ?? '', contactNumber: profile.phone ?? '', bloodGroup: profile.blood_group,
            emergencyContact: profile.emergency_contact_name ? { name: profile.emergency_contact_name, relation: 'Emergency contact', phone: profile.emergency_contact_phone ?? '' } : undefined,
            allergies: profile.allergies ?? [], chronicConditions: profile.chronic_conditions ?? [], createdAt: me.created_at ?? new Date().toISOString() };
      return { user, accessToken: tokens.access_token, refreshToken: tokens.refresh_token, isMockSession: false };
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

    seedDemoData();
    const accounts = readDemoValue<Array<{ email: string; role: UserRole; password: string; user: PatientUser | DoctorUser }>>('accounts', [
      { email: MOCK_PATIENT.email, role: 'PATIENT', password: 'veyra-demo', user: MOCK_PATIENT },
      { email: MOCK_DOCTOR.email, role: 'DOCTOR', password: 'veyra-demo', user: MOCK_DOCTOR },
    ]);
    const account = accounts.find((item) => item.email.toLowerCase() === payload.email.toLowerCase() && item.password === payload.password && item.role === role);
    if (!account) {
      throw new Error('Use a preloaded demo account or Quick Demo Access. Demo password: veyra-demo.');
    }
    const profile = readDemoValue<Record<string, any>>(`profile:${account.user.id}`, {});
    const resolvedUser: AuthSession['user'] = account.role === 'PATIENT'
      ? { ...(account.user as PatientUser), contactNumber: profile.phone ?? (account.user as PatientUser).contactNumber, bloodGroup: profile.blood_group ?? (account.user as PatientUser).bloodGroup, allergies: profile.allergies ?? (account.user as PatientUser).allergies, chronicConditions: profile.chronic_conditions ?? (account.user as PatientUser).chronicConditions }
      : { ...(account.user as DoctorUser), speciality: profile.specialization ?? (account.user as DoctorUser).speciality, hospitalOrClinic: profile.hospital_affiliation ?? (account.user as DoctorUser).hospitalOrClinic };

    return {
      user: {
        ...resolvedUser,
      },
      accessToken: `mock-jwt-${role.toLowerCase()}-${Date.now()}`,
      isMockSession: true,
    };
  },

  async register(payload: RegisterPayload): Promise<AuthSession> {
    if (!USE_MOCK_API) {
      const common = { email: payload.email, password: payload.password, full_name: payload.fullName };
      if (payload.role === 'PATIENT') {
        await apiClient.post('/auth/register/patient', { ...common, phone: payload.contactNumber });
      } else {
        await apiClient.post('/auth/register/doctor', { ...common, specialization: payload.speciality,
          registration_number: payload.medicalRegistrationNumber, hospital_affiliation: payload.hospitalOrClinic });
      }
      return this.login({ email: payload.email, password: payload.password });
    }

    await delay(250);
    const accounts = readDemoValue<Array<{ email: string; role: UserRole; password: string; user: PatientUser | DoctorUser }>>('accounts', [
      { email: MOCK_PATIENT.email, role: 'PATIENT', password: 'veyra-demo', user: MOCK_PATIENT },
      { email: MOCK_DOCTOR.email, role: 'DOCTOR', password: 'veyra-demo', user: MOCK_DOCTOR },
    ]);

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
      accounts.unshift({ email: payload.email, role: 'PATIENT', password: payload.password, user });
      writeDemoValue('accounts', accounts);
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
    accounts.unshift({ email: payload.email, role: 'DOCTOR', password: payload.password, user: doctorUser });
    writeDemoValue('accounts', accounts);

    return {
      user: doctorUser,
      accessToken: `mock-jwt-doctor-${Date.now()}`,
      isMockSession: true,
    };
  },

  async demoLogin(role: UserRole): Promise<AuthSession> {
    if (!USE_MOCK_API) throw new Error('Demo login is disabled while using the real backend.');
    seedDemoData();
    await delay(300);
    const baseUser = role === 'DOCTOR' ? MOCK_DOCTOR : MOCK_PATIENT;
    const profile = readDemoValue<Record<string, any>>(`profile:${baseUser.id}`, {});
    const user: AuthSession['user'] = role === 'PATIENT'
      ? { ...(baseUser as PatientUser), contactNumber: profile.phone ?? (baseUser as PatientUser).contactNumber, bloodGroup: profile.blood_group ?? (baseUser as PatientUser).bloodGroup, allergies: profile.allergies ?? (baseUser as PatientUser).allergies, chronicConditions: profile.chronic_conditions ?? (baseUser as PatientUser).chronicConditions }
      : { ...(baseUser as DoctorUser), speciality: profile.specialization ?? (baseUser as DoctorUser).speciality, hospitalOrClinic: profile.hospital_affiliation ?? (baseUser as DoctorUser).hospitalOrClinic };
    return {
      user,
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

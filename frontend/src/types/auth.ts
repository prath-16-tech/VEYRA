export type UserRole = 'PATIENT' | 'DOCTOR';

export type DoctorVerificationStatus = 'PENDING' | 'VERIFIED' | 'REJECTED';

export interface BaseUser {
  id: string;
  role: UserRole;
  fullName: string;
  username: string;
  email: string;
  avatarUrl?: string;
  createdAt: string;
}

export interface PatientUser extends BaseUser {
  role: 'PATIENT';
  dateOfBirth: string;
  contactNumber: string;
  bloodGroup?: string;
  emergencyContact?: {
    name: string;
    relation: string;
    phone: string;
  };
  allergies?: string[];
  chronicConditions?: string[];
}

export interface DoctorUser extends BaseUser {
  role: 'DOCTOR';
  medicalRegistrationNumber: string;
  speciality: string;
  hospitalOrClinic: string;
  verificationStatus: DoctorVerificationStatus;
}

export type AuthUser = PatientUser | DoctorUser;

export interface LoginPayload {
  email: string;
  password: string;
  role?: UserRole;
}

export interface PatientRegisterPayload {
  role: 'PATIENT';
  fullName: string;
  username: string;
  email: string;
  password: string;
  dateOfBirth: string;
  contactNumber: string;
}

export interface DoctorRegisterPayload {
  role: 'DOCTOR';
  fullName: string;
  username: string;
  email: string;
  password: string;
  medicalRegistrationNumber: string;
  speciality: string;
  hospitalOrClinic: string;
}

export type RegisterPayload = PatientRegisterPayload | DoctorRegisterPayload;

export interface AuthSession {
  user: AuthUser;
  accessToken: string;
  refreshToken?: string;
  isMockSession: boolean;
}

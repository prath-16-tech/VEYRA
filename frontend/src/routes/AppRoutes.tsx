import { Navigate, Route, Routes } from 'react-router-dom';
import { ProtectedRoute } from './ProtectedRoute';
import { PatientLayout } from '../components/layout/PatientLayout';
import { DoctorLayout } from '../components/layout/DoctorLayout';

// Public & Auth Pages
import { LandingPage } from '../pages/landing/LandingPage';
import { LoginPage } from '../pages/auth/LoginPage';
import { RegisterPage } from '../pages/auth/RegisterPage';
import { ForgotPasswordPage } from '../pages/auth/ForgotPasswordPage';

// Patient Pages
import { PatientDashboardPage } from '../pages/patient/Dashboard/PatientDashboardPage';
import { UploadDocumentsPage } from '../pages/patient/UploadDocuments/UploadDocumentsPage';
import { PatientPrescriptionsPage } from '../pages/patient/Prescriptions/PatientPrescriptionsPage';
import { MedicalTimelinePage } from '../pages/patient/MedicalTimeline/MedicalTimelinePage';
import { MedicineSafetyPage } from '../pages/patient/MedicineSafety/MedicineSafetyPage';
import { HealthSummaryPage } from '../pages/patient/HealthSummary/HealthSummaryPage';
import { EmergencyHealthPassPage } from '../pages/patient/HealthPass/EmergencyHealthPassPage';
import { PatientSettingsPage } from '../pages/patient/Settings/PatientSettingsPage';

// Doctor Pages
import { DoctorDashboardPage } from '../pages/doctor/Dashboard/DoctorDashboardPage';
import { DoctorPatientsPage } from '../pages/doctor/Patients/DoctorPatientsPage';
import { DoctorPatientRecordsPage } from '../pages/doctor/PatientRecords/DoctorPatientRecordsPage';
import { DoctorPrescriptionsPage } from '../pages/doctor/Prescriptions/DoctorPrescriptionsPage';
import { DoctorSafetyPage } from '../pages/doctor/Safety/DoctorSafetyPage';
import { DoctorConsultationsPage } from '../pages/doctor/Consultations/DoctorConsultationsPage';
import { DoctorSettingsPage } from '../pages/doctor/Settings/DoctorSettingsPage';

export function AppRoutes() {
  return (
    <Routes>
      {/* Public */}
      <Route path="/" element={<LandingPage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />

      {/* Patient Portal */}
      <Route element={<ProtectedRoute allowedRole="PATIENT" />}>
        <Route path="/patient" element={<PatientLayout />}>
          <Route index element={<Navigate to="dashboard" replace />} />
          <Route path="dashboard" element={<PatientDashboardPage />} />
          <Route path="upload" element={<UploadDocumentsPage />} />
          <Route path="prescriptions" element={<PatientPrescriptionsPage />} />
          <Route path="timeline" element={<MedicalTimelinePage />} />
          <Route path="safety" element={<MedicineSafetyPage />} />
          <Route path="summary" element={<HealthSummaryPage />} />
          <Route path="healthpass" element={<EmergencyHealthPassPage />} />
          <Route path="settings" element={<PatientSettingsPage />} />
        </Route>
      </Route>

      {/* Doctor Portal */}
      <Route element={<ProtectedRoute allowedRole="DOCTOR" />}>
        <Route path="/doctor" element={<DoctorLayout />}>
          <Route index element={<Navigate to="dashboard" replace />} />
          <Route path="dashboard" element={<DoctorDashboardPage />} />
          <Route path="patients" element={<DoctorPatientsPage />} />
          <Route path="records" element={<DoctorPatientRecordsPage />} />
          <Route path="prescriptions" element={<DoctorPrescriptionsPage />} />
          <Route path="safety" element={<DoctorSafetyPage />} />
          <Route path="consultations" element={<DoctorConsultationsPage />} />
          <Route path="settings" element={<DoctorSettingsPage />} />
        </Route>
      </Route>

      {/* Fallback */}
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

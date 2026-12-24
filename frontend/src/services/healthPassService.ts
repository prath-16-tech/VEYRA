import { apiClient, USE_MOCK_API } from './apiClient';
import { readDemoValue, writeDemoValue } from './demoStore';
import { currentDemoUserId } from './demoStore';

export interface EmergencyPassSession {
  tokenId: string;
  qrPayload: string;
  expiresAt: string;
  data: Record<string, unknown>;
}

export const healthPassService = {
  async create(): Promise<EmergencyPassSession> {
    if (USE_MOCK_API) {
      const user = (JSON.parse(sessionStorage.getItem('veyra_session_v1') || 'null') as { user?: any } | null)?.user;
      if (!user) throw new Error('Sign in to a demo patient account before creating a HealthPass.');
      const tokenId = `demo-pass-${Date.now()}`;
      const expiresAt = new Date(Date.now() + 60 * 60 * 1000).toISOString();
      const data = { full_name: user.fullName, blood_group: user.bloodGroup ?? null, allergies: user.allergies ?? [], medical_conditions: user.chronicConditions ?? [], emergency_contact: user.emergencyContact?.name ?? null };
      const key = `healthpass-tokens:${currentDemoUserId() ?? user.id}`;
      const tokens = readDemoValue<Array<{ id: string; expiresAt: string; revoked: boolean }>>(key, []);
      writeDemoValue(key, [{ id: tokenId, expiresAt, revoked: false }, ...tokens]);
      return { tokenId, qrPayload: JSON.stringify({ demo: true, token: tokenId }), expiresAt, data };
    }
    const { data: token } = await apiClient.post<any>('/patients/me/healthpass/tokens', {
      ttl_minutes: 60,
      approved_fields: ['full_name', 'date_of_birth', 'blood_group', 'allergies', 'medical_conditions', 'emergency_contact'],
    });
    const { data: profile } = await apiClient.get<any>(`/emergency/${encodeURIComponent(token.access_token)}`);
    return { tokenId: token.id, qrPayload: token.qr_payload, expiresAt: token.expires_at, data: profile.data };
  },
  async revoke(tokenId: string): Promise<void> {
    if (USE_MOCK_API) {
      const key = `healthpass-tokens:${currentDemoUserId() ?? 'unknown'}`;
      const tokens = readDemoValue<Array<{ id: string; expiresAt: string; revoked: boolean }>>(key, []);
      writeDemoValue(key, tokens.map((token) => token.id === tokenId ? { ...token, revoked: true } : token));
      return;
    }
    await apiClient.post(`/patients/me/healthpass/tokens/${tokenId}/revoke`);
  },
};

import { request, setAuthToken, removeAuthToken, getAuthToken } from './api';
import { User } from '../types/crm';

export interface LoginResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface RegisterPayload {
  email: string;
  password: string;
  full_name: string;
  organization_id?: number;
}

export const authService = {
  /**
   * Authenticates user against backend /api/auth/login and stores JWT in localStorage.
   */
  async login(username: string, password: string): Promise<LoginResponse> {
    const response = await fetch('/api/auth/login', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ username, password }),
    });

    if (!response.ok) {
      let errorMsg = `Authentication failed (${response.status})`;
      try {
        const errJson = await response.json();
        if (errJson && errJson.detail) {
          errorMsg = typeof errJson.detail === 'string' ? errJson.detail : JSON.stringify(errJson.detail);
        }
      } catch {
        // use fallback message
      }
      throw new Error(errorMsg);
    }

    const data: LoginResponse = await response.json();
    if (data && data.access_token) {
      setAuthToken(data.access_token);
    }
    return data;
  },

  /**
   * Registers a new user via /api/auth/register and securely logs them in.
   */
  async register(payload: RegisterPayload): Promise<LoginResponse> {
    const response = await fetch('/api/auth/register', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(payload),
    });

    if (!response.ok) {
      let errorMsg = `Registration failed (${response.status})`;
      try {
        const errJson = await response.json();
        if (errJson && errJson.detail) {
          errorMsg = typeof errJson.detail === 'string' ? errJson.detail : JSON.stringify(errJson.detail);
        }
      } catch {
        // use fallback message
      }
      throw new Error(errorMsg);
    }

    const data: LoginResponse = await response.json();
    if (data && data.access_token) {
      setAuthToken(data.access_token);
    }
    return data;
  },

  /**
   * Fetches the profile of the currently authenticated user for session restoration.
   */
  async getCurrentUser(): Promise<User> {
    return await request<User>('/auth/me');
  },

  /**
   * Updates current user profile on the server.
   */
  async updateProfile(data: { full_name?: string; password?: string }): Promise<User> {
    return await request<User>('/auth/me', {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  },

  /**
   * Clears the current session and JWT token.
   */
  logout() {
    removeAuthToken();
  },

  /**
   * Checks if an authentication token is currently present.
   */
  isAuthenticated(): boolean {
    return Boolean(getAuthToken());
  },

  getToken(): string | null {
    return getAuthToken();
  }
};

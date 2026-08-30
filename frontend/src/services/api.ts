// Core API Client with JWT Bearer Token management and error propagation

const API_BASE_URL = '/api';

export const getAuthToken = (): string | null => {
  return localStorage.getItem('nexus_auth_token');
};

export const setAuthToken = (token: string) => {
  localStorage.setItem('nexus_auth_token', token);
};

export const removeAuthToken = () => {
  localStorage.removeItem('nexus_auth_token');
  window.dispatchEvent(new CustomEvent('nexus:auth_cleared'));
};

export const getSelectedModel = (): string => {
  return localStorage.getItem('nexus_pref_ai_model') || 'gemini';
};

export const setSelectedModel = (model: string) => {
  localStorage.setItem('nexus_pref_ai_model', model);
  window.dispatchEvent(new CustomEvent('nexus:model_changed', { detail: { model } }));
};

interface RequestOptions extends RequestInit {
  params?: Record<string, string | number | boolean | undefined | null>;
}

export async function request<T>(endpoint: string, options: RequestOptions = {}): Promise<T> {
  const { params, headers, ...customConfig } = options;
  
  let url = `${API_BASE_URL}${endpoint.startsWith('/') ? endpoint : `/${endpoint}`}`;
  
  if (params) {
    const searchParams = new URLSearchParams();
    Object.entries(params).forEach(([key, value]) => {
      if (value !== undefined && value !== null) {
        searchParams.append(key, String(value));
      }
    });
    const queryString = searchParams.toString();
    if (queryString) {
      url += `?${queryString}`;
    }
  }

  const token = getAuthToken();
  const prefModel = getSelectedModel();
  const defaultHeaders: Record<string, string> = {};
  if (!(customConfig.body instanceof FormData)) {
    defaultHeaders['Content-Type'] = 'application/json';
  }

  if (token) {
    defaultHeaders['Authorization'] = `Bearer ${token}`;
  }

  if (prefModel) {
    defaultHeaders['X-AI-Model'] = prefModel;
  }

  const config: RequestInit = {
    ...customConfig,
    headers: {
      ...defaultHeaders,
      ...headers,
    },
  };

  try {
    const response = await fetch(url, config);

    // If 401 Unauthorized, clear stored invalid token and notify auth state
    if (response.status === 401 && !endpoint.includes('/auth/login') && !endpoint.includes('/auth/register')) {
      removeAuthToken();
    }

    if (!response.ok) {
      let errorMsg = `HTTP Error ${response.status}: ${response.statusText}`;
      try {
        const errJson = await response.json();
        if (errJson && errJson.detail) {
          if (typeof errJson.detail === 'string') {
            errorMsg = errJson.detail;
          } else if (Array.isArray(errJson.detail)) {
            errorMsg = errJson.detail
              .map((d: any) => {
                const field = Array.isArray(d.loc) ? d.loc[d.loc.length - 1] : '';
                return `${field ? field + ': ' : ''}${d.msg || d.message || JSON.stringify(d)}`;
              })
              .join('; ');
          } else {
            errorMsg = JSON.stringify(errJson.detail);
          }
        }
      } catch {
        // use status text fallback
      }
      throw new Error(errorMsg);
    }
    
    // Return empty object if 204 No Content
    if (response.status === 204) {
      return {} as T;
    }
    
    return await response.json();
  } catch (error) {
    console.warn(`[API Call failed: ${url}]`, error);
    throw error;
  }
}

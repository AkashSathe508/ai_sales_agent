import apiClient from './api';

export const authService = {
  async register(payload) {
    return apiClient.post('/api/v1/auth/register', payload);
  },

  async login(payload) {
    return apiClient.post('/api/v1/auth/login', payload);
  },

  async refresh() {
    return apiClient.post('/api/v1/auth/refresh', {});
  },

  async logout() {
    return apiClient.post('/api/v1/auth/logout', {});
  },

  async getMe() {
    return apiClient.get('/api/v1/auth/me');
  },

  async updateMe(payload) {
    return apiClient.patch('/api/v1/auth/me', payload);
  },

  async changePassword(payload) {
    return apiClient.post('/api/v1/auth/change-password', payload);
  },

  async inviteUser(payload) {
    return apiClient.post('/api/v1/auth/users', payload);
  },
};

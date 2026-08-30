import { request } from './api';
import { ManagerDashboardData } from '../types/crm';

export interface OrgMember {
  id: number;
  full_name: string;
  email: string;
  role: string;
  team_id?: number | null;
  team_name?: string;
  is_active: boolean;
}

export interface OrgTeam {
  id: number;
  name: string;
  description?: string;
  manager_id?: number | null;
  member_count?: number;
}

export const managerService = {
  async getDashboardData(teamId?: number): Promise<ManagerDashboardData> {
    return await request<ManagerDashboardData>('/manager/dashboard', {
      params: teamId ? { team_id: teamId } : undefined,
    });
  },

  async getMembers(): Promise<OrgMember[]> {
    try {
      return await request<OrgMember[]>('/orgs/members');
    } catch {
      return [];
    }
  },

  async getTeams(): Promise<OrgTeam[]> {
    try {
      return await request<OrgTeam[]>('/orgs/teams');
    } catch {
      return [];
    }
  },
};

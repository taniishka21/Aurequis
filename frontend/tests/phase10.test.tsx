import { render, screen, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { vi } from 'vitest';
import { AuthProvider } from '../src/hooks/useAuth';
import { ResearchProvider } from '../src/hooks/useResearch';
import { SettingsAboutPage } from '../src/pages/SettingsAboutPage';
import { DashboardPage } from '../src/pages/DashboardPage';
import { apiClient } from '../src/services/api';

describe('Phase 10 Component Tests', () => {
  it('renders SettingsAboutPage and handles saving persistent parameters', async () => {
    vi.spyOn(apiClient, 'get').mockResolvedValueOnce({
      data: {
        status: 'healthy',
        service: 'AUREQIS',
        version: '1.0.0',
        environment: 'development',
        database: { connected: true, dialect: 'sqlite' },
        disclaimer: 'Academic prototype',
        timestamp: new Date().toISOString(),
      },
    });

    render(
      <MemoryRouter>
        <AuthProvider>
          <ResearchProvider>
            <SettingsAboutPage />
          </ResearchProvider>
        </AuthProvider>
      </MemoryRouter>
    );

    expect(screen.getByText(/Settings & Academic Provenance/i)).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: /Persistent Simulation Defaults/i })).toBeInTheDocument();

    const saveBtn = screen.getByRole('button', { name: /Save Preferences/i });
    fireEvent.click(saveBtn);
  });

  it('renders DashboardPage empty state when no datasets exist', async () => {
    vi.spyOn(apiClient, 'get').mockImplementation((url: string) => {
      if (url.includes('/api/data/datasets')) {
        return Promise.resolve({ data: [] });
      }
      return Promise.resolve({
        data: {
          dataset_count: 0,
          model_count: 0,
          active_model: null,
          latest_prediction: null,
          latest_risk: null,
          recent_analyses: [],
        },
      });
    });

    render(
      <MemoryRouter>
        <AuthProvider>
          <ResearchProvider>
            <DashboardPage />
          </ResearchProvider>
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText(/No Validated Market Dataset Loaded/i)).toBeInTheDocument();
  });
});

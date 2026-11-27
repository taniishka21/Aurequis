import { render, screen, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { vi } from 'vitest';
import { AuthProvider } from '../src/hooks/useAuth';
import { ResearchProvider } from '../src/hooks/useResearch';
import { LandingPage } from '../src/pages/LandingPage';
import { AuthPage } from '../src/pages/AuthPage';
import { apiClient } from '../src/services/api';

describe('Phase 2 UI & Auth Shell', () => {
  it('renders LandingPage with core research question and disclaimer', async () => {
    vi.spyOn(apiClient, 'get').mockResolvedValueOnce({
      data: {
        status: 'healthy',
        service: 'AUREQIS',
        version: '1.0.0',
        environment: 'test',
        database: { connected: true, dialect: 'sqlite' },
        disclaimer: 'Academic research prototype',
        timestamp: new Date().toISOString(),
      },
    });

    render(
      <MemoryRouter>
        <LandingPage />
      </MemoryRouter>
    );

    expect(screen.getByText('AUREQIS')).toBeInTheDocument();
    expect(screen.getByText(/Core Research Question/i)).toBeInTheDocument();
    expect(await screen.findByText(/API ONLINE/i)).toBeInTheDocument();
  });

  it('validates AuthPage login form before submitting', async () => {
    render(
      <MemoryRouter>
        <AuthProvider>
          <ResearchProvider>
            <AuthPage />
          </ResearchProvider>
        </AuthProvider>
      </MemoryRouter>
    );

    const submitBtn = screen.getByRole('button', { name: /Authenticate & Enter Terminal/i });
    fireEvent.click(submitBtn);
    expect(await screen.findByText(/valid email address/i)).toBeInTheDocument();
  });
});

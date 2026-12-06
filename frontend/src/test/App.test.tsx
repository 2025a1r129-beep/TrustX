import { render, screen, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import { AuthProvider } from '../context/AuthContext';
import { LandingPage } from '../pages/LandingPage';
import { AuthPage } from '../pages/AuthPage';
import { VerdictBadge, SignalBars } from '../components/UI';

describe('TRUSTX AI Frontend Components & Pages', () => {
  it('renders LandingPage with key platform capabilities', () => {
    render(
      <AuthProvider>
        <MemoryRouter>
          <LandingPage />
        </MemoryRouter>
      </AuthProvider>,
    );
    expect(screen.getAllByText(/TRUSTX AI/i).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(/Review Mafia Network Explorer/i)).toBeInTheDocument();
    expect(screen.getByText(/Review Burst Intelligence/i)).toBeInTheDocument();
  });

  it('toggles login and registration tabs and auto-fills demo account', () => {
    render(
      <AuthProvider>
        <MemoryRouter>
          <AuthPage />
        </MemoryRouter>
      </AuthProvider>,
    );
    fireEvent.click(screen.getByRole('button', { name: /Register/i }));
    expect(screen.getByPlaceholderText(/Maya Chen/i)).toBeInTheDocument();

    fireEvent.click(screen.getByText(/Demo Admin/i));
    expect(screen.getByDisplayValue('admin@trustx.ai')).toBeInTheDocument();
  });

  it('renders VerdictBadge and SignalBars accurately', () => {
    render(
      <div>
        <VerdictBadge verdict="suspicious" />
        <VerdictBadge verdict="inconclusive" />
        <VerdictBadge verdict="likely_genuine" />
        <SignalBars
          signals={[
            {
              signal: 'text',
              raw_score: 0.82,
              weight: 0.25,
              weighted_contribution: 20.5,
              calibrated: true,
              explanation: 'Calibrated text risk score 0.82',
            },
          ]}
        />
      </div>,
    );
    expect(screen.getByText(/Suspicious/i)).toBeInTheDocument();
    expect(screen.getByText(/Inconclusive/i)).toBeInTheDocument();
    expect(screen.getByText(/Likely Genuine/i)).toBeInTheDocument();
    expect(screen.getByText(/Calibrated text risk score 0.82/i)).toBeInTheDocument();
  });
});

import React, { createContext, useContext, useState } from 'react';
import type { DatasetSummary } from '../types/api';

export interface ToastItem {
  id: string;
  type: 'success' | 'error' | 'warning' | 'info';
  message: string;
}

interface ResearchContextValue {
  selectedDataset: DatasetSummary | null;
  setSelectedDataset: (ds: DatasetSummary | null) => void;
  selectedSymbol: string;
  setSelectedSymbol: (symbol: string) => void;
  selectedModelId: number | null;
  setSelectedModelId: (id: number | null) => void;
  latestPredictionId: number | null;
  setLatestPredictionId: (id: number | null) => void;
  defaultCostsBps: number;
  setDefaultCostsBps: (bps: number) => void;
  defaultSlippageBps: number;
  setDefaultSlippageBps: (bps: number) => void;
  toasts: ToastItem[];
  notify: (type: ToastItem['type'], message: string) => void;
  dismissToast: (id: string) => void;
}

const ResearchContext = createContext<ResearchContextValue | undefined>(undefined);

export const ResearchProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [selectedDataset, setSelectedDataset] = useState<DatasetSummary | null>(null);
  const [selectedSymbol, setSelectedSymbol] = useState<string>('');
  const [selectedModelId, setSelectedModelId] = useState<number | null>(null);
  const [latestPredictionId, setLatestPredictionId] = useState<number | null>(null);
  const [defaultCostsBps, setDefaultCostsBps] = useState<number>(() => {
    const saved = localStorage.getItem('aureqis_cost_bps');
    return saved ? Number(saved) : 10;
  });
  const [defaultSlippageBps, setDefaultSlippageBps] = useState<number>(() => {
    const saved = localStorage.getItem('aureqis_slippage_bps');
    return saved ? Number(saved) : 5;
  });
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const dismissToast = (id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  };

  const notify = (type: ToastItem['type'], message: string) => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
    setToasts((prev) => [...prev.slice(-3), { id, type, message }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 5000);
  };

  const handleSetDataset = (ds: DatasetSummary | null) => {
    setSelectedDataset(ds);
    if (ds && (!selectedSymbol || !ds.symbols_json.includes(selectedSymbol))) {
      setSelectedSymbol(ds.symbol);
    }
  };

  return (
    <ResearchContext.Provider
      value={{
        selectedDataset,
        setSelectedDataset: handleSetDataset,
        selectedSymbol,
        setSelectedSymbol,
        selectedModelId,
        setSelectedModelId,
        latestPredictionId,
        setLatestPredictionId,
        defaultCostsBps,
        setDefaultCostsBps: (bps: number) => {
          localStorage.setItem('aureqis_cost_bps', String(bps));
          setDefaultCostsBps(bps);
        },
        defaultSlippageBps,
        setDefaultSlippageBps: (bps: number) => {
          localStorage.setItem('aureqis_slippage_bps', String(bps));
          setDefaultSlippageBps(bps);
        },
        toasts,
        notify,
        dismissToast,
      }}
    >
      {children}
    </ResearchContext.Provider>
  );
};

export function useResearch(): ResearchContextValue {
  const ctx = useContext(ResearchContext);
  if (!ctx) {
    throw new Error('useResearch must be used inside ResearchProvider');
  }
  return ctx;
}

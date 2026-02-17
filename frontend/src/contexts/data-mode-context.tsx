'use client';

import { createContext, useContext, useState, useEffect, ReactNode } from 'react';

type DataMode = 'demo' | 'real';

interface DataModeContextType {
    mode: DataMode;
    toggleMode: () => void;
    setMode: (mode: DataMode) => void;
    isDemo: boolean;
    isReal: boolean;
}

const DataModeContext = createContext<DataModeContextType | undefined>(undefined);

const STORAGE_KEY = 'boq-data-mode';

export function DataModeProvider({ children }: { children: ReactNode }) {
    const [mode, setModeState] = useState<DataMode>('demo'); // Default: demo
    const [mounted, setMounted] = useState(false);

    // Load from localStorage on mount (client-side only)
    useEffect(() => {
        const stored = localStorage.getItem(STORAGE_KEY) as DataMode;
        if (stored === 'demo' || stored === 'real') {
            setModeState(stored);
        }
        setMounted(true);
    }, []);

    // Save to localStorage on change
    useEffect(() => {
        if (mounted) {
            localStorage.setItem(STORAGE_KEY, mode);
        }
    }, [mode, mounted]);

    const toggleMode = () => {
        setModeState(prev => prev === 'demo' ? 'real' : 'demo');
    };

    const setMode = (newMode: DataMode) => {
        setModeState(newMode);
    };

    const value = {
        mode,
        toggleMode,
        setMode,
        isDemo: mode === 'demo',
        isReal: mode === 'real'
    };

    // Always provide context to prevent "used outside provider" errors
    // The mode will be 'demo' by default until localStorage is read on client
    return (
        <DataModeContext.Provider value={value}>
            {children}
        </DataModeContext.Provider>
    );
}

export function useDataMode() {
    const context = useContext(DataModeContext);
    if (!context) {
        throw new Error('useDataMode must be used within DataModeProvider');
    }
    return context;
}

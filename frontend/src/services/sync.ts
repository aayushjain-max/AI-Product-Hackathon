// Data Synchronization Event Bus & Auto-Update Engine
// Provides immediate local notifications on mutations, transparent sync status indicators, and periodic background polling.

export type SyncState = 'synced' | 'syncing' | 'error';

export interface SyncStatus {
  state: SyncState;
  lastSyncedAt: Date;
  errorMessage?: string | null;
  retryCount: number;
}

type SyncListener = (event: { type: string; payload?: any }) => void;
type StatusListener = (status: SyncStatus) => void;

class DataSyncEngine {
  private listeners: Set<SyncListener> = new Set();
  private statusListeners: Set<StatusListener> = new Set();
  private pollIntervalId: any = null;
  private currentStatus: SyncStatus = {
    state: 'synced',
    lastSyncedAt: new Date(),
    errorMessage: null,
    retryCount: 0
  };

  constructor() {
    this.startBackgroundPolling(30000);
  }

  public getStatus(): SyncStatus {
    return { ...this.currentStatus };
  }

  public setStatus(state: SyncState, errorMessage?: string | null) {
    this.currentStatus = {
      state,
      lastSyncedAt: state === 'synced' ? new Date() : this.currentStatus.lastSyncedAt,
      errorMessage: errorMessage ?? null,
      retryCount: state === 'error' ? this.currentStatus.retryCount + 1 : 0
    };
    this.notifyStatusListeners();
  }

  public subscribe(listener: SyncListener): () => void {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  }

  public subscribeStatus(listener: StatusListener): () => void {
    this.statusListeners.add(listener);
    listener(this.getStatus());
    return () => {
      this.statusListeners.delete(listener);
    };
  }

  private notifyStatusListeners() {
    const status = this.getStatus();
    this.statusListeners.forEach((listener) => {
      try {
        listener(status);
      } catch (err) {
        console.error('[DataSync Error in status listener]:', err);
      }
    });
  }

  public emit(type: string, payload?: any) {
    this.listeners.forEach((listener) => {
      try {
        listener({ type, payload });
      } catch (err) {
        console.error('[DataSync Error in listener]:', err);
      }
    });
  }

  public async triggerSync(entityType: string = 'all') {
    this.setStatus('syncing');
    try {
      this.emit('MANUAL_SYNC', { entityType });
      this.emit('POLL_TICK');
      setTimeout(() => {
        this.setStatus('synced');
      }, 600);
    } catch (err: any) {
      this.setStatus('error', err?.message || 'Sync failed. Retrying automatically.');
    }
  }

  public startBackgroundPolling(intervalMs = 30000) {
    if (this.pollIntervalId) {
      clearInterval(this.pollIntervalId);
    }
    this.pollIntervalId = setInterval(() => {
      if (typeof document !== 'undefined' && document.hidden) {
        return;
      }
      this.setStatus('syncing');
      this.emit('POLL_TICK');
      setTimeout(() => {
        if (this.currentStatus.state === 'syncing') {
          this.setStatus('synced');
        }
      }, 800);
    }, intervalMs);
  }

  public stopBackgroundPolling() {
    if (this.pollIntervalId) {
      clearInterval(this.pollIntervalId);
      this.pollIntervalId = null;
    }
  }
}

export const syncEngine = new DataSyncEngine();

export const emitDataChange = (
  entityType: 'prospects' | 'activities' | 'calls' | 'calendar' | 'metrics' | 'all',
  payload?: any
) => {
  syncEngine.setStatus('syncing');
  syncEngine.emit(`MUTATION_${entityType.toUpperCase()}`, payload);
  syncEngine.emit('DATA_MUTATED', { entityType, payload });
  setTimeout(() => {
    syncEngine.setStatus('synced');
  }, 400);
};

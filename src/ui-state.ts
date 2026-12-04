import { scenarios, type SimInputs } from './simulation';
import type { Mode, View } from './shell';

export interface UiState {
  mode: Mode;
  model: 'assembly' | 'vehicle';
  view: View;
  selected: string;
  scenario: string;
  exploded: number;
  labels: boolean;
  running: boolean;
  playback: number;
  hidden: string[];
  isolated: string | null;
  related: boolean;
  query: string;
  folded: Set<string>;
  inputs: SimInputs;
  drawer: 'outline' | null;
}

export function initialUiState(): UiState {
  const scenario = scenarios.find((item) => item.id === 'acceleration')!;
  return {
    mode: 'assembly',
    model: 'assembly',
    view: 'cutaway',
    selected: 'assembly',
    scenario: scenario.id,
    exploded: 0,
    labels: true,
    running: false,
    playback: 1,
    hidden: [],
    isolated: null,
    related: false,
    query: '',
    folded: new Set(['vehicle']),
    inputs: { ...scenario.inputs },
    drawer: null,
  };
}

export function stateForMode(state: UiState, mode: Mode): UiState {
  return {
    ...state,
    mode,
    model: mode === 'vehicle' ? 'vehicle' : 'assembly',
    view: 'cutaway',
    selected: mode === 'vehicle' ? 'engine' : 'assembly',
    exploded: 0,
    running: false,
    hidden: [],
    isolated: null,
    related: false,
    query: '',
    folded: new Set(mode === 'vehicle' ? ['rear', 'clutch'] : ['vehicle']),
    drawer: null,
  };
}

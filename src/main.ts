import './style.css';
import { LitElement, html, nothing, type PropertyValues } from 'lit';
import { catalog } from './catalog';
import { dialogContent, dialogTitles, type DialogId } from './dialog-content';
import { action, footer, header, modes, pageHeading, type Mode, type View } from './shell';
import { initialFrame, scenarios, stepSimulation, type SimFrame } from './simulation';
import { initialUiState, stateForMode, type UiState } from './ui-state';
import { AtlasViewport } from './viewport';

function isView(value: string | null | undefined): value is View {
  return value === 'assembled' || value === 'cutaway' || value === 'transparent';
}

function isModel(value: string | null | undefined): value is UiState['model'] {
  return value === 'assembly' || value === 'vehicle';
}

class AtlasApp extends LitElement {
  static override properties = {
    state: { state: true },
    telemetry: { state: true },
    openDialog: { state: true },
    announcement: { state: true },
  };
  declare private state: UiState;
  declare private telemetry: SimFrame;
  declare private openDialog: DialogId | null;
  declare private announcement: string;
  private frame = initialFrame();
  private events?: AbortController;
  private animation = 0;
  private lastUpdate = 0;
  private lastReport = 0;

  constructor() {
    super();
    this.state = initialUiState();
    this.telemetry = this.frame;
    this.openDialog = null;
    this.announcement = '';
  }

  protected override createRenderRoot() {
    return this;
  }

  override connectedCallback() {
    super.connectedCallback();
    this.events = new AbortController();
    const options = { signal: this.events.signal };
    this.addEventListener('click', this.onClick, options);
    this.addEventListener('input', this.onInput, options);
    this.addEventListener('change', this.onChange, options);
    this.addEventListener('atlas-part', this.onScenePart, options);
    document.addEventListener('keydown', this.onKeyDown, options);
    document.addEventListener('pointerdown', this.onPointerDown, options);
    window.addEventListener('hashchange', this.restoreLink, options);
    window.addEventListener('pagehide', this.onPageHide, options);
    this.restoreLink();
  }

  override disconnectedCallback() {
    this.events?.abort();
    this.stopAnimation();
    super.disconnectedCallback();
  }

  private get viewport() {
    const viewport = this.querySelector('atlas-viewport');
    return viewport instanceof AtlasViewport ? viewport : null;
  }

  private get dialog() {
    return this.querySelector<HTMLDialogElement>('#dialog');
  }

  protected override updated(changed: PropertyValues) {
    if (changed.has('state')) this.syncLink();
    if (!changed.has('openDialog')) return;
    const dialog = this.dialog;
    if (!dialog) return;
    if (this.openDialog) {
      if (!dialog.open) dialog.showModal();
      dialog.scrollTop = 0;
    } else if (dialog.open) {
      dialog.close();
    }
  }

  private setState(next: UiState) {
    const wasPlaying = this.state.running;
    this.state = next;
    if (wasPlaying === next.running) return;
    if (next.running) {
      this.lastUpdate = performance.now();
      this.animation = requestAnimationFrame(this.tick);
    } else {
      this.stopAnimation();
      this.publishTelemetry();
    }
  }

  private patch(changes: Partial<UiState>) {
    this.setState({ ...this.state, ...changes });
  }

  private syncLink() {
    const { mode, model, selected, view, scenario } = this.state;
    const params = new URLSearchParams({ mode, model, part: selected, view });
    if (mode === 'simulation') params.set('scenario', scenario);
    const hash = `#${params}`;
    if (hash !== location.hash) history.replaceState(null, '', hash);
  }

  private restoreLink = () => {
    const params = new URLSearchParams(location.hash.slice(1));
    const mode = modes.find((item) => item.id === params.get('mode'));
    let next = mode ? stateForMode(this.state, mode.id) : this.state;
    const scenario = scenarios.find((item) => item.id === params.get('scenario'));
    if (scenario && next.mode === 'simulation')
      next = { ...next, scenario: scenario.id, inputs: { ...scenario.inputs } };
    const part = catalog.get(params.get('part') ?? '');
    if (part) {
      const folded = new Set(next.folded);
      folded.delete(part.group);
      const model = part.group === 'vehicle' ? 'vehicle' : next.mode === 'simulation' ? next.model : 'assembly';
      next = { ...next, selected: part.id, model, folded };
    }
    const model = params.get('model');
    const view = params.get('view');
    if (isModel(model)) next = { ...next, model };
    if (isView(view)) next = { ...next, view };
    this.setState(next);
    if (mode) this.resetSimulation();
  };

  private changeMode(mode: Mode) {
    this.setState(stateForMode(this.state, mode));
    this.resetSimulation();
    void this.afterViewportUpdate((viewport) => viewport.resetView());
  }

  private selectPart(id: string) {
    const part = catalog.get(id);
    if (!part) return;
    this.openDialog = null;
    const model = part.group === 'vehicle' ? 'vehicle' : 'assembly';
    let next = this.state;
    if (next.mode !== 'simulation' && next.mode !== model) {
      next = { ...stateForMode(next, model), query: next.query };
      this.resetSimulation();
    }
    const reveal = new Set([id, 'assembly']);
    if (part.group === 'clutch') reveal.add('clutch');
    if (id === 'friction-disc' || id === 'steel-disc') reveal.add('clutch-pack');
    const folded = new Set(next.folded);
    folded.delete(part.group);
    this.setState({
      ...next,
      selected: id,
      model,
      drawer: null,
      isolated: null,
      related: false,
      hidden: next.hidden.filter((item) => !reveal.has(item)),
      folded,
    });
    this.announcement = part.name;
    void this.afterViewportUpdate((viewport) => viewport.focusPart(id));
  }

  private setScenario(id: string, closeDrawer: boolean) {
    const scenario = scenarios.find((item) => item.id === id);
    if (!scenario) return;
    this.patch({
      scenario: scenario.id,
      inputs: { ...scenario.inputs },
      drawer: closeDrawer ? null : this.state.drawer,
    });
    this.resetSimulation();
  }

  private resetSimulation() {
    this.frame = initialFrame();
    this.viewport?.setFrame(this.frame);
    this.publishTelemetry();
  }

  private publishTelemetry(now = performance.now()) {
    this.telemetry = this.frame;
    this.lastReport = now;
  }

  private advance(seconds: number) {
    this.frame = stepSimulation(this.frame, this.state.inputs, seconds, this.state.scenario);
    this.viewport?.setFrame(this.frame);
  }

  private tick = (now: number) => {
    if (!this.isConnected || !this.state.running) return;
    if (!document.hidden) {
      this.advance(Math.min((now - this.lastUpdate) / 1000, 0.1) * this.state.playback);
      if (now - this.lastReport > 180) this.publishTelemetry(now);
    }
    this.lastUpdate = now;
    this.animation = requestAnimationFrame(this.tick);
  };

  private stopAnimation() {
    cancelAnimationFrame(this.animation);
    this.animation = 0;
  }

  private async afterViewportUpdate(action: (viewport: AtlasViewport) => void) {
    await this.updateComplete;
    const viewport = this.viewport;
    if (!viewport || !this.isConnected) return;
    await viewport.updateComplete;
    if (this.isConnected) action(viewport);
  }

  private async setDrawer(open: boolean) {
    this.patch({ drawer: open ? 'outline' : null });
    await this.updateComplete;
    const selector = open ? '#outline button' : '.mobile-tools [data-action=outline]';
    this.querySelector<HTMLElement>(selector)?.focus({ preventScroll: true });
  }

  private async handleAction(id: string) {
    const state = this.state;
    switch (id) {
      case 'fullscreen':
        try {
          if (document.fullscreenElement) await document.exitFullscreen();
          else await document.documentElement.requestFullscreen();
        } catch {
          this.openDialog = 'fullscreen';
        }
        break;
      case 'help':
      case 'vehicle-info':
      case 'sources':
      case 'sim-settings':
        this.openDialog = id;
        break;
      case 'close-dialog':
        this.openDialog = null;
        break;
      case 'outline':
        await this.setDrawer(true);
        break;
      case 'close-drawer':
        await this.setDrawer(false);
        break;
      case 'inspector':
        this.querySelector('#inspector')?.scrollIntoView({ block: 'start', behavior: 'instant' });
        break;
      case 'reset-view':
        this.viewport?.resetView();
        break;
      case 'zoom-in':
      case 'zoom-out':
        this.viewport?.zoom(id === 'zoom-in' ? 1.22 : 1 / 1.22);
        break;
      case 'related':
        this.patch({ related: !state.related });
        break;
      case 'isolate': {
        const isolated = state.isolated ? null : state.selected;
        this.patch({ isolated, hidden: state.hidden.filter((item) => item !== state.selected) });
        await this.afterViewportUpdate((viewport) => {
          if (isolated) viewport.focusPart(isolated);
          else viewport.resetView();
        });
        break;
      }
      case 'hide-part': {
        const hidden = state.hidden.includes(state.selected)
          ? state.hidden.filter((item) => item !== state.selected)
          : [...state.hidden, state.selected];
        this.patch({ hidden, isolated: null });
        break;
      }
      case 'show-all':
        this.patch({ hidden: [], isolated: null });
        break;
      case 'play':
        this.patch({ running: !state.running });
        break;
      case 'step':
        this.patch({ running: false });
        this.advance(0.12 * state.playback);
        this.publishTelemetry();
        break;
    }
  }

  private onClick = (event: MouseEvent) => {
    if (!(event.target instanceof Element)) return;
    const button = event.target.closest('button');
    if (!button) return;
    const { mode, part, fold, scenario, view, action: id, model } = button.dataset;
    if (id) {
      void this.handleAction(id);
    } else if (mode) {
      const target = modes.find((item) => item.id === mode);
      if (target) this.changeMode(target.id);
    } else if (part) {
      this.selectPart(part);
    } else if (fold) {
      const folded = new Set(this.state.folded);
      if (folded.has(fold)) folded.delete(fold);
      else folded.add(fold);
      this.patch({ folded });
    } else if (scenario) {
      this.setScenario(scenario, true);
    } else if (isModel(model)) {
      this.patch({ model, selected: 'assembly', isolated: null, related: false });
      void this.afterViewportUpdate((viewport) => viewport.resetView());
    } else if (isView(view)) {
      this.patch({ view, exploded: view === 'assembled' ? 0 : this.state.exploded });
    }
  };

  private onInput = (event: Event) => {
    if (!(event.target instanceof HTMLInputElement)) return;
    const input = event.target;
    if (input.id === 'part-search') {
      this.patch({ query: input.value });
      return;
    }
    const value = Number(input.value);
    const key = input.dataset.range;
    if (key === 'explode') this.patch({ exploded: value / 100 });
    if (key === 'throttle' || key === 'grip' || key === 'manual')
      this.patch({ inputs: { ...this.state.inputs, [key]: value / 100 } });
    if (key === 'speed' || key === 'steering') this.patch({ inputs: { ...this.state.inputs, [key]: value } });
  };

  private onChange = (event: Event) => {
    const target = event.target;
    if (target instanceof HTMLInputElement) {
      if (target.dataset.check === 'labels') this.patch({ labels: target.checked });
      if (target.dataset.check === 'manual')
        this.patch({ inputs: { ...this.state.inputs, manual: target.checked ? 0 : null } });
    } else if (target instanceof HTMLSelectElement) {
      if (target.id === 'playback') this.patch({ playback: Number(target.value) });
      if (target.id === 'settings-preset' || target.id === 'scenario-select') this.setScenario(target.value, false);
    }
  };

  private onScenePart = (event: Event) => {
    if (event instanceof CustomEvent && typeof event.detail === 'string') this.selectPart(event.detail);
  };

  private onKeyDown = (event: KeyboardEvent) => {
    if (event.key === 'Escape' && this.state.drawer) void this.setDrawer(false);
  };

  private onPointerDown = (event: PointerEvent) => {
    if (!this.state.drawer || !(event.target instanceof Element)) return;
    if (!event.target.closest('#outline, [data-action=outline]')) this.patch({ drawer: null });
  };

  private onPageHide = (event: PageTransitionEvent) => {
    if (event.persisted) return;
    this.events?.abort();
    this.stopAnimation();
    this.viewport?.release();
  };

  private onDialogClose = () => {
    if (!this.dialog?.open) this.openDialog = null;
  };

  protected override render() {
    const state = this.state;
    return html`${header(state.mode)}
      <main>
        ${pageHeading(state.mode)}
        <div class="mobile-tools">
          ${action('outline', 'menu', 'Навигатор')}${action('inspector', 'info', 'Инспектор')}
        </div>
        <div class="workspace" id="workspace">
          <atlas-outline
            class="outline rail ${state.drawer === 'outline' ? 'drawer-open' : ''}"
            id="outline"
            role="complementary"
            aria-label="Навигатор"
            .state=${state}
          ></atlas-outline>
          <atlas-viewport
            class="stage-column"
            role="region"
            aria-label="Интерактивная модель"
            .state=${state}
          ></atlas-viewport>
          <atlas-inspector
            class="inspector rail"
            id="inspector"
            role="complementary"
            aria-label="Инспектор"
            .state=${state}
            .frame=${this.telemetry}
          ></atlas-inspector>
        </div>
        ${footer()}
      </main>
      <dialog id="dialog" aria-labelledby="dialog-title" @close=${this.onDialogClose}>
        <div class="dialog-head">
          <h2 id="dialog-title">${this.openDialog ? dialogTitles[this.openDialog] : nothing}</h2>
          ${action('close-dialog', 'close', 'Закрыть', true)}
        </div>
        <div id="dialog-body">${this.openDialog ? dialogContent(this.openDialog, state) : nothing}</div>
      </dialog>
      <div id="announcement" class="sr-only" role="status">${this.announcement}</div>`;
  }
}

customElements.define('atlas-app', AtlasApp);

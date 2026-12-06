import exteriorPoster from '../public/inspection/exterior.jpg' with { type: 'file' };
import { LitElement, html, nothing, type PropertyValues } from 'lit';
import { catalog } from './catalog';
import { controls } from './controls';
import { icon } from './icons';
import { createAtlasScene, type AtlasScene } from './scene';
import { action } from './shell';
import type { SimFrame } from './simulation';
import type { UiState } from './ui-state';

function caption(state: UiState) {
  if (state.model === 'vehicle') return 'Компоновка трансмиссии';
  if (state.isolated) return 'Изолированная деталь';
  if (state.view === 'cutaway') return 'Разрез агрегата';
  return state.view === 'assembled' ? 'Агрегат в сборе' : 'Прозрачный корпус';
}

function legend(state: UiState) {
  if (state.model === 'vehicle' && state.mode !== 'assembly') {
    return html`<span
      id="view-scale"
      title="Движение маркеров показывает направление потока мощности, размер — относительную нагрузку. Вращение вала сохраняется и без маркеров."
      ><span class="flow-key"
        ><b>Поток момента</b><span><i></i>Передняя ось</span><span><i class="rear-flow"></i>Задняя ось</span></span
      ></span
    >`;
  }
  if (state.model === 'assembly' && state.mode === 'simulation') {
    return html`<span
      id="view-scale"
      title="Пятно контакта и реакции опор показаны условно. Цвет обозначает направление нагрузки."
      ><span class="flow-key"
        ><b>Нагрузка</b><span><i class="rear-flow"></i>Тяга</span><span><i></i>Обратный момент</span></span
      ></span
    >`;
  }
  return html`<span id="view-scale">Геометрия схематична</span>`;
}

function sceneChanged(previous: UiState | undefined, state: UiState) {
  return (
    !previous ||
    previous.mode !== state.mode ||
    previous.model !== state.model ||
    previous.view !== state.view ||
    previous.selected !== state.selected ||
    previous.exploded !== state.exploded ||
    previous.hidden !== state.hidden ||
    previous.isolated !== state.isolated ||
    previous.related !== state.related ||
    previous.labels !== state.labels
  );
}

export class AtlasViewport extends LitElement {
  static override properties = { state: { attribute: false }, initializationFailed: { state: true } };
  declare state: UiState;
  declare private initializationFailed: boolean;
  private scene?: AtlasScene;
  private initializing = false;
  private latestFrame?: SimFrame;
  private pendingPose?: { id?: string };

  constructor() {
    super();
    this.initializationFailed = false;
  }

  protected override createRenderRoot() {
    return this;
  }

  override connectedCallback() {
    super.connectedCallback();
    void this.updateComplete.then(() => this.mountScene());
  }

  override disconnectedCallback() {
    this.release();
    super.disconnectedCallback();
  }

  protected override updated(changed: PropertyValues<this>) {
    if (changed.has('state') && sceneChanged(changed.get('state'), this.state)) this.applySceneState();
  }

  private async mountScene() {
    const surface = this.querySelector<HTMLElement>('#scene');
    if (!surface || !this.isConnected || this.initializing || this.scene) return;
    this.initializing = true;
    this.initializationFailed = false;
    delete surface.dataset.ready;
    delete surface.dataset.renderer;
    try {
      const scene = await createAtlasScene(
        surface,
        (id) => {
          this.dispatchEvent(new CustomEvent('atlas-part', { detail: id, bubbles: true, composed: true }));
        },
        () => {
          this.release();
          surface.replaceChildren();
          surface.dataset.ready = 'unavailable';
          this.initializationFailed = true;
        },
      );
      if (!this.isConnected || this.initializationFailed) {
        scene.dispose();
        return;
      }
      this.scene = scene;
      this.applySceneState();
      if (this.latestFrame) scene.animate(this.latestFrame);
      const pose = this.pendingPose;
      this.pendingPose = undefined;
      if (pose?.id) scene.focus(pose.id);
      else if (pose) scene.resetView();
    } catch (error) {
      surface.replaceChildren();
      surface.dataset.ready = 'unavailable';
      this.initializationFailed = true;
      console.error('Could not initialize the atlas viewport', error);
    } finally {
      this.initializing = false;
    }
  }

  private applySceneState() {
    if (!this.scene) return;
    const state = this.state;
    const related = state.related ? (catalog.get(state.selected)?.related ?? []) : [];
    const highlighted = new Set(
      related.map((id) => {
        const part = catalog.get(id);
        if (state.model !== 'vehicle' || !part || part.group === 'vehicle') return id;
        return part.group === 'clutch' ? 'clutch' : 'housing';
      }),
    );
    this.scene.setState({ ...state, highlighted: [...highlighted] });
  }

  setFrame(frame: SimFrame) {
    this.latestFrame = frame;
    this.scene?.animate(frame);
  }

  focusPart(id: string) {
    if (this.scene) this.scene.focus(id);
    else this.pendingPose = { id };
  }

  resetView() {
    if (this.scene) this.scene.resetView();
    else this.pendingPose = {};
  }

  zoom(factor: number) {
    this.scene?.zoom(factor);
  }

  release() {
    this.scene?.dispose();
    this.scene = undefined;
  }

  protected override render() {
    const state = this.state;
    if (!state) return nothing;
    return html` <div class="viewport" id="viewport">
        <div class="scene-surface" id="scene"></div>
        ${
          this.initializationFailed
            ? html`<img class="atlas-poster" src=${exteriorPoster} alt="BMW X1 F48 xDrive20i" />
                <p class="graphics-status" role="status">
                  WebGPU недоступен. Описания деталей и сценарии доступны в панелях.
                </p>`
            : nothing
        }
        <div class="view-head">
          <span class="view-indicator"><i></i><span id="view-caption">${caption(state)}</span></span
          ><span class="model-ref" id="model-ref"
            >${state.model === 'vehicle' ? 'F48 / xDrive' : 'Сборка / 33 10 8 871 238'}</span
          >
        </div>
        <div class="view-tools">
          ${action('zoom-in', 'plus', 'Приблизить', true)}${action('zoom-out', 'minus', 'Отдалить', true)}
          <hr />
          ${action('reset-view', 'focus', 'Исходный ракурс', true)}
        </div>
        <div class="view-foot">
          <span>${icon('orbit')}<span>Вращайте модель</span></span
          >${legend(state)}
        </div>
      </div>
      <section class="stage-controls" id="controls" aria-label="Управление моделью">${controls(state)}</section>`;
  }
}

customElements.define('atlas-viewport', AtlasViewport);

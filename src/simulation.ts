import { advanceKinematics, type ShaftAngles } from './kinematics.ts';
export { differentialGearRatio, finalDriveRatio } from './kinematics.ts';

export interface SimInputs {
  throttle: number;
  speed: number;
  steering: number;
  grip: number;
  manual: number | null;
}

export interface Scenario {
  id: string;
  name: string;
  description: string;
  inputs: SimInputs;
}

export interface SimFrame extends ShaftAngles {
  time: number;
  pressure: number;
  stroke: number;
  closure: number;
  pumpDemand: number;
  rearLoad: number;
  frontLoad: number;
  speed: number;
  steering: number;
}

function preset(
  id: string,
  name: string,
  description: string,
  throttle: number,
  speed: number,
  steering = 0,
  grip = 1,
): Scenario {
  return { id, name, description, inputs: { throttle, speed, steering, grip, manual: null } };
}

export const scenarios: Scenario[] = [
  preset('standstill', 'Автомобиль стоит', 'Холостой ход. Колёса, кардан и главная пара неподвижны.', 0, 0),
  preset(
    'launch',
    'Начало движения',
    'В момент старта блок может заранее поджать пакет. Пробуксовка для этого не обязательна.',
    0.36,
    5,
  ),
  preset(
    'acceleration',
    'Плавный разгон',
    'Показан момент разгона. Поршень поджимает пакет, выход муфты нагружает главную пару.',
    0.45,
    38,
  ),
  preset(
    'hard-acceleration',
    'Резкий разгон',
    'Запрос тяги возрастает. Давление и прижим выше, чем при плавном разгоне.',
    0.93,
    42,
  ),
  preset(
    'cruise',
    'Постоянная скорость',
    'Ровная дорога и небольшой запрос тяги. В показанном режиме муфта открыта, обе её стороны продолжают вращаться.',
    0.12,
    65,
  ),
  preset(
    'lift',
    'Отпускание газа',
    'Пример свободного качения. Тяга снята, колёса ведут заднюю пару со стороны полуосей.',
    0,
    45,
  ),
  preset(
    'engine-braking',
    'Торможение двигателем',
    'Передача включена. Колёса нагружают обратную сторону зубьев на пути к двигателю. Для демонстрации задней ветви здесь сохранён небольшой прижим.',
    0,
    50,
  ),
  preset(
    'corner',
    'Движение в повороте',
    'Внутренние колёса проходят меньший путь. Сателлиты вращаются относительно коробки дифференциала.',
    0.26,
    24,
    185,
  ),
  preset(
    'front-slip',
    'Пробуксовка передних колёс',
    'Передние колёса и кардан ускоряются относительно задней оси. Когда насос создаёт давление, скольжение пакета сокращается.',
    0.77,
    14,
    0,
    0.15,
  ),
  preset(
    'slippery',
    'Скользкая поверхность',
    'При низком сцеплении запрос на прижим возрастает. Передаваемую тягу ограничивают сцепление шин и состояние пакета.',
    0.42,
    28,
    30,
    0.28,
  ),
];

export function initialFrame(): SimFrame {
  return {
    time: 0,
    inputAngle: 0,
    pinionAngle: 0,
    carrierAngle: 0,
    leftAngle: 0,
    rightAngle: 0,
    frontLeftAngle: 0,
    frontRightAngle: 0,
    spiderAngle: 0,
    pumpAngle: 0,
    engineAngle: 0,
    pressure: 0,
    stroke: 0,
    closure: 0,
    pumpDemand: 0,
    rearLoad: 0,
    frontLoad: 0,
    speed: 0,
    steering: 0,
  };
}

function clamp(value: number, min = 0, max = 1): number {
  return Math.max(min, Math.min(max, value));
}

export function stepSimulation(
  previous: SimFrame,
  inputs: SimInputs,
  dt: number,
  scenarioId: string,
  faultId?: string,
): SimFrame {
  const seconds = Math.max(0, dt);
  if (seconds === 0) return previous;
  const speed = clamp(inputs.speed, 0, 150);
  const steering = clamp(inputs.steering, -450, 450);
  const throttle = clamp(inputs.throttle);
  const grip = clamp(inputs.grip);
  const braking = scenarioId === 'engine-braking' && throttle === 0 && speed > 0;
  const slipDemand = throttle * (1 - grip);
  const automatic = braking ? 0.26 : clamp((throttle - 0.16) * 1.15 + slipDemand * 0.8);
  const request = clamp(inputs.manual ?? automatic);
  const pumpDemand = faultId === 'control-failure' ? 0 : request;
  const pumpEfficiency = faultId === 'pump-failure' ? 0.11 : 1;
  const circuitEfficiency = faultId === 'low-pressure' ? 0.18 : 1;
  const pressureTarget = pumpDemand * pumpEfficiency * circuitEfficiency;
  const pressure = previous.pressure + (pressureTarget - previous.pressure) * -Math.expm1(-seconds * 3.8);
  const contactPressure = 0.012;
  const stroke = clamp(pressure / contactPressure);
  const closure = clamp((pressure - contactPressure) / (1 - contactPressure));
  const coupling = closure * (faultId === 'clutch-wear' ? 0.28 : 1);
  const load = braking ? -0.43 : throttle;
  const rearGrip = scenarioId === 'front-slip' ? 1 : grip;
  const frontLoad = load * grip;
  const rearLoad = load * coupling * rearGrip;
  return {
    time: previous.time + seconds,
    ...advanceKinematics(
      previous,
      { speed, steering, throttle, slipDemand, coupling, pumpSpeed: pumpDemand * pumpEfficiency * 7.2 },
      seconds,
    ),
    pressure,
    stroke,
    closure,
    pumpDemand,
    rearLoad,
    frontLoad,
    speed,
    steering,
  };
}

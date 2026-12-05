import { catalog, parts, type Part } from './catalog';
import type { View } from './shell';

export type ExhibitLevel = 'podium' | 'interior' | 'assembly' | 'clutch' | 'part' | 'drivetrain';
export type BodyLayer = 'visible' | 'ghost' | 'hidden';
export type ExhibitAngle = 'three-quarter' | 'profile';

export interface ExhibitState {
  level: ExhibitLevel;
  part: string | null;
  body: BodyLayer;
  casing: View;
  exploded: number;
  isolated: boolean;
  labels: boolean;
  dark: boolean;
  angle: ExhibitAngle;
  step: number | null;
}

export const exhibitStart: ExhibitState = {
  level: 'podium',
  part: null,
  body: 'visible',
  casing: 'assembled',
  exploded: 0,
  isolated: false,
  labels: true,
  dark: true,
  angle: 'three-quarter',
  step: null,
};

export const rearLevels = new Set<ExhibitLevel>(['assembly', 'clutch', 'part']);

export const clutchSteps = [
  {
    part: 'pump',
    title: 'Насос создаёт давление',
    text: 'Блок управления включает электронасос. Давление масла в рабочей полости действует на поршень.',
    input: 'Команда блока управления',
    output: 'Давление масла',
    name: 'Давление',
  },
  {
    part: 'clutch-pack',
    title: 'Поршень сжимает диски',
    text: 'Давление сдвигает поршень вдоль вала. Он прижимает друг к другу диски входного и выходного барабанов.',
    input: 'Давление масла',
    output: 'Усилие прижима',
    name: 'Прижим',
  },
  {
    part: 'ring-gear',
    title: 'Момент идёт к колёсам',
    text: 'Трение передаёт момент от кардана к главной передаче. Через дифференциал и полуоси он поступает к колёсам.',
    input: 'Момент от кардана',
    output: 'Момент на задних колёсах',
    name: 'Передача момента',
  },
] as const;

export const systems = [
  { name: 'Кузов и салон', destination: 'interior' },
  { name: 'Трансмиссия и полный привод', destination: 'rear-axle' },
  { name: 'Двигатель и его контуры', destination: 'engine' },
  { name: 'Подвеска' },
  { name: 'Рулевое управление' },
  { name: 'Тормоза' },
  { name: 'Электрика' },
  { name: 'Климат', destination: 'heater' },
] as const;

const exhibitParts: Part[] = [
  {
    id: 'door',
    name: 'Водительская дверь',
    original: 'Left front door',
    group: 'vehicle',
    purpose: 'Расположена на левой стороне кузова. Передние петли удерживают дверь у передней стойки.',
    operation: 'В проёме видны порог, обшивка двери и водительское место. Привязка геометрии к комплектации условна.',
    related: [],
    sources: [],
  },
  {
    id: 'heater',
    name: 'Отопитель салона',
    original: 'Heater / HVAC',
    group: 'vehicle',
    purpose: 'Расположен внутри климатического блока за панелью приборов.',
    operation:
      'Нагревает воздух, поступающий в салон. В атласе отмечено ориентировочное положение климатического блока. Каталожная позиция для этой комплектации не подтверждена.',
    related: [],
    sources: [],
  },
];

const synonyms: Record<string, string> = {
  assembly: 'задний привод задняя ось задний мост редуктор',
  clutch: 'hoc халдекс awd',
  'clutch-pack': 'фрикционы пластины',
  'flex-disc': 'эластичная муфта гуибо',
  heater: 'печка климат',
  door: 'левая дверь салон',
};

const searchable = [...parts, ...exhibitParts];
const extras = new Map(exhibitParts.map((part) => [part.id, part]));

export function exhibitPart(id: string) {
  return catalog.get(id) ?? extras.get(id);
}

function normalize(value: string) {
  return value
    .toLocaleLowerCase('ru')
    .replaceAll('ё', 'е')
    .replace(/[^\p{L}\p{N}]+/gu, ' ')
    .trim();
}

export function findParts(query: string): Part[] {
  const text = normalize(query);
  if (!text) return [];
  if (/^[\d ]+$/.test(text)) {
    const number = text.replaceAll(' ', '');
    return searchable.filter((part) =>
      [part.number, ...(part.supplies?.map((item) => item.number) ?? [])].some((item) => item?.includes(number)),
    );
  }
  const words = text.split(' ');
  return searchable.filter((part) => {
    const description = normalize([part.name, part.original, synonyms[part.id]].filter(Boolean).join(' '));
    return words.every((word) => description.includes(word));
  });
}

export function formatNumber(number: string) {
  return number.replace(/^(\d\d)(\d\d)(\d)(\d{3})(\d{3})$/, '$1 $2 $3 $4 $5');
}

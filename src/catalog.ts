export interface Part {
  id: string;
  name: string;
  original: string;
  group: 'rear' | 'clutch' | 'vehicle';
  number?: string;
  supplies?: { name: string; number: string }[];
  purpose: string;
  operation: string;
  related: string[];
  sources: string[];
}

export const parts: Part[] = [
  {
    id: 'assembly',
    name: 'Задний приводной агрегат',
    original: 'Rear axle differential with HOC',
    group: 'rear',
    number: '33108871238',
    purpose: 'Соединяет кардан с задней осью по запросу системы xDrive и распределяет момент между задними колёсами.',
    operation:
      'Со стороны кардана стоит управляемая муфта. За её выходом ведущая шестерня поворачивает ведомый венец и корпус дифференциала. Масла главной передачи и HOC обслуживаются раздельно.',
    related: ['clutch', 'differential', 'propshaft'],
    supplies: [
      { name: 'Предшествующий агрегат · до 02/2024', number: '33108841514' },
      { name: 'Более раннее исполнение · до 11/2019', number: '33109470035' },
    ],
    sources: ['etk-rear', 'etk-hoc', 'bmw-drive'],
  },
  {
    id: 'housing',
    name: 'Корпус редуктора',
    original: 'Rear axle differential housing',
    group: 'rear',
    purpose:
      'Удерживает опоры валов и масло главной передачи. Через эластичные крепления передаёт реакции зацепления на подрамник.',
    operation:
      'Корпус неподвижен. Изменение положения его опор способно влиять на то, как вибрация доходит до кузова. Внутренний профиль корпуса показан условно.',
    related: ['differential', 'pinion-bearing', 'diff-bearing'],
    supplies: [{ name: 'Главная передача · Hypoid axle oil G3', number: '83222413512' }],
    sources: ['bmw-drive', 'etk-rear'],
  },
  {
    id: 'pinion',
    name: 'Ведущая шестерня',
    original: 'Drive pinion',
    group: 'rear',
    purpose: 'Передаёт вращение от выходной стороны муфты ведомому венцу поперечной главной передачи.',
    operation:
      'Под тягой и при обратном моменте работают разные стороны зубьев. При открытой муфте на ходу ведущая шестерня продолжает вращаться от задних колёс.',
    related: ['ring-gear', 'pinion-bearing', 'clutch-pack'],
    sources: ['bmw-drive'],
  },
  {
    id: 'ring-gear',
    name: 'Ведомая шестерня',
    original: 'Crown wheel / ring gear',
    group: 'rear',
    purpose: 'Превращает вращение ведущей шестерни в вращение корпуса заднего дифференциала.',
    operation:
      'Венец вращается вместе с коробкой дифференциала. Пара остаётся в постоянном зацеплении. Направление нагрузки меняется между тягой и торможением двигателем.',
    related: ['pinion', 'differential', 'diff-bearing'],
    sources: ['bmw-drive'],
  },
  {
    id: 'differential',
    name: 'Дифференциал',
    original: 'Rear axle differential',
    group: 'rear',
    purpose: 'Позволяет колёсам одной оси вращаться с разными скоростями при общем приводе.',
    operation:
      'Скорость коробки равна среднему скоростей полуосей. По прямой сателлиты перемещаются вместе с коробкой. В повороте они дополнительно проворачиваются на своих осях.',
    related: ['ring-gear', 'halfshafts', 'diff-bearing'],
    sources: ['bmw-drive'],
  },
  {
    id: 'pinion-bearing',
    name: 'Подшипник ведущего вала',
    original: 'Drive pinion bearing',
    group: 'rear',
    purpose: 'Удерживает ось ведущей шестерни под действием сил зацепления.',
    operation:
      'Тела качения проходят нагруженную часть дорожки. Изменение направления момента меняет направление части усилий. Геометрия опор, число и форма тел качения условны.',
    related: ['pinion', 'housing', 'ring-gear'],
    sources: ['etk-rear'],
  },
  {
    id: 'diff-bearing',
    name: 'Подшипники дифференциала',
    original: 'Differential carrier bearings',
    group: 'rear',
    purpose: 'Поддерживают коробку дифференциала с ведомым венцом с обеих сторон.',
    operation:
      'Опоры удерживают венец относительно ведущей шестерни. Нагрузка зависит от передаваемого момента. Внешне похожий гул также возможен от колеса.',
    related: ['differential', 'housing', 'ring-gear'],
    sources: ['etk-rear'],
  },
  {
    id: 'clutch',
    name: 'Муфта полного привода',
    original: 'Hang-on clutch with control unit',
    group: 'clutch',
    number: '33108871237',
    purpose: 'Регулирует связь между постоянно вращающимся карданом и задней главной передачей.',
    operation:
      'Электрический насос создаёт давление. Поршень прижимает чередующиеся диски двух барабанов. Передаваемый момент зависит от нагрузки и прижима, одинаковые скорости дисков сами по себе не доказывают замыкание.',
    related: ['clutch-pack', 'pump', 'ecu', 'pinion'],
    supplies: [
      { name: 'Рабочая жидкость муфты · BMW HOC Oil', number: '83222413513' },
      { name: 'Прежняя муфта с блоком · до 02/2024', number: '33108841535' },
    ],
    sources: ['bmw-hoc', 'borgwarner', 'etk-hoc'],
  },
  {
    id: 'input-shaft',
    name: 'Входной вал муфты',
    original: 'Input shaft / input flange',
    group: 'clutch',
    purpose: 'Связывает входной барабан многодисковой муфты с карданным валом.',
    operation:
      'При движении вращается вместе с карданом даже при открытом пакете. Относительная скорость с выходом проявляется при разных скоростях осей.',
    related: ['propshaft', 'clutch-pack', 'seal'],
    sources: ['bmw-drive', 'bmw-hoc', 'etk-hoc'],
  },
  {
    id: 'clutch-pack',
    name: 'Пакет фрикционных дисков',
    original: 'Multidisc clutch',
    group: 'clutch',
    purpose: 'Передаёт момент трением между дисками, соединёнными поочерёдно со входной и выходной сторонами.',
    operation:
      'Поршень сокращает зазор. Если скорости сторон различаются, поверхности скользят и выделяют тепло. После выравнивания скоростей статическое трение способно передавать момент.',
    related: ['friction-disc', 'steel-disc', 'piston', 'input-shaft', 'pinion'],
    sources: ['bmw-hoc', 'borgwarner', 'etk-hoc'],
  },
  {
    id: 'friction-disc',
    name: 'Фрикционный диск',
    original: 'Friction plate (multidisc clutch)',
    group: 'clutch',
    purpose:
      'Фрикционные поверхности одного ряда дисков создают силу трения в контакте с чередующимися стальными дисками.',
    operation:
      'В учебной модели этот ряд связан со входной стороной. Его скорость следует за карданом. При сжатии и относительном движении возникает нагрев, а при выравнивании скоростей возможна передача момента статическим трением. Привязка материала накладок к конкретному барабану 33108871238, рисунок канавок и число дисков условны.',
    related: ['clutch-pack', 'steel-disc', 'input-shaft'],
    sources: ['bmw-hoc', 'borgwarner', 'etk-hoc'],
  },
  {
    id: 'steel-disc',
    name: 'Стальной диск',
    original: 'Steel separator plate (multidisc clutch)',
    group: 'clutch',
    purpose: 'Образует ответную поверхность трения и связывает второй ряд пакета с его барабаном.',
    operation:
      'В модели этот диск связан с выходной стороной и следует за вращением задней главной пары. Под давлением рабочие поверхности передают окружное усилие. Точная раскладка пластин, форма зацепов и число дисков для ревизии 2022 года не подтверждены.',
    related: ['clutch-pack', 'friction-disc', 'pinion'],
    sources: ['bmw-hoc', 'borgwarner', 'etk-hoc'],
  },
  {
    id: 'thrust-bearing',
    name: 'Осевой игольчатый подшипник',
    original: 'Axial needle bearing',
    group: 'clutch',
    purpose: 'Воспринимает осевое усилие в узле поджима, допуская относительное вращение опорных поверхностей.',
    operation:
      'Учебный разрез F48 показывает два осевых игольчатых подшипника возле нажимного узла. Ролики катятся между торцевыми дорожками. Размеры, число игл и фактическое исполнение ревизии 2022 года показаны схематично.',
    related: ['piston', 'clutch-pack'],
    sources: ['bmw-hoc', 'etk-hoc'],
  },
  {
    id: 'piston',
    name: 'Рабочий поршень',
    original: 'Working piston',
    group: 'clutch',
    purpose: 'Преобразует давление масла в осевое усилие на пакет дисков.',
    operation:
      'Рабочая полость перемещает поршень. На разрезе F48 в узле показаны два осевых игольчатых подшипника. Ход поршня в модели увеличен для наблюдения.',
    related: ['pump', 'thrust-bearing', 'clutch-pack'],
    sources: ['bmw-hoc', 'etk-hoc'],
  },
  {
    id: 'pump',
    name: 'Гидравлический насос',
    original: 'EHPS pump unit',
    group: 'clutch',
    number: '33108663457',
    purpose: 'Создаёт рабочее давление в гидравлическом контуре муфты.',
    operation:
      'Блок LMV меняет частоту вращения электрического насоса ШИМ-сигналом. Насос установлен сбоку на узле. Контур в сцене функциональный, каналы и внутренний ротор изображены условно.',
    related: ['ecu', 'piston', 'clutch-pack'],
    supplies: [{ name: 'Защитный колпачок разъёма насоса', number: '33108663458' }],
    sources: ['bmw-hoc', 'etk-hoc'],
  },
  {
    id: 'valve',
    name: 'Клапан HOC',
    original: 'Relief valve',
    group: 'clutch',
    number: '33108696084',
    purpose: 'Каталог указывает отдельный клапан HOC под названием Relief valve.',
    operation:
      'В учебной схеме BMW также показаны Vent valve и подпружиненный Efficient valve. Последний снижает уровень масла в пакете при открытой муфте. Соответствие каталожного Relief valve этим обозначениям для ревизии 2022 года не установлено.',
    related: ['pump', 'piston', 'clutch'],
    sources: ['bmw-hoc', 'etk-hoc'],
  },
  {
    id: 'ecu',
    name: 'Блок управления муфтой',
    original: 'Longitudinal torque distribution control unit (LMV)',
    group: 'clutch',
    number: '33149470037',
    purpose: 'Получает требование момента от DSC и управляет насосом HOC.',
    operation:
      'Ранний F48 проверяет давление косвенно по электрической характеристике насоса. Калибровка использует связь тока и давления. Индикатор давления в атласе вычислен моделью.',
    related: ['pump', 'clutch'],
    supplies: [
      { name: 'Кронштейн блока', number: '33118600492' },
      { name: 'Крепёж блока · M6 × 20', number: '07119904527' },
    ],
    sources: ['bmw-hoc', 'etk-hoc'],
  },
  {
    id: 'seal',
    name: 'Уплотнение вала муфты',
    original: 'Repair kit, radial shaft seal, hang-on clutch',
    group: 'clutch',
    number: '33108841536',
    purpose: 'Удерживает рабочую жидкость у вращающегося вала.',
    operation:
      'Рабочая кромка скользит по поверхности вала. Поведение уплотнения зависит от состояния дорожки, биения и установки.',
    related: ['input-shaft', 'clutch'],
    sources: ['etk-hoc', 'bmw-hoc'],
  },
  {
    id: 'engine',
    name: 'Двигатель B46D',
    original: 'B46D transverse petrol engine',
    group: 'vehicle',
    purpose: 'Поперечно установленная двухлитровая бензиновая «четвёрка» создаёт входной момент для коробки передач.',
    operation:
      'Частота вращения коленвала определяется режимом двигателя и передачей. На стоянке при работающем моторе колёса могут быть неподвижны.',
    related: ['gearbox'],
    sources: ['etk-trans', 'bmw-drive'],
  },
  {
    id: 'gearbox',
    name: 'Автоматическая коробка передач',
    original: 'GA8G45AW AT for all-wheel drive vehicle',
    group: 'vehicle',
    purpose:
      'Изменяет отношение скоростей двигателя и ведущих колёс. Каталог 11DG указывает восьмиступенчатое исполнение для полного привода.',
    operation:
      'Выход коробки подводит момент к передней главной передаче. Переключения, гидротрансформатор и внутренние планетарные ряды этой коробки в атласе не моделируются.',
    related: ['engine', 'front-diff', 'pto'],
    sources: ['etk-trans', 'bmw-drive'],
  },
  {
    id: 'front-diff',
    name: 'Передний дифференциал',
    original: 'Front axle differential',
    group: 'vehicle',
    purpose: 'Разводит поток на передние полуоси. Его корпус также приводит полый входной вал углового редуктора.',
    operation:
      'Передние колёса могут вращаться с разной скоростью. Отбор идёт от корпуса, вращение которого определяется средним обеих полуосей.',
    related: ['gearbox', 'pto', 'halfshafts'],
    sources: ['bmw-drive'],
  },
  {
    id: 'pto',
    name: 'Угловой редуктор отбора мощности',
    original: 'Angular gearbox / power take-off',
    group: 'vehicle',
    number: '27107646889',
    purpose: 'Поворачивает вращение на продольный кардан. Полый входной вал связан с корпусом переднего дифференциала.',
    operation:
      'Пара шестерён постоянно зацеплена. Правая передняя полуось проходит через полый узел отбора. Кардан вращается и в режиме переднего привода.',
    related: ['front-diff', 'propshaft'],
    sources: ['bmw-drive', 'etk-pto'],
  },
  {
    id: 'propshaft',
    name: 'Карданный вал',
    original: 'Two-piece propeller shaft',
    group: 'vehicle',
    number: '26118837559',
    purpose: 'Соединяет угловой редуктор с входным фланцем задней муфты.',
    operation:
      'Две трубчатые секции опираются в средней части. Учебник F48 показывает переднее шариковое соединение, центральный трипод и заднюю эластичную муфту.',
    related: ['pto', 'support', 'flex-disc', 'input-shaft'],
    sources: ['bmw-drive', 'etk-prop'],
  },
  {
    id: 'flex-disc',
    name: 'Задняя эластичная муфта',
    original: 'Rear flexible disk',
    group: 'vehicle',
    number: '26118836663',
    purpose: 'Расположена у заднего конца карданного вала перед входным фланцем муфты полного привода.',
    operation:
      'Передаёт вращение через упругое соединение фланцев. В каталоге 11DG показана отдельной деталью карданного вала.',
    related: ['propshaft', 'input-shaft'],
    sources: ['etk-prop'],
  },
  {
    id: 'support',
    name: 'Промежуточная опора кардана',
    original: 'Propeller shaft center bearing',
    group: 'vehicle',
    number: '26118837226',
    purpose: 'Поддерживает кардан между секциями и ограничивает передачу вибрации на кузов.',
    operation:
      'Внутренняя часть подшипника следует за вращением вала, наружная опирается на эластичное крепление. Трипод допускает перемещение между секциями.',
    related: ['propshaft', 'pto', 'clutch'],
    sources: ['bmw-drive', 'etk-prop'],
  },
  {
    id: 'halfshafts',
    name: 'Полуоси и шарниры',
    original: 'Output shafts / CV joints',
    group: 'vehicle',
    purpose: 'Доставляют момент от дифференциалов к колёсам при изменениях углов подвески и руления.',
    operation:
      'Полуоси вращаются заодно со своими колёсами. В повороте внутренняя и внешняя стороны проходят разные расстояния.',
    related: ['front-diff', 'differential', 'wheels'],
    supplies: [{ name: 'Задняя полуось · Output shaft', number: '33207646867' }],
    sources: ['bmw-drive', 'etk-outputs'],
  },
  {
    id: 'wheels',
    name: 'Колёса и ступицы',
    original: 'Wheels and wheel hubs',
    group: 'vehicle',
    purpose:
      'Передают продольную силу на дорогу и сохраняют связь задней главной передачи с дорогой даже при открытой HOC.',
    operation:
      'Внешнее колесо в повороте идёт быстрее внутреннего. Различия радиусов качения шин могут создавать устойчивую разницу скоростей между осями.',
    related: ['halfshafts', 'differential'],
    sources: ['bmw-drive'],
  },
];

export const catalog = new Map(parts.map((part) => [part.id, part]));

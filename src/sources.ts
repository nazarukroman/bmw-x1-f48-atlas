export interface Source {
  id: string;
  title: string;
  url: string;
  scope: string;
}

export const sources: Source[] = [
  {
    id: 'bmw-drive',
    title: 'BMW Technical Training · F48 Powertrain, гл. 4',
    url: 'https://f48.bimmerpost.com/forums/attachment.php?attachmentid=1287020&d=1443221524#page=21',
    scope:
      'Компоновка F48, постоянный отбор от переднего дифференциала, кардан и подвеска заднего агрегата. Раннее семейство F48.',
  },
  {
    id: 'bmw-hoc',
    title: 'BMW Technical Training · F48, разрез HOC и управление',
    url: 'https://f48.bimmerpost.com/forums/attachment.php?attachmentid=1287020&d=1443221524#page=28',
    scope:
      'Схема F48, LMV, EHPS, поршень, осевые игольчатые подшипники, клапаны и режим снижения потерь. Точная ревизия 2022 года отдельно не раскрыта.',
  },
  {
    id: 'etk-trans',
    title: 'RealOEM · 11DG, АКПП, лист 24_1961',
    url: 'https://www.realoem.com/bmw/enUS/showparts?diagId=24_1961&id=11DG-EUR-11-2018-F48N-BMW-X1_20iX',
    scope: 'Код ECE 11DG, двигатель B46D, восьмиступенчатая GA8G45AW для полного привода.',
  },
  {
    id: 'etk-rear',
    title: 'Каталог BMW · задний привод 11DG, лист 33_2452',
    url: 'https://www.realoem.com/bmw/enUS/showparts?diagId=33_2452&id=11DG-EUR-11-2018-F48N-BMW-X1_20iX',
    scope: 'Схема 11DG, редакции агрегата и SEL, до 02/2024, масло G3.',
  },
  {
    id: 'etk-hoc',
    title: 'Каталог 11DG · составляющие HOC, 33_2120',
    url: 'https://www.realoem.com/bmw/enUS/showparts?diagId=33_2120&id=11DG-EUR-11-2018-F48N-BMW-X1_20iX',
    scope: 'Схема 11DG. Муфта, детали HOC и замены, комплект вала, отдельные насос, блок, клапан и HOC Oil.',
  },
  {
    id: 'borgwarner',
    title: 'BorgWarner · GenV для BMW xDrive',
    url: 'https://www.borgwarner.com/newsroom/press-releases/2019/05/28/cutting-edge-driving-experience-supported-by-borgwarner-s-genv-awd-coupling',
    scope: 'Производитель подтверждает применение GenV на BMW X1, гидравлический привод с поршнем и пакет дисков.',
  },
  {
    id: 'etk-pto',
    title: 'Каталог 11DG · угловой редуктор, 27_0166',
    url: 'https://www.realoem.com/bmw/enUS/showparts?diagId=27_0166&id=11DG-EUR-11-2018-F48N-BMW-X1_20iX',
    scope: 'Схема 11DG. Угловой редуктор для исполнения с автоматической коробкой 27107646889.',
  },
  {
    id: 'etk-prop',
    title: 'Каталог 11DG · карданный вал и опора, 26_0278',
    url: 'https://www.realoem.com/bmw/enUS/showparts?diagId=26_0278&id=11DG-EUR-11-2018-F48N-BMW-X1_20iX',
    scope: 'Кардан в сборе, промежуточная опора, задняя эластичная муфта и обязательный крепёж.',
  },
  {
    id: 'etk-outputs',
    title: 'Каталог BMW · задние выходные валы, 33_2454',
    url: 'https://www.realoem.com/bmw/enUS/showparts?diagId=33_2454&id=11DG-EUR-11-2018-F48N-BMW-X1_20iX',
    scope: 'Схема 11DG. Указан задний выходной вал 33207646867.',
  },
  {
    id: 'bmw-sib',
    title: 'BMW SIB 33 01 22 · гул и рывки в поворотах',
    url: 'https://static.nhtsa.gov/odi/tsbs/2022/MC-10215752-9999.pdf',
    scope:
      'BMW North America, 27 мая 2022. F48/F39 xDrive производства с 1 ноября 2014 по 1 мая 2020 года. Описывает симптомы при маневрировании и показывает зону сапуна HOC.',
  },
  {
    id: 'skf',
    title: 'SKF · Bearing damage and failure analysis',
    url: 'https://vehicleaftermarket.skf.com/binaries/pub12/Images/0901d1968064c148-Bearing-failures---14219_2-EN_tcm_12-297619.pdf',
    scope: 'Признаки выкрашивания дорожек, нарушения смазки и посадки. Общая механика подшипников качения.',
  },
  {
    id: 'spicer',
    title: 'Dana Spicer · проверка главной пары',
    url: 'https://spicerparts.com/videos/ask-expert-tech-tips-for-rebuilding-genuine-dana-axles',
    scope:
      'Демонстрация методов измерения бокового зазора, преднатяга и оценки пятна контакта на мосту Dana. Численные допуски BMW для этой ревизии не опубликованы.',
  },
];

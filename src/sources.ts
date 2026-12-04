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
    scope: 'Схема 11DG, редакции агрегата и дата окончания каталожной строки, масло G3.',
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
];

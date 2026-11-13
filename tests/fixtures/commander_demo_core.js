"use strict";
var   $e = [
    `ППС 1 - Автокоманда (Централен пункт)`,
    `ППС 2 - Тафталиџе (Карпош)`,
    `ППС 3 - Ѓорче Петров`,
    `ППС 4 - Драчево`,
    `ППС 5 - Бит Пазар (Чаир)`,
  ],
  et = {
    1: {
      id: 1,
      name: `Смена 1 (Црвена)`,
      leaderName: `Командир Зоран Стојановски`,
      leaderPhone: `+389 70 234 193`,
      color: `red`,
      badgeColor: `bg-red-600 text-white`,
      bgClass: `bg-red-50 dark:bg-red-950/30 text-red-900 dark:text-red-200`,
      borderClass: `border-red-200 dark:border-red-800`,
    },
    2: {
      id: 2,
      name: `Смена 2 (Сина)`,
      leaderName: `Командир Горан Николовски`,
      leaderPhone: `+389 71 345 193`,
      color: `sky`,
      badgeColor: `bg-sky-600 text-white`,
      bgClass: `bg-sky-50 dark:bg-sky-950/30 text-sky-900 dark:text-sky-200`,
      borderClass: `border-sky-200 dark:border-sky-800`,
    },
    3: {
      id: 3,
      name: `Смена 3 (Зелена)`,
      leaderName: `Командир Марјан Трајковски`,
      leaderPhone: `+389 72 456 193`,
      color: `emerald`,
      badgeColor: `bg-emerald-600 text-white`,
      bgClass: `bg-emerald-50 dark:bg-emerald-950/30 text-emerald-900 dark:text-emerald-200`,
      borderClass: `border-emerald-200 dark:border-emerald-800`,
    },
    4: {
      id: 4,
      name: `Смена 4 (Златна)`,
      leaderName: `Командир Игор Ивановски`,
      leaderPhone: `+389 75 567 193`,
      color: `amber`,
      badgeColor: `bg-amber-600 text-white`,
      bgClass: `bg-amber-50 dark:bg-amber-950/30 text-amber-900 dark:text-amber-200`,
      borderClass: `border-amber-200 dark:border-amber-800`,
    },
  },
  tt =
    `Командир на смена (БППЗ).Заменик командир на смена.Командир на одделение - Автокоманда.Командир на одделение - Тафталиџе.Командир на одделение - Ѓорче Петров.Командир на одделение - Драчево.Командир на одделение - Бит Пазар.Командир на противпожарно возило I.Командир на противпожарно возило II.Пожарникар - возач на автомеханички скали (Бронто).Пожарникар - возач на тешка цистерна I.Пожарникар - возач на тешка цистерна II.Пожарникар - возач на навално возило I.Пожарникар - возач на навално возило II.Пожарникар - возач на техничко спасувачко возило.Пожарникар - спасител (навална група 1).Пожарникар - спасител (навална група 2).Пожарникар - спасител (техничко спасување).Пожарникар - спасител (сообраќајни незгоди).Пожарникар - спасител (висинско спасување / алпинист).Пожарникар - спасител (спасување од урнатини / USAR).Пожарникар - спасител (брзи води и поплави).Дежурен диспечер / Оператор 193 I.Дежурен диспечер / Оператор 193 II.Сервисер на противпожарни апарати и компресори.Пожарникар - спасител I класа.Пожарникар - спасител I класа.Пожарникар - спасител I класа.Пожарникар - спасител I класа.Пожарникар - спасител I класа.Пожарникар - спасител II класа.Пожарникар - спасител II класа.Пожарникар - спасител II класа.Пожарникар - спасител II класа.Пожарникар - спасител II класа.Пожарникар - спасител II класа.Пожарникар - спасител III класа.Пожарникар - спасител III класа.Пожарникар - спасител III класа.Пожарникар - спасител III класа.Пожарникар - спасител III класа.Пожарникар - спасител III класа.Пожарникар - спасител во одделение за шумски пожари.Пожарникар - спасител во одделение за хемиски акциденти.Пожарникар - спасител за извидување и термокамера.Пожарникар - спасител (дежурен оддел).Пожарникар - спасител во приправност.Пожарникар - приправник I.Пожарникар - приправник II.Пожарникар - спасител за логистичка поддршка.Пожарникар - спасител за пумпни агрегати.Пожарникар - спасител за вентилација и чад.Пожарникар - спасител оператива I.Пожарникар - спасител оператива II.Пожарникар - спасител оператива III.Пожарникар - спасител оператива IV.Пожарникар - спасител оператива V.Пожарникар - спасител оператива VI.Пожарникар - спасител оператива VII.Пожарникар - спасител оператива VIII`.split(
      `.`,
    ),
  nt =
    `Александар.Зоран.Горан.Марјан.Игор.Никола.Дејан.Стефан.Дарко.Драган.Тони.Бобан.Петар.Влатко.Ивица.Сашо.Бранко.Ѓорѓи.Кристијан.Виктор.Филип.Трајче.Стојан.Миле.Славе.Илија.Бојан.Димче.Методија.Ванчо.Билјана.Елена.Марија.Снежана.Сузана.Катерина.Весна.Татјана.Наташа.Александра.Сања.Ивана.Моника.Лилјана.Даниела.Валентина.Христина.Јасмина.Ана.Соња.Љупчо.Борче.Кирил.Михаил.Марко.Владимир.Оливер.Роберт.Мартин.Милица`.split(
      `.`,
    ),
  rt =
    `Стојановски.Николовски.Трајковски.Ивановски.Петровски.Димитровски.Јовановски.Ангеловски.Костовски.Василевски.Георгиевски.Спасовски.Митревски.Ристовски.Илиевски.Бошковски.Стефановски.Атанасовски.Тодоровски.Милевски.Тасевски.Поповски.Кузмановски.Стојчевски.Наумовски.Арсовски.Милошевски.Цветковски.Станковски.Лазаревски.Марковски.Велковски.Симеоновски.Богдановски.Маневски.Јаневски.Крстевски.Димовски.Ѓоревски.Пандевски.Ѓорѓиевски.Неделковски.Павловски.Филиповски.Матевски.Боцевски.Коцевски.Груевски.Пановски.Пешевски.Давидовски.Кириловски.Гроздановски.Ристевски.Мариновски.Каранфиловски.Савевски.Чавдаровски.Темковски.Петковски`.split(
      `.`,
    );
function it() {
  let e = [];
  return (
    [1, 2, 3, 4].forEach((t) => {
      for (let n = 0; n < 60; n++) {
        let r = (n + (t - 1) * 15) % nt.length,
          i = (n + (t - 1) * 12) % rt.length,
          a = nt[r],
          o = rt[i],
          s = tt[n] || `Пожарникар - спасител`,
          c = `БППЗ-${t}${String(n + 1).padStart(3, `0`)}`,
          l = `EMP-${t}${String(n + 1).padStart(3, `0`)}`,
          u = [`70`, `71`, `72`, `75`, `76`, `77`, `78`][(n + t) % 7],
          d = String(1e5 + ((n * 73 + t * 137) % 899999)),
          f = `+389 ${u} ${d.slice(0, 3)} ${d.slice(3)}`,
          p = `${a.toLowerCase().replace(/[чќжшџѓ]/g, `c`)}.${o.toLowerCase().replace(/[чќжшџѓ]/g, `c`)}@bppz.skopje.gov.mk`,
          m = `Македонец`,
          h = `Православна`,
          g = (n * 7 + t * 11) % 100;
        g < 68
          ? ((m = `Македонец`), (h = `Православна`))
          : g < 88
            ? ((m = `Албанец`), (h = `Исламска`))
            : g < 93
              ? ((m = `Турчин`), (h = `Исламска`))
              : g < 95
                ? ((m = `Ром`), (h = `Исламска`))
                : g < 97
                  ? ((m = `Србин`), (h = `Православна`))
                  : g < 98
                    ? ((m = `Влав`), (h = `Православна`))
                    : g < 99
                      ? ((m = `Бошњак`), (h = `Исламска`))
                      : ((m = `Македонец`), (h = `Католичка`));
        let _ = `active`;
        n === 12 && t === 1 && (_ = `vacation`),
          n === 24 && t === 2 && (_ = `sick`),
          n === 35 && t === 3 && (_ = `vacation`),
          n === 18 && t === 4 && (_ = `sick`);
        let v = $e[n % $e.length];
        e.push({
          id: l,
          badgeNumber: c,
          firstName: a,
          lastName: o,
          shift: t,
          role: s,
          phone: f,
          email: p,
          status: _,
          nationality: m,
          religion: h,
          department: v,
        });
      }
    }),
    e
  );
}
var at = { anchorDate: `2027-01-01`, shift1PhaseOnAnchor: `DAY` },
  ot = {
    DAY: {
      key: `DAY`,
      code: `Д`,
      shortTitle: `Денска`,
      fullTitle: `Денска смена`,
      timeRange: `07:00 - 19:00 (12ч)`,
      hours: 12,
      bgLight: `bg-amber-50 dark:bg-amber-950/40`,
      textLight: `text-amber-800 dark:text-amber-300`,
      badgeBg: `bg-amber-500 text-white`,
      badgeText: `text-amber-900 dark:text-amber-200`,
      borderLight: `border-amber-200 dark:border-amber-800/60`,
    },
    NIGHT: {
      key: `NIGHT`,
      code: `Н`,
      shortTitle: `Ноќна`,
      fullTitle: `Ноќна смена`,
      timeRange: `19:00 - 07:00 (12ч)`,
      hours: 12,
      bgLight: `bg-indigo-50 dark:bg-indigo-950/40`,
      textLight: `text-indigo-800 dark:text-indigo-300`,
      badgeBg: `bg-indigo-600 text-white`,
      badgeText: `text-indigo-900 dark:text-indigo-200`,
      borderLight: `border-indigo-200 dark:border-indigo-800/60`,
    },
    OFF1: {
      key: `OFF1`,
      code: `С`,
      shortTitle: `Одмор 1`,
      fullTitle: `Слободен 1 (по ноќна)`,
      timeRange: `Одмор 24ч`,
      hours: 0,
      bgLight: `bg-slate-50 dark:bg-slate-900/40`,
      textLight: `text-slate-600 dark:text-slate-400`,
      badgeBg: `bg-slate-300 dark:bg-slate-700 text-slate-800 dark:text-slate-200`,
      badgeText: `text-slate-600 dark:text-slate-400`,
      borderLight: `border-slate-200 dark:border-slate-800`,
    },
    OFF2: {
      key: `OFF2`,
      code: `С`,
      shortTitle: `Одмор 2`,
      fullTitle: `Слободен 2 (48ч одмор)`,
      timeRange: `Одмор 48ч`,
      hours: 0,
      bgLight: `bg-emerald-50 dark:bg-emerald-950/20`,
      textLight: `text-emerald-700 dark:text-emerald-400`,
      badgeBg: `bg-emerald-200 dark:bg-emerald-900 text-emerald-800 dark:text-emerald-200`,
      badgeText: `text-emerald-700 dark:text-emerald-400`,
      borderLight: `border-emerald-200 dark:border-emerald-900`,
    },
  },
  st = {
    0: { day: 1, night: 2, off1: 3, off2: 4 },
    1: { day: 4, night: 1, off1: 2, off2: 3 },
    2: { day: 3, night: 4, off1: 1, off2: 2 },
    3: { day: 2, night: 3, off1: 4, off2: 1 },
  };
function ct(e, t = at.anchorDate) {
  let [n, r, i] = t.split(`-`).map(Number),
    a = Date.UTC(e.getFullYear(), e.getMonth(), e.getDate()),
    o = Date.UTC(n, r - 1, i);
  return Math.floor((a - o) / 864e5);
}
function lt(e) {
  return `${e.getFullYear()}-${String(e.getMonth() + 1).padStart(2, `0`)}-${String(e.getDate()).padStart(2, `0`)}`;
}
var ut = lt;
function dt(e) {
  let [t, n, r] = e.split(`-`).map(Number);
  return new Date(t, n - 1, r);
}
function ft(e, t = at.anchorDate) {
  let n = st[((ct(e, t) % 4) + 4) % 4],
    r = {};
  return (
    (r[n.day] = `DAY`),
    (r[n.night] = `NIGHT`),
    (r[n.off1] = `OFF1`),
    (r[n.off2] = `OFF2`),
    {
      date: lt(e),
      dayOfWeek: e.getDay(),
      dayShift: n.day,
      nightShift: n.night,
      off1Shift: n.off1,
      off2Shift: n.off2,
      shiftPhases: r,
    }
  );
}
function pt(e = new Date(), t = at.anchorDate) {
  let n = e.getHours(),
    r = e.getMinutes(),
    i = n * 60 + r,
    a = i >= 420 && i < 1140,
    o,
    s,
    c = 0,
    l = 0,
    u,
    d,
    f = ``;
  if (a) {
    let n = ft(e, t);
    (o = n.dayShift), (s = `DAY`);
    let r = i - 420;
    (c = 1140 - i),
      (l = Math.min(100, Math.max(0, Math.round((r / 720) * 100)))),
      (u = n.nightShift),
      (d = `NIGHT`),
      (f = `19:00`);
  } else if (i >= 1140) {
    (o = ft(e, t).nightShift), (s = `NIGHT`);
    let n = i - 1140;
    (c = 1440 - i + 420),
      (l = Math.min(100, Math.max(0, Math.round((n / 720) * 100))));
    let r = new Date(e);
    r.setDate(e.getDate() + 1),
      (u = ft(r, t).dayShift),
      (d = `DAY`),
      (f = `07:00 утре`);
  } else {
    let n = new Date(e);
    n.setDate(e.getDate() - 1), (o = ft(n, t).nightShift), (s = `NIGHT`);
    let r = 300 + i;
    (c = 420 - i),
      (l = Math.min(100, Math.max(0, Math.round((r / 720) * 100)))),
      (u = ft(e, t).dayShift),
      (d = `DAY`),
      (f = `07:00 денес`);
  }
  let p = Math.floor(c / 60),
    m = c % 60,
    h = `${p}ч ${String(m).padStart(2, `0`)}м`;
  return {
    now: e,
    activeShift: o,
    activePhase: s,
    timeLabel: a ? `07:00 - 19:00` : `19:00 - 07:00`,
    shiftHoursLabel: a ? `Денска смена (12 часа)` : `Ноќна смена (12 часа)`,
    nextShift: u,
    nextShiftPhase: d,
    nextShiftTimeLabel: f,
    minutesRemaining: c,
    timeRemainingFormatted: h,
    progressPercent: l,
  };
}
function mt(e, t, n = at.anchorDate) {
  let r = [],
    i = new Date(e, t + 1, 0).getDate();
  for (let a = 1; a <= i; a++) {
    let i = new Date(e, t, a);
    r.push(ft(i, n));
  }
  return r;
}
function ht(e, t, n = at.anchorDate) {
  let r = mt(e, t, n),
    i = {
      1: {
        shiftId: 1,
        dayCount: 0,
        nightCount: 0,
        totalShifts: 0,
        totalHours: 0,
        statutoryNightHours: 0,
        offCount: 0,
        weekendHours: 0,
      },
      2: {
        shiftId: 2,
        dayCount: 0,
        nightCount: 0,
        totalShifts: 0,
        totalHours: 0,
        statutoryNightHours: 0,
        offCount: 0,
        weekendHours: 0,
      },
      3: {
        shiftId: 3,
        dayCount: 0,
        nightCount: 0,
        totalShifts: 0,
        totalHours: 0,
        statutoryNightHours: 0,
        offCount: 0,
        weekendHours: 0,
      },
      4: {
        shiftId: 4,
        dayCount: 0,
        nightCount: 0,
        totalShifts: 0,
        totalHours: 0,
        statutoryNightHours: 0,
        offCount: 0,
        weekendHours: 0,
      },
    };
  return (
    r.forEach((e) => {
      let t = e.dayOfWeek === 0;
      (i[e.dayShift].dayCount += 1),
        (i[e.dayShift].totalShifts += 1),
        (i[e.dayShift].totalHours += 12),
        t && (i[e.dayShift].weekendHours += 12),
        (i[e.nightShift].nightCount += 1),
        (i[e.nightShift].totalShifts += 1),
        (i[e.nightShift].totalHours += 12),
        (i[e.nightShift].statutoryNightHours += 8),
        t && (i[e.nightShift].weekendHours += 12),
        (i[e.off1Shift].offCount += 1),
        (i[e.off2Shift].offCount += 1);
    }),
    i
  );
}
var gt = [
    `Јануари`,
    `Февруари`,
    `Март`,
    `Април`,
    `Мај`,
    `Јуни`,
    `Јули`,
    `Август`,
    `Септември`,
    `Октомври`,
    `Ноември`,
    `Декември`,
  ],
  _t = [`Нед`, `Пон`, `Вто`, `Сре`, `Чет`, `Пет`, `Саб`],
  vt = [
    `Недела`,
    `Понеделник`,
    `Вторник`,
    `Среда`,
    `Четврток`,
    `Петок`,
    `Сабота`,
  ];
function yt(e, t, n = at.anchorDate) {
  let r = mt(e, t, n),
    i = `\uFEFFРАСПОРЕД НА СМЕНИ ЗА ${gt[t].toUpperCase()} ${e}\n`;
  return (
    (i += `Правило: 12ч Денска (07:00-19:00), 12ч Ноќна (19:00-07:00), 48ч Слободни
`),
    (i += `Датум,Ден,Денска смена (07:00-19:00),Ноќна смена (19:00-07:00),Слободни смени (48ч одмор)
`),
    r.forEach((e) => {
      let t = vt[dt(e.date).getDay()];
      i += `"${e.date}","${t}","Смена ${e.dayShift}","Смена ${e.nightShift}","Смена ${e.off1Shift}, Смена ${e.off2Shift}"\n`;
    }),
    i
  );
}
var bt = [
    {
      month: 1,
      day: 1,
      name: `Нова Година`,
      type: `state`,
      description: `Државен празник (за сите граѓани)`,
    },
    {
      month: 1,
      day: 7,
      name: `Божиќ (прв ден)`,
      type: `state`,
      description: `Државен празник (за сите граѓани)`,
    },
    {
      month: 5,
      day: 1,
      name: `Ден на трудот`,
      type: `state`,
      description: `Државен празник (за сите граѓани)`,
    },
    {
      month: 5,
      day: 24,
      name: `Св. Кирил и Методиј`,
      type: `state`,
      description: `Ден на сесловенските просветители (за сите граѓани)`,
    },
    {
      month: 8,
      day: 2,
      name: `Ден на Републиката - Илинден`,
      type: `state`,
      description: `Државен празник (за сите граѓани)`,
    },
    {
      month: 9,
      day: 8,
      name: `Ден на независноста`,
      type: `state`,
      description: `Државен празник (за сите граѓани)`,
    },
    {
      month: 10,
      day: 11,
      name: `Ден на народното востание`,
      type: `state`,
      description: `Државен празник (за сите граѓани)`,
    },
    {
      month: 10,
      day: 23,
      name: `Ден на македонската револуционерна борба`,
      type: `state`,
      description: `Државен празник (за сите граѓани)`,
    },
    {
      month: 12,
      day: 8,
      name: `Св. Климент Охридски`,
      type: `state`,
      description: `Државен празник (за сите граѓани)`,
    },
    {
      month: 1,
      day: 6,
      name: `Бадник`,
      type: `religious`,
      targetReligion: `Православна`,
      description: `Празник за православните верници`,
    },
    {
      month: 1,
      day: 19,
      name: `Богојавление (Водици)`,
      type: `religious`,
      targetReligion: `Православна`,
      description: `Празник за православните верници`,
    },
    {
      month: 8,
      day: 28,
      name: `Успение на Пресвета Богородица`,
      type: `religious`,
      targetReligion: `Православна`,
      description: `Празник за православните верници (Голема Богородица)`,
    },
    {
      month: 11,
      day: 1,
      name: `Празникот на Сите Светци`,
      type: `religious`,
      targetReligion: `Католичка`,
      description: `Празник за граѓаните од католичка вероисповед`,
    },
    {
      month: 12,
      day: 25,
      name: `Божиќ (католички)`,
      type: `religious`,
      targetReligion: `Католичка`,
      description: `Празник за граѓаните од католичка вероисповед`,
    },
    {
      month: 1,
      day: 27,
      name: `Свети Сава`,
      type: `nationality`,
      targetNationality: `Србин`,
      description: `Национален ден на српската заедница`,
    },
    {
      month: 4,
      day: 8,
      name: `Меѓународен ден на Ромите`,
      type: `nationality`,
      targetNationality: `Ром`,
      description: `Празник за припадниците на ромската заедница`,
    },
    {
      month: 5,
      day: 23,
      name: `Национален ден на Власите`,
      type: `nationality`,
      targetNationality: `Влав`,
      description: `Празник за припадниците на влашката заедница`,
    },
    {
      month: 9,
      day: 28,
      name: `Меѓународен ден на Бошњаците`,
      type: `nationality`,
      targetNationality: `Бошњак`,
      description: `Празник за припадниците на бошњачката заедница`,
    },
    {
      month: 11,
      day: 22,
      name: `Ден на Албанската азбука`,
      type: `nationality`,
      targetNationality: `Албанец`,
      description: `Празник за припадниците на албанската заедница`,
    },
    {
      month: 12,
      day: 21,
      name: `Ден на настава на турски јазик`,
      type: `nationality`,
      targetNationality: `Турчин`,
      description: `Празник за припадниците на турската заедница`,
    },
  ],
  xt = {
    "2026-03-20": [
      {
        name: `Рамазан Бајрам (прв ден)`,
        type: `state`,
        description: `Државен празник (за сите граѓани)`,
      },
    ],
    "2026-04-06": [
      {
        name: `Велигден (католички понеделник)`,
        type: `religious`,
        targetReligion: `Католичка`,
        description: `Втор ден Велигден за католиците`,
      },
    ],
    "2026-04-10": [
      {
        name: `Велики Петок (православен)`,
        type: `religious`,
        targetReligion: `Православна`,
        description: `Празник за православните верници`,
      },
    ],
    "2026-04-13": [
      {
        name: `Велигден (втор ден - понеделник)`,
        type: `state`,
        description: `Државен празник (за сите граѓани)`,
      },
    ],
    "2026-05-27": [
      {
        name: `Курбан Бајрам (прв ден)`,
        type: `religious`,
        targetReligion: `Исламска`,
        description: `Празник за граѓаните од исламска вероисповед`,
      },
    ],
    "2026-05-29": [
      {
        name: `Духовден (петок пред Духовден)`,
        type: `religious`,
        targetReligion: `Православна`,
        description: `Празник за православните верници`,
      },
    ],
    "2027-03-09": [
      {
        name: `Рамазан Бајрам (прв ден)`,
        type: `state`,
        description: `Државен празник (за сите граѓани)`,
      },
    ],
    "2027-03-29": [
      {
        name: `Велигден (католички понеделник)`,
        type: `religious`,
        targetReligion: `Католичка`,
        description: `Втор ден Велигден за католиците`,
      },
    ],
    "2027-04-30": [
      {
        name: `Велики Петок (православен)`,
        type: `religious`,
        targetReligion: `Православна`,
        description: `Празник за православните верници`,
      },
    ],
    "2027-05-03": [
      {
        name: `Велигден (втор ден - понеделник)`,
        type: `state`,
        description: `Државен празник (за сите граѓани)`,
      },
    ],
    "2027-05-16": [
      {
        name: `Курбан Бајрам (прв ден)`,
        type: `religious`,
        targetReligion: `Исламска`,
        description: `Празник за граѓаните од исламска вероисповед`,
      },
    ],
    "2027-06-18": [
      {
        name: `Духовден (петок пред Духовден)`,
        type: `religious`,
        targetReligion: `Православна`,
        description: `Празник за православните верници`,
      },
    ],
    "2028-02-27": [
      {
        name: `Рамазан Бајрам (прв ден)`,
        type: `state`,
        description: `Државен празник (за сите граѓани)`,
      },
    ],
    "2028-04-14": [
      {
        name: `Велики Петок (православен)`,
        type: `religious`,
        targetReligion: `Православна`,
        description: `Празник за православните верници`,
      },
    ],
    "2028-04-17": [
      {
        name: `Велигден (втор ден - понеделник)`,
        type: `state`,
        description: `Државен празник (за сите граѓани)`,
      },
    ],
    "2028-05-05": [
      {
        name: `Курбан Бајрам (прв ден)`,
        type: `religious`,
        targetReligion: `Исламска`,
        description: `Празник за граѓаните од исламска вероисповед`,
      },
    ],
    "2028-06-02": [
      {
        name: `Духовден (петок пред Духовден)`,
        type: `religious`,
        targetReligion: `Православна`,
        description: `Празник за православните верници`,
      },
    ],
  };
function St(e) {
  let t = e.getMonth() + 1,
    n = e.getDate(),
    r = `${e.getFullYear()}-${String(t).padStart(2, `0`)}-${String(n).padStart(2, `0`)}`,
    i = [];
  return (
    bt.forEach((e) => {
      e.month === t && e.day === n && i.push(e);
    }),
    xt[r] && i.push(...xt[r]),
    i
  );
}
function Ct(e, t) {
  let n = St(e);
  if (n.length === 0)
    return {
      isHoliday: !1,
      name: ``,
      type: `state`,
      description: ``,
      isSpecificToEmployee: !1,
    };
  let r = n.find((e) => e.type === `state`);
  if (r)
    return {
      isHoliday: !0,
      name: r.name,
      type: `state`,
      description: r.description,
      isSpecificToEmployee: !1,
    };
  let i = n.find(
    (e) => e.type === `religious` && e.targetReligion === t.religion,
  );
  if (i)
    return {
      isHoliday: !0,
      name: i.name,
      type: `religious`,
      description: `${i.name} (${i.targetReligion} вероисповед)`,
      isSpecificToEmployee: !0,
    };
  let a = n.find(
    (e) => e.type === `nationality` && e.targetNationality === t.nationality,
  );
  return a
    ? {
        isHoliday: !0,
        name: a.name,
        type: `nationality`,
        description: `${a.name} (Заедница: ${a.targetNationality})`,
        isSpecificToEmployee: !0,
      }
    : {
        isHoliday: !1,
        name: n[0].name,
        type: n[0].type,
        description: `Празник за други заедници/вероисповед (${n[0].name})`,
        isSpecificToEmployee: !1,
      };
}
var wt = {
  vacation: {
    code: `ГО`,
    title: `Годишен одмор`,
    shortTitle: `Одмор`,
    description: `Се пресметува по 8 часа во работни денови (понеделник–петок)`,
    badgeClass: `bg-amber-400 text-slate-950 font-black border border-amber-500`,
    printBadgeClass: `bg-amber-300 text-slate-950 font-bold`,
    pillClass: `bg-amber-100 text-amber-900 dark:bg-amber-950/60 dark:text-amber-300 border-amber-300 dark:border-amber-700`,
    rateHoursPerWorkDay: 8,
  },
  sick: {
    code: `Б`,
    title: `Боледување`,
    shortTitle: `Боледување`,
    description: `Се пресметува по 8 часа во работни денови (понеделник–петок)`,
    badgeClass: `bg-rose-600 text-white font-black border border-rose-700`,
    printBadgeClass: `bg-rose-300 text-rose-950 font-bold`,
    pillClass: `bg-rose-100 text-rose-900 dark:bg-rose-950/60 dark:text-rose-300 border-rose-300 dark:border-rose-700`,
    rateHoursPerWorkDay: 8,
  },
  paid_leave: {
    code: `ПО`,
    title: `Платено отсуство`,
    shortTitle: `Платено отсуство`,
    description: `Се пресметува по 8 часа во работни денови (понеделник–петок)`,
    badgeClass: `bg-sky-600 text-white font-black border border-sky-700`,
    printBadgeClass: `bg-sky-300 text-sky-950 font-bold`,
    pillClass: `bg-sky-100 text-sky-900 dark:bg-sky-950/60 dark:text-sky-300 border-sky-300 dark:border-sky-700`,
    rateHoursPerWorkDay: 8,
  },
};
function Tt(e) {
  let t = e.getDay();
  return t !== 0 && t !== 6;
}
function Et(e, t) {
  let n = dt(e),
    r = dt(t);
  if (n > r) return 0;
  let i = 0,
    a = new Date(n.getTime());
  for (; a <= r; ) Tt(a) && i++, a.setDate(a.getDate() + 1);
  return i;
}
function Dt(e, t) {
  let n = Et(e, t);
  return { workingDays: n, statutoryHours: n * 8 };
}
function Ot(e, t, n) {
  return n.find(
    (n) => n.employeeId === e && t >= n.startDate && t <= n.endDate,
  );
}

# Open questions for the brigade

Answers change code or settings; until then the system uses the default shown.

## Hosting and go-live
1. **Where does the real system run?** City/brigade server, or a hosting provider in Macedonia/EU? Who maintains it?
   *Default: docker compose on any Linux server (docs/DEPLOY.md).*
2. **Domain**, e.g. a subdomain of the city's domain. *Needed for HTTPS.*
3. **Demo site:** may I put the demo on Render (free, US/EU cloud, fake data only)? It needs a private GitHub
   repository and a Render account in the brigade's name. *Ready: render.yaml.*
4. **Data protection officer** informed before real staff and health (sick leave) data is entered?
5. **Backups:** where is the second copy kept (other server, NAS, cloud)? Who tests the restore monthly?

## Names and roles
6. **Official name on screens:** "ТППЕ Скопје" or "БППЗ Скопје"? *Default: ТППЕ Скопје (setting ORG_NAME).*
7. **Who gets which role?** List of people per role.
8. **Who may see the reason for sick leave?** *Default: Administrator and Commander only.*
9. Should **shift leaders** manage absences of all shifts, or only their own? *Default: all shifts.*
10. Should **Read-only (statistics)** users see the hours matrix? *Default: no, only the schedule.*

## Fire report sheets
11. Keep the two checks that Access did not have? (P-1: the fire cannot start after the report was received;
    P-2: 2.1 started ≤ 2.2 discovered ≤ 2.3 reported; P-1 10.V/10.VI area only when "Да".) *Default: yes.*
12. Are sheet numbers always whole numbers (never "12а")? *Default: whole numbers.*
13. Code lists for P-2 5.2 експозиција / наклон, 10.1 пасишта, 10.2.1 намена (1–10), 10.2.2 фитоценоза,
    10.2.4 вид на шумата (1–5): are there official lists? *Default: plain numbers, as in Access (left for later).*
14. Does the brigade have **real sheets in the Access database** to import at go-live?
14a. **Code lists for fields that are free text now:** branch of activity (НКД) on P-1 part 2 and P-2 1.4,
    populated places for P-2 1.2, weather stations for P-2 5.1. With a list, typing variants ("Сопиште" /
    "с. Сопиште") can no longer split the statistics. Who has the official lists?
14b. **Soft warnings** (save allowed, but "are you sure?"): which limits? Suggested: fire longer than 7 days,
    damage over 10.000.000 ден, more than 100 participants, burnt area over 1.000 ha.

## Shift schedule
15. **Cycle start:** is 01.01.2027 with shift 1 on day duty correct (as in the commander's demo)? For November 2026
    this gives today's duty shown on the Распоред page. *Wrong anchor = every day shifted.*
16. **Annual leave on a public holiday:** the demo counts 8 h for every weekday of leave, also on public holidays.
    By the Law on labour relations, holidays are not leave days. Change it? *Default: as in the demo.*
17. **Sunday and holiday hours** are counted for the shift that *starts* on that day (a Saturday night shift ending
    Sunday 07:00 gives no Sunday hours). Is that how payroll counts them? *Default: as in the demo.*
18. Is the **night hours rule** 8 h (22:00–06:00) per night shift right for payroll? *Default: yes.*
19. **Holidays list** (from the commander's demo): check it with HR, especially movable dates 2027–2028.
20. **Real staff list:** who sends it (name, badge number, shift, position, station)? Religion and community are
    only needed for holidays; store them only with consent?
21. Is the commander's demo already holding **real absence data**? Its database accepts reads and writes without
    login and should be closed.

## За командантот (14.11.2026)

22. **Вработен што заминува или се префрла во друга смена.** Денес табелата за часови за минат месец се пресметува
    со сегашната смена и само за активните вработени. Ако некој се деактивира или премести, часовите за минатите
    месеци се менуваат. Предлог: „неактивен од“ датум и датум „во смена од“, за минатите месеци да останат исти.
23. **Најава во демото.** Сметките `admin` / `Komandant` / `Komandir` со едноставни лозинки и без код од телефон
    остануваат така до одлука. Демото е на интернет: секој што ја погоди лозинката има целосен пристап до демото.
24. **Норма на часови.** Се користи правилото од апликацијата на командантот: работни денови (пон–пет) без
    државните празници × 8 ч, исто за сите. Да се потврди со одделот за човечки ресурси.

## Активни пожари (26.11.2026)

25. **Карта.** Решено 30.11.2026: картата на Скопје се чува на компјутерот (податоци од OpenStreetMap), не треба
    интернет. Претходно: подлогата е од OpenStreetMap (бесплатна, без клуч). Нивните сервери се за мал сообраќај; за
    вистинската употреба е доволно, но ако страницата е отворена на многу екрани цел ден, подобро е сопствен извор
    на карти. *Засега: OpenStreetMap.*
26. **Општина според точката** се предлага по најблискиот центар на општина, не по вистинските граници. Близу до
    граница може да е погрешна, затоа полето останува за проверка. Ако Градот даде граници на општините, предлогот
    станува точен.
27. **Кој внесува.** Секој командир на смена може да внесе и менува секој пожар (и од друга смена), за да може
    смената што доаѓа да го затвори пожарот. Да остане така? *Засега: да.*
28. **Адреса од точката.** Решено 30.11.2026: исклучено (сè останува на компјутерот); адресата се пишува рачно. Од 13.12.2026 обратно работи: внесената адреса го поместува пинот (пребарување на самиот компјутер, од картата).
    Претходно: Кога се става точка на картата, нашиот сервер ја прашува услугата Nominatim на
    OpenStreetMap за адресата. Се праќаат само координатите (без опис и без други податоци), најмногу едно барање во
    секунда. Ако не е дозволено координатите на пожарите да одат кон надворешна услуга, ова се исклучува.
29. **Заедница и вероисповед во листата на вработени** ги гледаат само Командантот и администраторите (одлука
    26.11.2026). Тоа се посебни категории лични податоци: потребна е правна основа или согласност од вработените,
    и тие треба да се користат само за празниците што им следуваат.
30. **Telegram бот за новите пожари** (одлука 13.12.2026): нов пожар оди во Telegram групата на дежурната смена
    (смената од пожарот), само при внесување, со вид, адреса, општина, време, смена, раководи, возила, **опис** и пин.
    Telegram е надворешна услуга: пораките се чуваат на неговите сервери. Во описот да не се пишуваат имиња на
    граѓани, здравствени податоци и слично. Групите да бидат затворени, само за членовите на смената. Командантот
    да одлучи дали ова е прифатливо; се исклучува со `sudo bppz-telegram off`.
31. **П-1 дел 14 „ТППЕ не учествувала“** (23.12.2026): списокот има само причини зошто единицата НЕ учествувала, а
    системот го бараше на секој лист, па на обичен пожар мораше да се избере невистинит одговор. Сега не е
    задолжително. Дали така се пополнува и на хартија (празно кога единицата учествувала)?
32. **Работни часови на возилата** (23.12.2026): се бројат од тргнување до враќање во станица; целиот излез се брои на денот
    кога возилото тргнало (исто како смените). Одделно, по желба, се внесуваат моточасови на пумпата. Дали бригадата ги
    смета часовите така, или по моточасовник? И дали внесувачот на податоци треба да може да запишува излези?
    *Засега: само администратор, Командант и командири на смени.*
33. **Асистент** (23.12.2026): прашањата и табелите што ги гледа одат до Groq (САД, бесплатно; според нивната документација не
    се чуваат ако е вклучено Zero Data Retention) или, по желба, и до Claude (Anthropic, САД, платено; се чуваат 30 дена), кога ќе се потроши дневниот лимит на Groq. Имињата на вработените се заменети со шифри; адреси, возачи и кој е на боледување не се праќаат; часовите по шифра и
    годишните одмори се праќаат. Ова е пренос на податоци надвор од земјата: Командантот (и офицерот за заштита на лични податоци)
    да одобри пред да се вклучи. Кој да го користи? *Засега: исклучен додека не се внесе клуч; потоа администратор,
    Командант и командири на смени.*

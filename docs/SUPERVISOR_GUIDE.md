# Pharmacy Stock Auditing System — Mwongozo Mfupi wa Wasimamizi

**Lengo:** Mwongozo huu unaeleza mfumo, sehemu zake kuu, majukumu ya watumiaji na mambo ya kuangalia wakati wa ukaguzi wa mfumo. Umeandaliwa kwa lugha rahisi kwa msimamizi wa duka la dawa au mkaguzi.

## 1. Mfumo huu unafanya nini?

Pharmacy Stock Auditing System husaidia kusimamia taarifa za dawa na vifungashio, kurekodi miamala ya stock, kufanya hesabu ya stock halisi, kukagua tofauti za stock na kutoa ripoti. Pia una sehemu za kutambua dawa kwa barcode au picha, pamoja na kurekodi mauzo na matumizi ya fedha ya kila siku.

**Kanuni muhimu:** Mfumo unaonyesha tofauti kati ya stock inayotarajiwa na iliyohesabiwa. Haupunguzi wala kuongeza stock moja kwa moja kwa sababu tu tofauti imeonekana. Marekebisho ya stock lazima yaingizwe kama muamala ulioidhinishwa.

## 2. Mfumo umejengwa kwa sehemu gani?

| Sehemu | Kazi yake |
|---|---|
| Frontend (React + TypeScript) | Kurasa na fomu ambazo mtumiaji anaona na kutumia. |
| Backend (Python + FastAPI) | Hupokea maombi, kuthibitisha ruhusa, kutekeleza kanuni za biashara na kuwasiliana na database. |
| Database (PostgreSQL) | Huhifadhi watumiaji, dawa, miamala, hesabu, mauzo, matumizi na kumbukumbu za ukaguzi. |
| Alembic | Husimamia mabadiliko ya muundo wa database (migrations). |
| Netlify | Huhudumia frontend na kuelekeza maombi ya /api kwenda backend. |
| Render | Huendesha backend na PostgreSQL ya mtandaoni. |

Mtiririko wa kawaida: **Mtumiaji → Frontend → Backend/API → Database**, kisha majibu hurudi kwenye frontend.

## 3. Kurasa kuu za mfumo

1. **Login / Setup / Change Password** — kuingia, kuanzisha akaunti ya kwanza ya msimamizi pale ambapo hakuna watumiaji, na kubadilisha nenosiri.
2. **Dashboard** — muhtasari wa shughuli na hali ya mfumo.
3. **Medicines** — kuongeza, kuona, kutafuta na kusasisha taarifa za dawa; kuweka opening stock na reorder level.
4. **Medicine Form / Barcodes / Packages** — kusajili barcode na aina za vifungashio. Mfumo hubadilisha idadi ya pakiti kuwa vipimo vya msingi (base units).
5. **Scan** — kutafuta dawa kwa kusoma barcode. Barcode isiyojulikana haijiunganishi yenyewe na dawa; mtumiaji lazima ashughulikie usajili wake.
6. **Vision Scan** — kupiga au kuchagua picha ya dawa ili mfumo usome maandishi na kupendekeza dawa zinazoweza kufanana. Mtumiaji ndiye anayethibitisha au kukataa pendekezo; kipengele hiki hakibadilishi stock.
7. **Inventory** — kurekodi stock iliyoingia, iliyotolewa, marejesho na marekebisho chanya au hasi.
8. **Counting** — kuanzisha session ya kuhesabu dawa, kuingiza idadi kwa vifungashio/vipande, kuwasilisha matokeo na kuendelea na session iliyokwama au kuifuta kwa utaratibu.
9. **Audits** — kupanga ukaguzi wa stock, kuunganisha hesabu, kukamilisha ukaguzi na kuona tofauti.
10. **Reports** — kuona stock levels, reorder flags na ripoti za variance.
11. **Finance** — kurekodi/kuangalia taarifa za mauzo na matumizi ya uendeshaji, pamoja na muhtasari wa mauzo ya siku pale sehemu hiyo inapotumika.
12. **Users** — kusimamia akaunti, hali ya akaunti na majukumu.
13. **Audit Log** — kuona nani alifanya kitendo gani, lini, na mabadiliko yaliyofanyika.

Majina na mwonekano wa baadhi ya vipengele yanaweza kutegemea ruhusa za akaunti iliyoingia.

## 4. Majukumu ya watumiaji (Roles)

- **Administrator:** ana ruhusa zote; husimamia watumiaji na mipangilio ya mfumo.
- **Pharmacist:** husimamia dawa na shughuli za inventory, counting, audit na reports kulingana na ruhusa zilizowekwa.
- **Stock Counter:** ana ruhusa za kuona dawa na kufanya counting; hana ruhusa zote za msimamizi.

Mfumo hutumia ruhusa (permissions), si jina la role pekee, kuamua kama mtumiaji anaweza kufanya kitendo. Msimamizi anapaswa kumpa kila mtu ruhusa zinazolingana na kazi yake.

## 5. Mzunguko wa kawaida wa kazi

1. Msimamizi anahakikisha dawa, barcode na vifungashio vimesajiliwa.
2. Kila upokeaji, utoaji au marejesho ya stock yanaingizwa kwenye **Inventory**.
3. Mhudumu anaanzisha **Counting Session** ya dawa na kuingiza hesabu halisi.
4. Session inawasilishwa kwa ukaguzi.
5. Mtumiaji mwingine mwenye ruhusa anakagua na kuidhinisha au kukataa matokeo.
6. **Audits/Reports** huonyesha expected stock, physical stock na variance.
7. Msimamizi huchunguza tofauti na, ikihitajika, huingiza adjustment kama muamala tofauti wenye sababu na kumbukumbu.

## 6. Kanuni muhimu za udhibiti

- Kwa wakati mmoja mfumo unaruhusu counting session moja tu iliyo active kwa mfumo mzima.
- Session moja inahusu dawa moja; dawa tofauti haiwezi kuhesabiwa ndani ya session hiyo hiyo.
- Mtengenezaji wa session ndiye anayeingiza hesabu; review inapaswa kufanywa na mtu tofauti ambaye hakuwa operator wa session.
- Kuhesabu tena dawa kunatumia hesabu mpya iliyokamilika badala ya kujumlisha hesabu za zamani.
- Dawa ambayo haijahesabiwa huonyeshwa kama **UNCOUNTED**, siyo shortage.
- Session iliyofutwa (cancelled) haiingii kwenye hesabu ya physical stock au variance. Rekodi yake hubaki kwa historia.
- Archive ni kuficha session kwenye orodha ya kawaida, si kufuta rekodi kabisa.
- Expected stock hutokana na opening stock pamoja na miamala ya stock iliyoingia, marejesho na adjustments, ukitoa stock iliyotolewa na marejesho ya nje.
- Variance ni taarifa ya uchunguzi; si amri ya mfumo ya kurekebisha stock.

## 7. Mauzo na matumizi ya fedha

Sehemu ya Finance na daily sales summary husaidia kuweka kumbukumbu za mauzo na matumizi kwa tarehe ya biashara. Msimamizi anapaswa kulinganisha jumla ya mauzo iliyorekodiwa na fedha zilizopokelewa (Cash/Lipa Namba), pamoja na matumizi yaliyoingizwa. Tofauti inapaswa kuchunguzwa na kuelezwa; muhtasari wa mauzo si uthibitisho wa moja kwa moja wa fedha zilizopo benki au kwenye till.

## 8. Usalama na uwajibikaji

- Nenosiri huhifadhiwa kama hash; halihifadhiwi kama maandishi ya kawaida.
- Mfumo hutumia session cookies na ulinzi wa CSRF kwa maombi yanayobadilisha data.
- Jaribio la login lisilofanikiwa lina kikomo cha majaribio.
- Ruhusa hukaguliwa upande wa backend.
- Audit log huhifadhi mtumiaji, kitendo, muda na maelezo ya mabadiliko; ni append-only kwa matumizi ya kawaida.
- Kipengele cha picha/OCR kinapendekeza tu; uamuzi wa mwisho ni wa binadamu.
- **Usishirikishe** nenosiri, DATABASE_URL, API keys au taarifa nyingine za siri kwenye screenshots, ripoti au ujumbe.

## 9. Kukagua kama mfumo uko tayari

Msimamizi anaweza kutumia orodha hii wakati wa demo au mapitio:

- [ ] Mtumiaji anaweza kuingia kwa akaunti na kuona kurasa zinazoruhusiwa.
- [ ] Dawa inaweza kutafutwa na barcode sahihi inatambulika.
- [ ] Barcode isiyojulikana haijiandikishi yenyewe.
- [ ] Muamala wa stock unaonekana kwenye inventory history.
- [ ] Counting session inaweza kuanzishwa, kuwasilishwa na kukaguliwa na mtumiaji tofauti.
- [ ] Ripoti inaonyesha expected stock, physical stock na variance kwa usahihi.
- [ ] Mauzo na matumizi yanaweza kurekodiwa na muhtasari wa siku kukaguliwa.
- [ ] Audit Log inaonyesha vitendo muhimu na mtumiaji aliyevifanya.
- [ ] Health endpoint ya API inarudisha HTTP 200 na `{"status":"ok","database":"up"}`.

## 10. Muundo wa kiufundi na mahali pa kupata maelezo zaidi

- `frontend/` — React/TypeScript user interface.
- `backend/app/routers/` — API endpoints.
- `backend/app/models/` — miundo ya database.
- `backend/app/services/` — kanuni za stock, packages na counting.
- `backend/alembic/` — database migrations.
- `backend/tests/` na `frontend/tests/` — automated tests.
- `docs/BACKUP_RESTORE.md` — namna ya backup na restore.
- `docs/DEPLOYMENT_RUNBOOK.md` — deployment, health checks na rollback.
- `docs/VISION_ASSISTED_IDENTIFICATION.md` — maelezo ya OCR/vision.
- `README.md` — maelekezo ya kuanzisha mradi na kanuni kuu.

**Hali ya huduma iliyothibitishwa wakati wa kuandaa mwongozo:** API ilijibu HTTP 200 kwenye `/api/health` na kurudisha `status: ok`, `database: up`. Hii inathibitisha health check ya API na database kwa wakati huo; haichukui nafasi ya kufanya majaribio ya kila kipengele cha frontend.

---

**Kwa msimamizi/mkaguzi:** Tumia mwongozo huu kuelewa mfumo na kuendesha mapitio ya kazi. Andika maswali, mapungufu au mapendekezo ya maboresho kwa kila sehemu, na usitumie data halisi ya wagonjwa au siri za akaunti wakati wa majaribio.

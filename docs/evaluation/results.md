# Baholaş natijalari (töliq top-10)

Quyidagi jadvallar uşbu buyruq natijasidir:

```bash
python manage.py evaluate_search docs/evaluation/queries.txt --top 10 \
    --gold docs/evaluation/gold.json --markdown results.md
```

Indeks: 7 ta PDF, 713 sahifa, 2032 parça (`CHUNK_MAX_TOKENS=256`, `CHUNK_OVERLAP_TOKENS=50`), model `intfloat/multilingual-e5-small` (`onnx/model.onnx`, ONNX Runtime). "Parça (boşi)" ustunida parçaning faqat boşlanişi körsatilgan va u PDF'dan ajratilgan matnning aynan özi (asl yozuvda). Sörovlar yangi alifboda; «Ish haqi qanday hisoblanadi?» xuddi şu savolning klassik lotin yozuvidagi nusxasi va natijasi yangi alifbodagi bilan bir xil. Natijalar tahlili: [README — Sinov natijalari](../../README.md#sinov-natijalari).

### «Iş haqi qanday hisoblanadi?»

| # | Hujjat | Sahifa | Öxşaşlik | Parça (boşi) |
|---|---|---|---|---|
| 1 | sies_savdoda_ish_haqi.pdf | 11 | 89.3% | haqi va real ish haqiga ajratish zarur. Chunki ish haqining real miqdoriga inflyatsiya, baho kabi omillar salbiy ta'sir ko'rsatadi. Ular nat… |
| 2 | sies_savdoda_ish_haqi.pdf | 48 | 88.5% | Ish haqi fondini statistik-tajribaviy usulni qo'llash orqali ham aniqlash mumkin. Bunda ish haqi fondini o'tgan 3 yoki 5 yil davrga tahlil q… |
| 3 | sies_savdoda_ish_haqi.pdf | 44 | 88.3% | miqdorlarni hisobllash uchun qabul qilinadigan xodimlar soni. Kishi 4 O'rtacha ish haqi: 4.1. summasi so'm 4.2. o'zgarish suratlari: 4.2.1. … |
| 4 | sies_savdoda_ish_haqi.pdf | 12 | 88.2% | funksiyalaridan kelib chiqadi. Ish haqi birinchidan, mehnatni moddiy rag'batlantirish funksiyasini bajaradi. Bu funksiyani iqtisodiy deb ham… |
| 5 | sies_savdoda_ish_haqi.pdf | 7 | 88.0% | Mehnat haqi shakli va tizimlari, mukofotlar, qo'shimcha to'lovlar, ustamalar, rag'batlantirish tarzdagi to'lovlar, jamoa shartnomalarida, sh… |
| 6 | sies_savdoda_ish_haqi.pdf | 15 | 87.9% | ish haqi masalalari xo'jalik sub'ektlarining ichida tuzilgan mehnat shartnomasi bilan tartibga solinadi. Ushbu shartnomada mehnat sharoiti, … |
| 7 | sies_savdoda_ish_haqi.pdf | 9 | 87.7% | to'rtinchidan, moddiy ne'matlarning oldi-sotdi jarayoni biror bir lahzada sodir bo'ladi, ishchi kuchi mehnatini oldi-sotdi jarayoni uzoq dav… |
| 8 | sies_savdoda_ish_haqi.pdf | 14 | 87.6% | ta'minlashi kerak; ish haqi davlat tomonidan belgilangan minimal ish haqi miqdoridan kam bo'lmasligi kerak; real ish haqining muntazam oshir… |
| 9 | kokandsu_iqtisodiyot_nazariyasi_dasturi.pdf | 6 | 86.7% | foydasi. Umumiy foyda. Foyda miqdoriga ta'sir ko'rsatuvchi omillar. Yalpi foydaning taqsimlanishi. Sof foyda. Korxonalarning bankrot bo'lish… |
| 10 | sies_savdoda_ish_haqi.pdf | 6 | 86.6% | 11-Bob. Savdoda ish haqi. 11.1 Ish haqi tushunchasi, mohiyati va ahamiyati. 11.2 Ish haqini tashkil qilish qoidalari. 11.3 Ish haqining shak… |

### «Ish haqi qanday hisoblanadi?»

| # | Hujjat | Sahifa | Öxşaşlik | Parça (boşi) |
|---|---|---|---|---|
| 1 | sies_savdoda_ish_haqi.pdf | 11 | 89.3% | haqi va real ish haqiga ajratish zarur. Chunki ish haqining real miqdoriga inflyatsiya, baho kabi omillar salbiy ta'sir ko'rsatadi. Ular nat… |
| 2 | sies_savdoda_ish_haqi.pdf | 48 | 88.5% | Ish haqi fondini statistik-tajribaviy usulni qo'llash orqali ham aniqlash mumkin. Bunda ish haqi fondini o'tgan 3 yoki 5 yil davrga tahlil q… |
| 3 | sies_savdoda_ish_haqi.pdf | 44 | 88.3% | miqdorlarni hisobllash uchun qabul qilinadigan xodimlar soni. Kishi 4 O'rtacha ish haqi: 4.1. summasi so'm 4.2. o'zgarish suratlari: 4.2.1. … |
| 4 | sies_savdoda_ish_haqi.pdf | 12 | 88.2% | funksiyalaridan kelib chiqadi. Ish haqi birinchidan, mehnatni moddiy rag'batlantirish funksiyasini bajaradi. Bu funksiyani iqtisodiy deb ham… |
| 5 | sies_savdoda_ish_haqi.pdf | 7 | 88.0% | Mehnat haqi shakli va tizimlari, mukofotlar, qo'shimcha to'lovlar, ustamalar, rag'batlantirish tarzdagi to'lovlar, jamoa shartnomalarida, sh… |
| 6 | sies_savdoda_ish_haqi.pdf | 15 | 87.9% | ish haqi masalalari xo'jalik sub'ektlarining ichida tuzilgan mehnat shartnomasi bilan tartibga solinadi. Ushbu shartnomada mehnat sharoiti, … |
| 7 | sies_savdoda_ish_haqi.pdf | 9 | 87.7% | to'rtinchidan, moddiy ne'matlarning oldi-sotdi jarayoni biror bir lahzada sodir bo'ladi, ishchi kuchi mehnatini oldi-sotdi jarayoni uzoq dav… |
| 8 | sies_savdoda_ish_haqi.pdf | 14 | 87.6% | ta'minlashi kerak; ish haqi davlat tomonidan belgilangan minimal ish haqi miqdoridan kam bo'lmasligi kerak; real ish haqining muntazam oshir… |
| 9 | kokandsu_iqtisodiyot_nazariyasi_dasturi.pdf | 6 | 86.7% | foydasi. Umumiy foyda. Foyda miqdoriga ta'sir ko'rsatuvchi omillar. Yalpi foydaning taqsimlanishi. Sof foyda. Korxonalarning bankrot bo'lish… |
| 10 | sies_savdoda_ish_haqi.pdf | 6 | 86.6% | 11-Bob. Savdoda ish haqi. 11.1 Ish haqi tushunchasi, mohiyati va ahamiyati. 11.2 Ish haqini tashkil qilish qoidalari. 11.3 Ish haqining shak… |

### «Aholining bandlik darajasi qanday aniqlanadi?»

| # | Hujjat | Sahifa | Öxşaşlik | Parça (boşi) |
|---|---|---|---|---|
| 1 | sies_statistika.pdf | 269 | 87.0% | Band aholi 5. K ---------------------------------- Mehnat yoshidagi aholi 45. Mehnat yoshidagi aholi salmog'i quyidagicha hisoblanadi: Mehna… |
| 2 | sies_statistika.pdf | 92 | 86.4% | Aholining ijtimoiy shaaroitini ifodalovchi ko'rsatkichlar. Nazorat va muhokama uchun savollar Aholi turmush darajasining umumlashtiruvchi ko… |
| 3 | sies_statistika.pdf | 268 | 86.2% | 1) I P P P 1 1 1 0 2) I Pq P q P 0 0 1 1 3) I Pq P q P 0 1 ; 41. Aholining harakati quyidagi turlarga bo'linadi: 1. Muntazam va o'zgaruvchan… |
| 4 | sies_statistika.pdf | 90 | 85.6% | - O'rtacha kutilayotgan umr ko'rish “----“; - Oziq ovqat iste'mol mahsulotlarini tarkibi va sifati ko'rsatkichlari; - Ta'lim, sog'liqni saql… |
| 5 | sies_statistika.pdf | 89 | 85.5% | ta'lim, sog'liqni saqlash, madaniyat, jismoniy tarbiya va sport, turizm va dam olish ko'rsatkichlari. Aholi turmush darajasini sifatini ta'r… |
| 6 | sies_statistika.pdf | 87 | 85.5% | VI BOB. XALQARO AHOLI TURMUSH DARAJASI STATISTIKASI 6.1. Aholining turmush darajasi haqida tushuncha va statistikaning vazifalari Aholi turm… |
| 7 | sies_savdoda_ish_haqi.pdf | 162 | 85.5% | 42. Mehnatning mohiyatini yoritib bering. 43. Mehnat resurslari deganda nimani tushunasiz? 44. Mehnat salohiyati nima va u mehnat resurslari… |
| 8 | sies_statistika.pdf | 91 | 85.3% | 6.4. Aholining madaniy-maishiy ehtiyojlarini qondirilishni ifodalovchi ko'rsatkichlar Aholining moddiy – maishiy ehtiyojlarini qondirishni i… |
| 9 | sies_savdoda_ish_haqi.pdf | 179 | 85.0% | 7. Daromadlarni tahlil qilishni vazifalarini ayting. 8. Daromadlarni tahlil qilishda qanday ma'lumotlardan foydalaniladi? 9. Daromadlarni ta… |
| 10 | sies_savdoda_ish_haqi.pdf | 176 | 84.9% | - texnik – iqtisodiy hisob–kitob usuli; - bezararlik (zararsizlik) nuqtasini aniqlash usullari; - elastiklik koeffitsentlarini qo'llash usul… |

### «Inflyatsiya nimani anglatadi?»

| # | Hujjat | Sahifa | Öxşaşlik | Parça (boşi) |
|---|---|---|---|---|
| 1 | ziyouz_iqtisodiyot_asoslari.pdf | 93 | 88.0% | 15 - B O B. MARKAZIY BANKNING PUL-KREDIT SIYOSATI 15.1. INFLYATSIYA, UNING O'LCHAMLARI VA NAMOYON BO'LISH SHAKLLARI Inflyatsiya — iqtisodiyo… |
| 2 | cbu_pul_kredit_sharhi_2021_q2_kirill.pdf | 51 | 87.5% | Инерцион инфляция – инфляциянинг узоқ муддатли даражасидан оғишга олиб келган шоклардан сўнг узоқ муддатли мувозанат даражасигача секинлик б… |
| 3 | cbu_pul_kredit_sharhi_2025_q1.pdf | 24 | 87.0% | 3-havola. Inflyatsiyaning asosiy xususiyatlari tahlili Inflyatsiyaning asosiy statistik xususiyatlari – narxlar o'sishining o'rtacha darajas… |
| 4 | ziyouz_iqtisodiyot_asoslari.pdf | 94 | 85.9% | Yo'rg'alovchi inflyatsiyada narxlar yiliga 20 foizdan 200 foizga o'sadi. Kontraktlarning ko'pchiligini narxlarning o'sishi yoki chet el valu… |
| 5 | ziyouz_iqtisodiyot_asoslari.pdf | 95 | 85.7% | sanoatga ishlab chiqarishning samaradorligini ko'tarishda va taklifni oshirishda yordam ko'rsatish; œ pul daromadlarini o'sishini real darom… |
| 6 | cbu_pul_kredit_sharhi_2025_q1.pdf | 40 | 85.6% | Bu, o'z navbatida, joriy inflyatsion tendensiya o'suvchi xarakterga ega ekanligini ko'rsatmoqda. So'nggi oylarda iste'mol savatidagi narxlar… |
| 7 | ziyouz_iqtisodiyot_asoslari.pdf | 99 | 85.6% | Nazorat savollari: 1. Inflyatsiya mohiyatini tushuntiring va uning asosiy tiplarini sanab bering. 2. Inflyatsiyaning sabablarini aytib berin… |
| 8 | cbu_pul_kredit_sharhi_2025_q1.pdf | 45 | 85.4% | 7-havola. Markaziy Osiyo va Kavkaz mintaqasi davlatlarida inflyatsiyaga ta'sir ko'rsatayotgan asosiy omillari tahlili Ma'lumki, inflyatsiya … |
| 9 | cbu_pul_kredit_sharhi_2021_q2_kirill.pdf | 29 | 85.3% | 3.2-расм. Умумий инфляция ва унинг асосий компонентлари Манба: Ўзбекистон Республикаси Давлат статистика қўмитаси Базавий ва қисқартирилган … |
| 10 | cbu_pul_kredit_sharhi_2025_q1.pdf | 38 | 85.2% | 2.2. Inflyatsiya dinamikasi tahlili 2025-yilning I choragida umumiy inflyatsiya darajasi avvalgi choraklarda kuzatilgan pasayuvchi dinamikad… |

### «Korxonaning asosiy faoliyat körsatkiçlari qanday hisoblanadi?»

| # | Hujjat | Sahifa | Öxşaşlik | Parça (boşi) |
|---|---|---|---|---|
| 1 | kokandsu_iqtisodiyot_nazariyasi_dasturi.pdf | 5 | 86.4% | Tadbirkorlik faoliyatining mazmuni va rivojlanish shart-sharoitlari. Tadbirkorlik faoliyatining shakllari: davlat, jamoa, xususiy, aralash v… |
| 2 | sies_savdoda_ish_haqi.pdf | 161 | 86.0% | amartizatsiya, boshlang'ich qiymat, tiklash qiymati, qoldiq qiymat, samaradorlik, samara, aylanma mablag'lar, aylanma fondlar, aylanma kapit… |
| 3 | ziyouz_iqtisodiyot_asoslari.pdf | 69 | 85.2% | Nazorat savollari: 1. Foydani eng katta olishga qiziqish qanday subyektga xosdir? a) firmaga; b) yer egasiga; c) iste'molchiga. 2. Bozor iqt… |
| 4 | sies_savdoda_ish_haqi.pdf | 179 | 85.1% | 7. Daromadlarni tahlil qilishni vazifalarini ayting. 8. Daromadlarni tahlil qilishda qanday ma'lumotlardan foydalaniladi? 9. Daromadlarni ta… |
| 5 | sies_savdoda_ish_haqi.pdf | 162 | 84.9% | 29. Aylanma mablag'lar qaysi qismini rejalashtirish qiyin yoki mumkin bo'lmaydi? 30. Aylanma mablag'lar holati qanday ko'rsatkichlar orqali … |
| 6 | sies_statistika.pdf | 182 | 84.9% | Investitsiya faoliyatining ko'rsatkichlar tizimida kapital qo'yilmalar va kapital investitsiyalar ko'rsatkichlari markaziy o'rinni egallaydi… |
| 7 | cbu_pul_kredit_sharhi_2025_q1.pdf | 27 | 84.5% | Bunda asosiy omillar sifatida xizmatlar (12,6 foiz), sanoat (6,5 foiz) va qurilish sohasi (10,8 foiz) bo'ldi. O'tgan chorakda xizmatlar soha… |
| 8 | sies_savdoda_ish_haqi.pdf | 155 | 84.5% | Tayanch iboralar: Tovar aylanishi, tovar zahiralari, tovar ta'minoti, xom ashyo, ishlab chiqarish quvvati, xo'randalarga xizmat qilish saloh… |
| 9 | sies_savdoda_ish_haqi.pdf | 102 | 84.4% | olingan yalpi sof tushum; yalpi daromad harid qiymati foyda (YAF) IT-sotilgan (YAD) mahsulotning ishlab chiqarish tannarxi II. Asosiy AFF=YA… |
| 10 | ziyouz_iqtisodiyot_asoslari.pdf | 46 | 84.4% | Nazorat savollari: 1. Hozirgi zamonaviy bozor xo'jaligiga, bozorga ta'rif bering. 2. Bozorning klassik modeli xususiyatlarini sanab bering. … |

### «Mehnat unumdorligini qanday aniqlaş mumkin?»

| # | Hujjat | Sahifa | Öxşaşlik | Parça (boşi) |
|---|---|---|---|---|
| 1 | sies_savdoda_ish_haqi.pdf | 162 | 87.4% | 42. Mehnatning mohiyatini yoritib bering. 43. Mehnat resurslari deganda nimani tushunasiz? 44. Mehnat salohiyati nima va u mehnat resurslari… |
| 2 | sies_savdoda_ish_haqi.pdf | 48 | 86.2% | Ish haqi fondini statistik-tajribaviy usulni qo'llash orqali ham aniqlash mumkin. Bunda ish haqi fondini o'tgan 3 yoki 5 yil davrga tahlil q… |
| 3 | sies_savdoda_ish_haqi.pdf | 179 | 86.1% | Tayanch iboralar: tovar aylanishi, qiymat, baho, ustama, yalpi daromad, tovarlarni sotishdan olingan daromad, asosiy faoliyatdan olingan bos… |
| 4 | ziyouz_iqtisodiyot_asoslari.pdf | 61 | 85.6% | bir birlik mahsulotning monopol narxi P* narxi ni aniqlaymiz. Ushbu ga teng bo'lgan mahsulot hajmida foyda maksimal bo'lishini ko'rsatamiz. … |
| 5 | sies_savdoda_ish_haqi.pdf | 141 | 85.3% | dona 8.3 salatlar, so'mda 8.4. va hokazolar… Keyingi bosqichda korxonani mahsulotlar harajatini (ulgurji aylanmani qo'shgan holda) assortime… |
| 6 | sies_savdoda_ish_haqi.pdf | 40 | 85.3% | aylanishi 2 O'rtacha ro'yxatdagi Kishi 1486 1335 89,8 -151 xodimlar soni 3 Mehnat unumdorligi Ming 30922 34862 112,7 +3940 so'm 4 Ish haqi f… |
| 7 | ziyouz_iqtisodiyot_asoslari.pdf | 15 | 85.2% | Iqtisodiyotning uchta asosiy savoli: Nima? Ushbu iqtisodiy makonda va shu vaqtda imkoni bo'lgan tovarlardan qaysilarini ishlab chiqarish, qa… |
| 8 | sies_savdoda_ish_haqi.pdf | 170 | 85.2% | sotish harajatlarining tarkibi hamda moliyaviy natijalarni shakllantirish tartibi to'g'risida»gi Nizom ko'rsatmalaridan kelib chiqib, ommavi… |
| 9 | sies_savdoda_ish_haqi.pdf | 96 | 85.1% | mumkin. Masalan, tovarlarni sotishdan olingan daromad tovar aylanishi rejasini (sotib olish baholarida) tovarlar assortimenti bo'yicha va to… |
| 10 | sies_savdoda_ish_haqi.pdf | 63 | 84.7% | tezligi, tovar aylanishining hajmi va tarkibi, tovarlarning fizik-kimyoviy xususiyatlari har xildir. Shuning uchun muomala harajatlarining s… |

### «Maoş qanday şakllarda tölanadi?»

| # | Hujjat | Sahifa | Öxşaşlik | Parça (boşi) |
|---|---|---|---|---|
| 1 | sies_statistika.pdf | 270 | 84.5% | х х Р мин n у 5) К )4 xt ПК t 49. Joriy davrda baho 5 foiz ga oshdi, mahsulot fizik hajmi esa 3 foiz ga oshsa, mahsulot qiymati qanday o'zga… |
| 2 | ziyouz_iqtisodiyot_asoslari.pdf | 67 | 83.8% | 10.1-j a d v a l Zamonaviy bozor xo'jaligi modellari Modellar Ijtimoiy Korporativ Aralash iqtisodiyot iqtisodiyot Mezonlar bozor xo'jaligi D… |
| 3 | sies_savdoda_ish_haqi.pdf | 162 | 83.6% | 29. Aylanma mablag'lar qaysi qismini rejalashtirish qiyin yoki mumkin bo'lmaydi? 30. Aylanma mablag'lar holati qanday ko'rsatkichlar orqali … |
| 4 | ziyouz_iqtisodiyot_asoslari.pdf | 61 | 83.5% | bir birlik mahsulotning monopol narxi P* narxi ni aniqlaymiz. Ushbu ga teng bo'lgan mahsulot hajmida foyda maksimal bo'lishini ko'rsatamiz. … |
| 5 | sies_savdoda_ish_haqi.pdf | 179 | 83.4% | 7. Daromadlarni tahlil qilishni vazifalarini ayting. 8. Daromadlarni tahlil qilishda qanday ma'lumotlardan foydalaniladi? 9. Daromadlarni ta… |
| 6 | ziyouz_iqtisodiyot_asoslari.pdf | 46 | 83.3% | Nazorat savollari: 1. Hozirgi zamonaviy bozor xo'jaligiga, bozorga ta'rif bering. 2. Bozorning klassik modeli xususiyatlarini sanab bering. … |
| 7 | sies_statistika.pdf | 265 | 83.3% | 3. kuzatilayotgan to'plamning bitta birligini; 4. qoganilayotgan xodisa va jarayonlar to'plami; 5. bir yo'lakay kuzatishlar; 22. Statistikad… |
| 8 | sies_savdoda_ish_haqi.pdf | 80 | 83.1% | aniqlashdan boshlansa, bu holda uni o'tgan yillar uchun tahlili natijalari, unga ta'sir qiluvchi omillarni rejalashtiriladigan davrlarga o'z… |
| 9 | sies_savdoda_ish_haqi.pdf | 120 | 83.1% | 13.2.5.1-chizma. Savdo faoliyati samaradorligini oshirish yo'llari Samaradorlik yo'nalishlari Ekstensiv yo'nalish Intensiv yo'nalish Savdoda… |
| 10 | cbu_pul_kredit_sharhi_2025_q1.pdf | 54 | 83.1% | 2-jadval. O'zgaruvchilarning turli kombinasiyasi asosida baholangan model natijalari O'zgaruvchilar Laglar Joriy davrdvagi Ishonch oraliqlar… |

### «Markaziy bank narxlar ösişini qanday jilovlaydi?»

| # | Hujjat | Sahifa | Öxşaşlik | Parça (boşi) |
|---|---|---|---|---|
| 1 | ziyouz_iqtisodiyot_asoslari.pdf | 95 | 85.1% | œ konfiskatsiya (olib qo'yish) tipidagi pul islohoti. 15.2. MARKAZIY BANKNING KREDIT TIZIMIDAGI POZITSIYASI VA VAZIFALARI Markaziy bankning … |
| 2 | ziyouz_iqtisodiyot_asoslari.pdf | 81 | 84.9% | Bank depozitivlarining hajmlari: œ mijozlarning kreditlardan foydalanish xohishlari va imkoni- yatlari (kreditlarga talab)ga; œ banklarning … |
| 3 | cbu_pul_kredit_sharhi_2025_q1.pdf | 48 | 84.6% | 2.3.3-rasm. Davlat qimmatli qog'ozlari daromadlik egri chizig'i, foizda 18,0 17,5 17,0 16,5 16,0 15,5 15,0 14,5 14,0 13,5 13,0 12,5 1 yil 2 … |
| 4 | cbu_pul_kredit_sharhi_2021_q2_kirill.pdf | 40 | 84.3% | Мазкур ҳолат Марказий банк фоиз коридори таъсирчанлигини ошириш мақсадида овернайт депозит операциялари бўйича лимитларни тўлиқ бекор қилиш … |
| 5 | cbu_pul_kredit_sharhi_2021_q2_kirill.pdf | 38 | 84.2% | Бунда пул бозори фоиз ставкалари пасая бошлаши билан май ойида Марказий банк облигациялари қолдиғи бўйича лимитлар 5 трлн. сўмдан 7,5 трлн. … |
| 6 | cbu_pul_kredit_sharhi_2025_q1.pdf | 19 | 84.2% | Ushbu amaliyotlar natijasida joriy instrumentning bank tizimi likvidligini boshqarishda samaradorligi oshishi kutilmoqda. 2-rasm. Bank tizim… |
| 7 | cbu_pul_kredit_sharhi_2025_q1.pdf | 17 | 84.1% | Bunga javoban o'rta va uzoq muddatli istiqbolda inflyatsiyaning prognoz ko'rsatkichlariga erishish uchun chorak yakunida asosiy stavka oshir… |
| 8 | cbu_pul_kredit_sharhi_2025_q1.pdf | 21 | 84.1% | Kelgusida narxlarga oshiruvchi bosim ko'rsatishi mumkin bo'lgan asosiy omillar sifatida kommunal xizmatlar, yoqilg'i va energiya resurslari … |
| 9 | cbu_pul_kredit_sharhi_2025_q1.pdf | 30 | 84.0% | 2.1.8-rasm. Ko'chmas mulk oldi-sotdi bitimlari sonining o'zgarishi, foizda 2.1.7-rasm. Sohalar kesimida e'lon qilingan bo'sh ish o'rinlari s… |
| 10 | cbu_pul_kredit_sharhi_2025_q1.pdf | 15 | 84.0% | Davlat iste'moli xarajatlari fiskal konsolidatsiya sharoitida 0,5-1,5 foizlik mo'tadil darajada o'sishi kutilmoqda. Investitsiyalar o'sish s… |

### «Kreditlar narxlarga qanday ta'sir qiladi?»

| # | Hujjat | Sahifa | Öxşaşlik | Parça (boşi) |
|---|---|---|---|---|
| 1 | cbu_kreditlar_va_inflyatsiya.pdf | 12 | 86.6% | Bu holat mavsumiy talab va tashqi shoklarning pasayishi bilan izohlanishi mumkin. - 2025-yil yanvar – may: Bog'liqlik yana susaydi. Masalan,… |
| 2 | cbu_pul_kredit_sharhi_2025_q1.pdf | 54 | 86.5% | 2. Davlat xarajatlari – yalpi talab orqali iqtisodiy o'sishga bevosita ta'sir qiladi. Bunda ushbu ko'rsatkichning o'sishi iqtisodiy faollikn… |
| 3 | cbu_kreditlar_va_inflyatsiya.pdf | 3 | 86.3% | Shu bilan birga, tadqiqotlarda qisqa muddatli kreditlarning iqtisodiy o'sishga hissasi yuqori bo'lmasada, mazkur turdagi kreditlar yuqori in… |
| 4 | cbu_kreditlar_va_inflyatsiya.pdf | 10 | 86.1% | Bunda lag (ta'sir kechikishi) qiymatlariga, ya'ni bir ko'rsatkichning ikkinchisiga ta'siri qancha vaqtdan so'ng namoyon bo'lishi ham baholan… |
| 5 | cbu_kreditlar_va_inflyatsiya.pdf | 13 | 86.1% | xizmatlar inflyatsiyasiga (lag = 12, p = 0,000), nooziq-ovqat inflyatsiyasiga (lag = 5, p = 0,036). Shuningdek, nooziq-ovqat inflyatsiyasini… |
| 6 | cbu_pul_kredit_sharhi_2021_q2_kirill.pdf | 12 | 86.0% | Шунингдек, ўрта муддатли истиқболда давлат харажатларининг оптималлаштирилиши тўлов баланси кўрсаткичларини яхшилашга ижобий таъсир кўрсатад… |
| 7 | ziyouz_iqtisodiyot_asoslari.pdf | 93 | 85.9% | 15 - B O B. MARKAZIY BANKNING PUL-KREDIT SIYOSATI 15.1. INFLYATSIYA, UNING O'LCHAMLARI VA NAMOYON BO'LISH SHAKLLARI Inflyatsiya — iqtisodiyo… |
| 8 | cbu_pul_kredit_sharhi_2021_q2_kirill.pdf | 46 | 85.3% | 4.4. Кредитлар бўйича фоиз ставкалари таҳлили Иқтисодиётда кредитлар бўйича фоиз ставкаларнинг шаклланишида инфляция даражаси, пул бозоридаг… |
| 9 | ziyouz_iqtisodiyot_asoslari.pdf | 81 | 85.2% | Bank depozitivlarining hajmlari: œ mijozlarning kreditlardan foydalanish xohishlari va imkoni- yatlari (kreditlarga talab)ga; œ banklarning … |
| 10 | cbu_kreditlar_va_inflyatsiya.pdf | 9 | 85.1% | 3 TWOTOTHREE 2-3 yilgacha ajratilgan kreditlar qoldig'ining oylik o'zgarishi 4 THREETOFOUR 3-4 yilgacha ajratilgan kreditlar qoldig'ining oy… |

### «Ишсизлик даражаси қандай ҳисобланади?»

| # | Hujjat | Sahifa | Öxşaşlik | Parça (boşi) |
|---|---|---|---|---|
| 1 | ziyouz_iqtisodiyot_asoslari.pdf | 94 | 87.5% | Ishsizlik mehnatkashlarn- ing turmush darajasining pasayishini asosiy sabablaridan biridir. Yana bir sabab ish haqining qisqarishi «qashshoq… |
| 2 | sies_savdoda_ish_haqi.pdf | 14 | 86.8% | ta'minlashi kerak; ish haqi davlat tomonidan belgilangan minimal ish haqi miqdoridan kam bo'lmasligi kerak; real ish haqining muntazam oshir… |
| 3 | sies_statistika.pdf | 92 | 86.5% | 6.5. Aholining ijtimoiy sharoitini ifodalovchi ko'rsatkichlar Aholining ijtimoiy sharoitini ifodalovchi ko'rsatkichlar jumlasiga quyidagilar… |
| 4 | ziyouz_iqtisodiyot_asoslari.pdf | 71 | 86.5% | lar sonining nisbatini aks ettiradi. Ishsizlikni hisoblab chiqarish va bandlikni baholash uchun ishsizlar soni ish kuchi miqdori �100% = Ish… |
| 5 | sies_savdoda_ish_haqi.pdf | 48 | 86.3% | Ish haqi fondini statistik-tajribaviy usulni qo'llash orqali ham aniqlash mumkin. Bunda ish haqi fondini o'tgan 3 yoki 5 yil davrga tahlil q… |
| 6 | sies_savdoda_ish_haqi.pdf | 28 | 86.0% | lavozimi) qarab uning umumiy fonddagi hissasi va miqdori aniqlanadi. Buning uchun quyidagi ish haqini hisob-kitob formulasi ishlatiladi. K И… |
| 7 | sies_savdoda_ish_haqi.pdf | 41 | 85.9% | aniqlash masalasi qo'yilgan bo'lsa ish haqi fondini yuqorida keltirilgan birinchi formulasidan foydalanish mumkin. ( Х Й х ). Bu holda xodim… |
| 8 | sies_savdoda_ish_haqi.pdf | 11 | 85.8% | haqi va real ish haqiga ajratish zarur. Chunki ish haqining real miqdoriga inflyatsiya, baho kabi omillar salbiy ta'sir ko'rsatadi. Ular nat… |
| 9 | sies_savdoda_ish_haqi.pdf | 43 | 85.7% | ) 1 100 1 2 ( % 3 Ish haqi fondi. 3.1. so'mda. m.s 3.2. darajasi. ) 1 100 1 3 ( % 3.3. Muomala (davr) harajatlardagi hissasi. ) 1 2 100 1 2 … |
| 10 | sies_statistika.pdf | 73 | 85.6% | Iqtisodiy faol aholi sonining umumiy aholi soniga nisbati aholining iqtisodiy faollik darajasini ifodalaydi, ya'ni сони ащоли фаол иктисодий… |

### «Çet eldan keladigan pul ötkazmalari aholi daromadiga qanday ta'sir qiladi?»

| # | Hujjat | Sahifa | Öxşaşlik | Parça (boşi) |
|---|---|---|---|---|
| 1 | cbu_pul_kredit_sharhi_2025_q1.pdf | 30 | 84.6% | 2.1.8-rasm. Ko'chmas mulk oldi-sotdi bitimlari sonining o'zgarishi, foizda 2.1.7-rasm. Sohalar kesimida e'lon qilingan bo'sh ish o'rinlari s… |
| 2 | sies_statistika.pdf | 169 | 84.2% | Ko'rinib turibdiki, bahoning ko'tarilishi bilan sotish hajmi 1000 dan 750 ga tushadi. Bundan tashqari, kompaniya aktivlari qiymati oshadi. S… |
| 3 | ziyouz_iqtisodiyot_asoslari.pdf | 36 | 84.2% | 5.2. PUL VA TOVAR OQIMLARI Pul — bu, buyuk ixtirolarimizdan biridir. Pul insonlarni sehrlaydi. Unga ega bo'lish uchun qiynalamiz va mehnat q… |
| 4 | sies_savdoda_ish_haqi.pdf | 117 | 83.9% | УХ ДХ БН ЧТА Bunda: DX – doimiy harajatlar (muomala harajatlarini o'zgarmas qismi; UX – savdo korxonalarning o'zgaruvchan harajatlari CHTA –… |
| 5 | ziyouz_iqtisodiyot_asoslari.pdf | 93 | 83.8% | 15 - B O B. MARKAZIY BANKNING PUL-KREDIT SIYOSATI 15.1. INFLYATSIYA, UNING O'LCHAMLARI VA NAMOYON BO'LISH SHAKLLARI Inflyatsiya — iqtisodiyo… |
| 6 | sies_statistika.pdf | 71 | 83.7% | Qisqacha xulosalar Chet ellarda aholi soni to'g'risidagi ma'lumotlar manbai bo'lib: ro'yxatlar, joriy hisob va istiqbolni belgilash hisoblan… |
| 7 | sies_statistika.pdf | 206 | 83.7% | 5-jadval Moliyalashtirish manbalari bo'yicha asosiy vositalarga investitsiyalar tarkibi (jami foizda)) ulardan: ulardan: ulardan: vositalari… |
| 8 | sies_savdoda_ish_haqi.pdf | 40 | 83.6% | aylanishi 2 O'rtacha ro'yxatdagi Kishi 1486 1335 89,8 -151 xodimlar soni 3 Mehnat unumdorligi Ming 30922 34862 112,7 +3940 so'm 4 Ish haqi f… |
| 9 | sies_statistika.pdf | 243 | 83.6% | V.Kapital hisobi - 1,32 0,35 -0,328 -0,127 S.Moliyaviy hisob 0,5 -25,49 269,03 -17,403 0,289 Chet elga bevosita investitsiya l ar -41,68 -63… |
| 10 | cbu_pul_kredit_sharhi_2025_q1.pdf | 54 | 83.5% | 2. Davlat xarajatlari – yalpi talab orqali iqtisodiy o'sishga bevosita ta'sir qiladi. Bunda ushbu ko'rsatkichning o'sishi iqtisodiy faollikn… |

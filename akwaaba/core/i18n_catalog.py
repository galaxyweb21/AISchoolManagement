"""Built-in UI translations (offline, no external service).

One row per string:  English | French | Arabic | Twi | Ewe | Ga | Hausa
Empty cells fall back to English. Local-language columns (Twi, Ewe, Ga) are best-effort DRAFTS and should be
reviewed by native speakers – use Administration → Languages to correct them in the app (stored per organization).
"""
ORDER = ["en", "fr", "ar", "tw", "ee", "gaa", "ha"]

ROWS = """
Dashboard | Tableau de bord | لوحة التحكم | Nhwɛsoɔ | | | Allon sarrafawa
Intelligence | Intelligence | الذكاء | | | | Hankali
Command Center | Centre de commande | مركز القيادة | | | | Cibiyar Umarni
AI Command Center | Centre de commande IA | مركز القيادة الذكي | | | | Cibiyar Umarni ta AI
Revenue Intelligence | Analyse des revenus | ذكاء الإيرادات | | | | Hankalin Kudaden Shiga
Operations AI | IA des opérations | الذكاء التشغيلي | | | | AI na Ayyuka
Guest Sentiment | Avis des clients | مشاعر الضيوف | | | | Ra'ayin Baƙi
Event Planner AI | Planificateur d'événements IA | مخطط الفعاليات الذكي | | | | AI Mai Tsara Taruka
Reports | Rapports | التقارير | Amanneɛbɔ | Nyatakakawo | | Rahotanni
Front Office | Réception | مكتب الاستقبال | | | | Ofishin Karɓar Baƙi
Rooms & Property | Chambres et propriété | الغرف والعقارات | | | | Dakuna da Kadara
Housekeeping & Laundry | Ménage et blanchisserie | التدبير المنزلي والغسيل | | | | Tsaftacewa da Wanki
Events | Événements | الفعاليات | Nhyiam | Kpekpewo | | Taruka
Food & Beverage | Restauration | الأغذية والمشروبات | Aduane ne Nsã | Nuɖuɖu kple Nunoewo | | Abinci da Abin Sha
Inventory | Inventaire | المخزون | | | | Kayan Ajiya
Finance | Finances | المالية | Sikasɛm | Gaɖoɖo | | Kuɗi
Administration | Administration | الإدارة | | | | Gudanarwa
Reservations | Réservations | الحجوزات | | | | Ajiyar Wuri
Guests | Clients | الضيوف | Ahɔhoɔ | Amedzrowo | | Baƙi
Guest Requests | Demandes des clients | طلبات الضيوف | | | | Buƙatun Baƙi
Guest Feedback | Avis des clients | آراء الضيوف | | | | Ra'ayoyin Baƙi
Hotels | Hôtels | الفنادق | Ahɔhodan | Amedzrodzixɔwo | | Otal-otal
Room Types | Types de chambre | أنواع الغرف | | | | Nau'in Dakuna
Rooms | Chambres | الغرف | Adan | Xɔwo | | Dakuna
Housekeeping Tasks | Tâches de ménage | مهام التدبير المنزلي | | | | Ayyukan Tsaftacewa
Maintenance | Maintenance | الصيانة | Nsiesiei | | | Gyara
Laundry Orders | Commandes de blanchisserie | طلبات الغسيل | | | | Odar Wanki
Laundry Prices | Tarifs de blanchisserie | أسعار الغسيل | | | | Farashin Wanki
Venues | Salles | القاعات | | | | Wuraren Taro
Orders & POS | Commandes et caisse | الطلبات ونقطة البيع | | | | Odar da POS
Menu | Menu | قائمة الطعام | | | | Jerin Abinci
Menu Categories | Catégories du menu | فئات القائمة | | | | Rukunin Jerin Abinci
Tables | Tables | الطاولات | Mpono | Kplɔ̃wo | | Teburori
Stock Items | Articles en stock | أصناف المخزون | | | | Kayan Ajiya
Stock Movements | Mouvements de stock | حركات المخزون | | | | Motsin Kaya
Suppliers | Fournisseurs | الموردون | | | | Masu Kawowa
Invoices | Factures | الفواتير | | | | Takardun Kuɗi
Payments | Paiements | المدفوعات | Akatua | | | Biyan Kuɗi
Staff & Roles | Personnel et rôles | الموظفون والأدوار | | | | Ma'aikata da Ayyuka
Organization Profile | Profil de l'organisation | ملف المنظمة | | | | Bayanan Ƙungiya
Departments | Départements | الأقسام | | | | Sassa
Audit Trail | Journal d'audit | سجل التدقيق | | | | Bin Diddigin Bincike
Roles & Permissions | Rôles et autorisations | الأدوار والصلاحيات | | | | Ayyuka da Izini
Roles & permissions | Rôles et autorisations | الأدوار والصلاحيات | | | | Ayyuka da Izini
Languages | Langues | اللغات | Kasa | Gbegbɔgblɔwo | | Harsuna
Language | Langue | اللغة | Kasa | Gbegbɔgblɔ | | Harshe
Reservation | Réservation | حجز | | | | Ajiyar Wuri
Guest | Client | ضيف | Ɔhɔhoɔ | Amedzro | | Baƙo
Hotel | Hôtel | فندق | Ahɔhodan | Amedzrodzixɔ | | Otal
Room | Chambre | غرفة | Ɔdan | Xɔ | | Daki
Room type | Type de chambre | نوع الغرفة | | | | Nau'in Daki
Guest request | Demande client | طلب الضيف | | | | Buƙatar Baƙo
Feedback | Avis | ملاحظات | | | | Ra'ayi
Task | Tâche | مهمة | | | | Aiki
Maintenance request | Demande de maintenance | طلب صيانة | | | | Buƙatar Gyara
Laundry order | Commande de blanchisserie | طلب غسيل | | | | Odar Wanki
Price item | Article tarifé | بند السعر | | | | Abin Farashi
Event | Événement | فعالية | Nhyiam | Kpekpe | | Taro
Venue | Salle | قاعة | | | | Wurin Taro
Order | Commande | طلب | | | | Odar
Menu item | Article du menu | عنصر القائمة | | | | Abincin Jerin
Category | Catégorie | الفئة | | | | Rukuni
Table | Table | طاولة | Pono | Kplɔ̃ | | Tebur
Item | Article | صنف | | | | Abu
Stock movement | Mouvement de stock | حركة مخزون | | | | Motsin Kaya
Supplier | Fournisseur | مورّد | | | | Mai Kawowa
Invoice | Facture | فاتورة | | | | Takardar Kuɗi
Payment | Paiement | دفعة | Akatua | | | Biyan Kuɗi
Staff member | Membre du personnel | موظف | Adwumayɛni | Dɔwɔla | | Ma'aikaci
Department | Département | قسم | | | | Sashe
Organization | Organisation | منظمة | | | | Ƙungiya
Log entry | Entrée de journal | سجل | | | | Shigarwa
Line item | Ligne | بند | | | | Layi
Order line | Ligne de commande | بند الطلب | | | | Layin Odar
New | Nouveau | جديد | Foforo | Yeye | | Sabo
Create | Créer | إنشاء | Yɛ | | | Ƙirƙira
Edit | Modifier | تعديل | Sesa | | | Gyara
Delete | Supprimer | حذف | Yi fi | Ɖe ɖa | | Share
Save | Enregistrer | حفظ | Kora | | | Ajiye
Save changes | Enregistrer les modifications | حفظ التغييرات | | | | Ajiye canje-canje
Cancel | Annuler | إلغاء | Gyae | | | Soke
Close | Fermer | إغلاق | | | | Rufe
Search… | Rechercher… | بحث… | Hwehwɛ… | Di… | | Bincika…
Export CSV | Exporter en CSV | تصدير CSV | | | | Fitar da CSV
Reset | Réinitialiser | إعادة تعيين | | | | Sake saiti
Reset to defaults | Rétablir les valeurs par défaut | استعادة الإعدادات الافتراضية | | | | Maido da tsoho
Actions | Actions | الإجراءات | Nneyɛeɛ | | | Ayyuka
All | Tous | الكل | Nyinaa | Katã | | Duka
Yes | Oui | نعم | Aane | Ẽ | | Ee
No | Non | لا | Daabi | Ao | | A'a
Nothing here yet. | Rien pour l'instant. | لا يوجد شيء بعد. | | | | Babu komai a nan tukuna.
Next stage | Étape suivante | المرحلة التالية | | | | Mataki na gaba
Advance | Avancer | تقدّم | | | | Ci gaba
Start | Démarrer | ابدأ | Fi ase | | | Fara
Complete | Terminer | إكمال | Wie | | | Kammala
Check in | Enregistrement | تسجيل الوصول | | | | Shiga
Check out | Départ | تسجيل المغادرة | | | | Fita
View all | Voir tout | عرض الكل | | | | Duba duka
Open | Ouvrir | فتح | Bue | Ʋu | | Buɗe
Apply plan | Appliquer le plan | تطبيق الخطة | | | | Aiwatar da shiri
of | sur | من | | | | cikin
Sign in | Se connecter | تسجيل الدخول | Kɔ mu | | | Shiga
Sign out | Se déconnecter | تسجيل الخروج | Pue | | | Fita
Username | Nom d'utilisateur | اسم المستخدم | | | | Sunan mai amfani
Password | Mot de passe | كلمة المرور | Ahintasɛm | | | Kalmar sirri
Change password | Changer le mot de passe | تغيير كلمة المرور | Sesa ahintasɛm | | | Canja kalmar sirri
Confirm password | Confirmer le mot de passe | تأكيد كلمة المرور | | | | Tabbatar da kalmar sirri
Update password | Mettre à jour le mot de passe | تحديث كلمة المرور | | | | Sabunta kalmar sirri
Welcome | Bienvenue | مرحبًا | Akwaaba | Woezɔ | Akwaaba | Barka da zuwa
Akwaaba AI | Akwaaba AI | أكوابا AI | | | |
Create an organization | Créer une organisation | إنشاء منظمة | | | | Ƙirƙiri ƙungiya
Create account | Créer un compte | إنشاء حساب | | | | Ƙirƙiri asusu
Your access | Votre accès | صلاحياتك | | | | Izininka
Signed in as | Connecté en tant que | تم تسجيل الدخول باسم | | | | An shiga a matsayin
Invalid username or password. | Nom d'utilisateur ou mot de passe invalide. | اسم المستخدم أو كلمة المرور غير صحيحة. | | | | Sunan mai amfani ko kalmar sirri ba daidai ba ne.
Pending | En attente | قيد الانتظار | Retwɛn | | | Ana jira
Confirmed | Confirmé | مؤكد | | | | An tabbatar
Checked in | Arrivé | تم تسجيل الوصول | | | | An shiga
Checked out | Parti | تم تسجيل المغادرة | | | | An fita
Cancelled | Annulé | ملغى | | | | An soke
No show | Non-présentation | لم يحضر | | | | Bai zo ba
Available | Disponible | متاح | Ɛwɔ hɔ | | | Akwai
Occupied | Occupé | مشغول | | | | Ana amfani
Dirty | Sale | متسخ | Ɛyɛ fi | | | Datti
Cleaning | Nettoyage | قيد التنظيف | Ɛrepepa | | | Ana tsaftacewa
Out of order | Hors service | خارج الخدمة | | | | Ba ya aiki
In progress | En cours | قيد التنفيذ | Ɛrekɔ so | | | Ana kan aiki
Resolved | Résolu | تم الحل | | | | An warware
Done | Terminé | تم | Awie | | | An gama
Verified | Vérifié | تم التحقق | | | | An tabbatar da shi
Paid | Payé | مدفوع | Wɔatua | | | An biya
Draft | Brouillon | مسودة | | | | Daftari
Sent | Envoyé | مرسل | Wɔasoma | | | An aika
Overdue | En retard | متأخر | | | | Ya wuce lokaci
Partially paid | Partiellement payé | مدفوع جزئيًا | | | | An biya wani ɓangare
Low | Faible | منخفض | | | | Ƙasa
Normal | Normal | عادي | | | | Na yau da kullum
High | Élevée | مرتفع | Ɛkorɔn | | | Babba
Urgent | Urgent | عاجل | | | | Gaggawa
Preparing | En préparation | قيد التحضير | | | | Ana shiryawa
Served | Servi | تم التقديم | | | | An yi hidima
Billed | Facturé | تمت الفوترة | | | | An yi lissafi
Free | Libre | شاغر | | | | Babu kowa
Reserved | Réservé | محجوز | | | | An keɓe
Status | Statut | الحالة | Tebea | Nɔnɔme | | Matsayi
Name | Nom | الاسم | Din | Ŋkɔ | | Suna
Email | E-mail | البريد الإلكتروني | | | | Imel
Phone | Téléphone | الهاتف | Telefon | Telefon | | Waya
Date | Date | التاريخ | Da | Ŋkeke | | Kwanan wata
Total | Total | الإجمالي | Nyinaa | | | Jimilla
Subtotal | Sous-total | المجموع الفرعي | | | | Jimillar farko
Balance | Solde | الرصيد | | | | Ragowar kuɗi
Price | Prix | السعر | Boɔ | | | Farashi
Quantity | Quantité | الكمية | Dodoɔ | | | Adadi
Amount | Montant | المبلغ | | | | Adadin kuɗi
Method | Méthode | الطريقة | | | | Hanya
Type | Type | النوع | | | | Nau'i
Priority | Priorité | الأولوية | | | | Fifiko
Notes | Notes | ملاحظات | Nsɛm | | | Bayanai
Description | Description | الوصف | | | | Bayani
Category | Catégorie | الفئة | | | | Rukuni
Source | Source | المصدر | | | | Tushe
Role | Rôle | الدور | | | | Aiki
Nights | Nuits | الليالي | | | | Dare
Capacity | Capacité | السعة | | | | Ƙarfin ɗauka
Budget | Budget | الميزانية | | | | Kasafin kuɗi
Client | Client | العميل | | | | Abokin ciniki
Rating | Note | التقييم | | | | Kima
Today | Aujourd'hui | اليوم | Ɛnnɛ | Egbe | | Yau
Occupancy today | Occupation aujourd'hui | الإشغال اليوم | | | | Cikar dakuna yau
Revenue (MTD) | Revenus (mois en cours) | الإيرادات (منذ بداية الشهر) | | | | Kuɗin shiga (wata)
Arrivals today | Arrivées aujourd'hui | الوصول اليوم | | | | Masu isowa yau
Departures today | Départs aujourd'hui | المغادرة اليوم | | | | Masu tafiya yau
Open housekeeping | Ménage en cours | مهام التدبير المفتوحة | | | | Tsaftacewa a buɗe
Low-stock items | Articles à faible stock | أصناف منخفضة المخزون | | | | Kayan da suka yi ƙaranci
Upcoming events | Événements à venir | الفعاليات القادمة | | | | Taruka masu zuwa
Open kitchen orders | Commandes en cuisine | طلبات المطبخ المفتوحة | | | | Odar kicin a buɗe
F&B sales today | Ventes restauration aujourd'hui | مبيعات المطعم اليوم | | | | Cinikin abinci yau
Laundry in process | Blanchisserie en cours | غسيل قيد المعالجة | | | | Wanki ana yi
Latest AI insights | Dernières analyses IA | أحدث رؤى الذكاء الاصطناعي | | | | Sabbin bayanan AI
Today's arrivals | Arrivées du jour | وصول اليوم | | | | Masu isowa yau
Room status | Statut des chambres | حالة الغرف | | | | Matsayin dakuna
Booking sources | Sources de réservation | مصادر الحجز | | | | Hanyoyin ajiyar wuri
AI occupancy forecast | Prévision d'occupation IA | توقع الإشغال بالذكاء الاصطناعي | | | | Hasashen cikar dakuna na AI
View | Voir | عرض | | | | Duba
Manage | Gérer | إدارة | | | | Gudanar
No access | Aucun accès | لا وصول | | | | Babu dama
View only | Lecture seule | للعرض فقط | | | | Duba kawai
Module | Module | الوحدة | | | | Sashe
Run full AI analysis | Lancer l'analyse IA complète | تشغيل تحليل الذكاء الاصطناعي الكامل | | | | Gudanar da cikakken binciken AI
Executive briefing | Synthèse de direction | الإحاطة التنفيذية | | | | Taƙaitaccen bayani na shugabanni
Insights feed | Fil d'analyses | موجز الرؤى | | | | Jerin bayanan AI
Critical | Critique | حرج | | | | Mai tsanani
Warnings | Avertissements | تحذيرات | | | | Gargaɗi
Opportunities | Opportunités | فرص | | | | Dama
Information | Informations | معلومات | | | | Bayani
Re-analyse all | Tout ré-analyser | إعادة تحليل الكل | | | | Sake nazarin duka
Try the analyzer | Essayer l'analyseur | جرّب المحلل | | | | Gwada mai nazari
Analyse | Analyser | تحليل | | | | Bincika
Fields marked * are required. | Les champs marqués * sont obligatoires. | الحقول المميزة بعلامة * إلزامية. | | | | Filayen da aka yi wa alama da * wajibi ne.
Complete the details below. | Complétez les informations ci-dessous. | أكمل التفاصيل أدناه. | | | | Cika bayanan da ke ƙasa.
Update the details and save. | Modifiez les informations et enregistrez. | حدّث التفاصيل ثم احفظ. | | | | Sabunta bayanan sannan ka ajiye.
Not allowed | Non autorisé | غير مسموح | | | | Ba a yarda ba
Access restricted | Accès restreint | الوصول مقيّد | | | | An hana shiga
Page not found | Page introuvable | الصفحة غير موجودة | | | | Ba a sami shafin ba
Back to dashboard | Retour au tableau de bord | العودة إلى لوحة التحكم | | | | Koma allon sarrafawa
Your role doesn't have access to this. | Votre rôle n'a pas accès à ceci. | دورك لا يملك صلاحية الوصول إلى هذا. | | | | Aikinka ba shi da damar shiga nan.
New order | Nouvelle commande | طلب جديد | | | | Sabon odar
Place order | Passer la commande | تأكيد الطلب | | | | Aika odar
Clear cart | Vider le panier | تفريغ السلة | | | | Share kwandon
Your cart is empty | Votre panier est vide | سلتك فارغة | | | | Kwandonka babu komai
Tap a dish to add it | Touchez un plat pour l'ajouter | اضغط على طبق لإضافته | | | | Taɓa abinci don ƙarawa
All items | Tous les articles | كل الأصناف | | | | Dukkan abubuwa
Search the menu… | Rechercher dans le menu… | ابحث في القائمة… | | | | Bincika jerin abinci…
Vegetarian | Végétarien | نباتي | | | | Mai cin ganye
Popular | Populaire | الأكثر طلبًا | | | | Mashahuri
Sort | Trier | ترتيب | | | | Tsara
Name A–Z | Nom A–Z | الاسم أ–ي | | | | Suna A–Z
Price: low to high | Prix : croissant | السعر: من الأقل إلى الأعلى | | | | Farashi: ƙasa zuwa sama
Price: high to low | Prix : décroissant | السعر: من الأعلى إلى الأقل | | | | Farashi: sama zuwa ƙasa
Grid | Grille | شبكة | | | | Grid
List | Liste | قائمة | | | | Jeri
Add | Ajouter | إضافة | Fa ka | | | Ƙara
Dine-in | Sur place | داخل المطعم | | | | A cikin gidan abinci
Room service | Service en chambre | خدمة الغرف | | | | Hidimar daki
Takeaway | À emporter | سفري | | | | Ɗauka
Banquet | Banquet | مأدبة | | | | Biki
Order details | Détails de la commande | تفاصيل الطلب | | | | Bayanan odar
Table / room | Table / chambre | الطاولة / الغرفة | | | | Tebur / daki
Notes for the kitchen | Notes pour la cuisine | ملاحظات للمطبخ | | | | Bayanai ga kicin
Items | Articles | الأصناف | | | | Abubuwa
Open orders | Commandes ouvertes | الطلبات المفتوحة | | | | Odar a buɗe
Order | Commande | طلب | | | | Odar
Tax is added when the order is billed to an invoice. | La taxe est ajoutée lors de la facturation. | تُضاف الضريبة عند إصدار الفاتورة. | | | | Ana ƙara haraji lokacin yin lissafi.
AI alerts | Alertes IA | تنبيهات الذكاء الاصطناعي | | | | Faɗakarwar AI
Arrivals | Arrivées | الوصول | | | | Masu isowa
Occupancy | Occupation | الإشغال | | | | Cikar dakuna
Revenue | Revenus | الإيرادات | | | | Kuɗin shiga
Stock | Stock | المخزون | | | | Kaya
Ask anything about operations… | Posez une question sur les opérations… | اسأل عن أي شيء يخص العمليات… | | | | Tambayi komai game da ayyuka…
Ask Akwaaba | Demandez à Akwaaba | اسأل أكوابا | | | | Tambayi Akwaaba
Akwaaba · AI Concierge | Akwaaba · Concierge IA | أكوابا · المساعد الذكي | | | | Akwaaba · Mai Taimako na AI
Toggle theme | Changer de thème | تبديل السمة | | | | Canja jigo
Search, filter and manage records in real time. | Recherchez, filtrez et gérez vos données en temps réel. | ابحث وصفِّ وأدِر السجلات في الوقت الفعلي. | | | | Bincika, tace da sarrafa bayanai nan take.
Housekeeping | Ménage | التدبير المنزلي | | | | Tsaftacewa
Other | Autre | أخرى | | | | Wani
Created At | Créé le | تاريخ الإنشاء | | | | Ranar ƙirƙira
Administrator | Administrateur | مدير النظام | | | | Mai Gudanarwa
Active | Actif | نشط | | | | Mai aiki
First name | Prénom | الاسم الأول | | | | Sunan farko
Last name | Nom de famille | اسم العائلة | | | | Sunan ƙarshe
Address | Adresse | العنوان | | | | Adireshi
City | Ville | المدينة | | | | Birni
Country | Pays | البلد | | | | Ƙasa
Currency | Devise | العملة | | | | Kuɗi
Version | Version | الإصدار | | | | Sigar
Build | Build | البناء | | | | Gina
Version info | Infos de version | معلومات الإصدار | | | | Bayanin sigar
Made in Ghana | Fabriqué au Ghana | صُنع في غانا | | | | An yi a Ghana
All rights reserved. | Tous droits réservés. | جميع الحقوق محفوظة. | | | | An kiyaye duk haƙƙoƙi.
Too weak | Trop faible | ضعيفة جدًا | | | | Mai rauni sosai
Weak | Faible | ضعيفة | | | | Mai rauni
Fair | Moyen | مقبولة | | | | Matsakaici
Good | Bon | جيدة | | | | Mai kyau
Strong | Fort | قوية | | | | Mai ƙarfi
8+ characters | 8 caractères ou plus | 8 أحرف أو أكثر | | | | Haruffa 8 ko fiye
Upper & lowercase | Majuscules et minuscules | أحرف كبيرة وصغيرة | | | | Manya da ƙananan haruffa
A number | Un chiffre | رقم | | | | Lamba
A symbol | Un symbole | رمز | | | | Alama
Saving… | Enregistrement… | جارٍ الحفظ… | | | | Ana ajiyewa…
Could not load this form. | Impossible de charger ce formulaire. | تعذر تحميل هذا النموذج. | | | | Ba a iya ɗora wannan fom ba.
"""


def _parse():
    cat = {}
    for line in ROWS.strip().splitlines():
        if not line.strip():
            continue
        cells = [c.strip() for c in line.split("|")]
        cells += [""] * (len(ORDER) - len(cells))
        if len(cells) > len(ORDER):                      # a stray separator inside a string – keep the first 7
            cells = cells[:len(ORDER)]
        en = cells[0]
        cat[en] = {lang: txt for lang, txt in zip(ORDER, cells) if lang != "en" and txt}
    return cat


CATALOG = _parse()
try:                                              # additional batches (later rows win)
    from . import i18n_catalog2 as _b2
    ROWS_2 = _b2.ROWS
except ImportError:                               # pragma: no cover
    ROWS_2 = ""
if ROWS_2:
    _saved, ROWS = ROWS, ROWS_2
    CATALOG.update({k: {**CATALOG.get(k, {}), **v} for k, v in _parse().items()})
    ROWS = _saved

_STATIC_JS_KEYS = ["Too weak", "Weak", "Fair", "Good", "Strong", "8+ characters", "Upper & lowercase", "A number", "A symbol", "Saving…",
           "Could not load this form.", "Not allowed", "Close", "Your cart is empty"]


def js_keys():
    """Every string passed to T('…') in the bundled JavaScript (so the browser gets just those translations)."""
    import re
    from pathlib import Path
    found = list(_STATIC_JS_KEYS)
    for f in (Path(__file__).resolve().parent.parent / "static" / "js").glob("*.js"):
        found += [m.group(2).replace("\\'", "'") for m in re.finditer(r"""T\((['"])((?:\\.|(?!\1).)*)\1\)""", f.read_text(encoding="utf-8"))]
    return sorted(set(found))


JS_KEYS = js_keys()

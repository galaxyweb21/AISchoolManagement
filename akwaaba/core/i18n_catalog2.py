"""Second translation batch: booking/event wizards, check-out, late fees, discounts, notifications, emails, messages.
Format: English | French | Arabic | Twi | Ewe | Ga | Hausa  (empty = falls back to English; Twi/Ewe/Ga are drafts)."""
ROWS = """
New booking | Nouvelle réservation | حجز جديد | | | | Sabon ajiyar wuri
New guest | Nouveau client | ضيف جديد | Ɔhɔhoɔ foforo | Amedzro yeye | | Sabon baƙo
Existing guest | Client existant | ضيف حالي | | | | Baƙon da ke akwai
Stay | Séjour | الإقامة | | | | Zama
Pricing & payment | Tarifs et paiement | التسعير والدفع | | | | Farashi da biyan kuɗi
Review | Récapitulatif | المراجعة | | | | Bita
Pricing | Tarification | التسعير | | | | Farashi
Nationality | Nationalité | الجنسية | | | | Ƙasar asali
ID / passport | Pièce d'identité / passeport | الهوية / جواز السفر | | | | Shaida / fasfo
Preferred language (emails) | Langue préférée (e-mails) | اللغة المفضلة (البريد) | | | | Harshen da aka fi so (imel)
VIP | VIP | كبار الشخصيات | | | | VIP
Booking, check-in, check-out and invoices are emailed here. | Les réservations, arrivées, départs et factures sont envoyés à cette adresse. | تُرسل الحجوزات وتسجيل الوصول والمغادرة والفواتير إلى هذا البريد. | | | | Ana aika ajiyar wuri, shiga, fita da takardun kuɗi zuwa wannan imel.
Adults | Adultes | البالغون | | | | Manya
Children | Enfants | الأطفال | | | | Yara
Check-in | Arrivée | تسجيل الوصول | | | | Shiga
Check-out | Départ | تسجيل المغادرة | | | | Fita
Check In | Arrivée | الوصول | | | | Shiga
Check Out | Départ | المغادرة | | | | Fita
Room Type | Type de chambre | نوع الغرفة | | | | Nau'in Daki
Available room types | Types de chambre disponibles | أنواع الغرف المتاحة | | | | Nau'ikan dakuna da ake da su
Auto-assign a room | Attribuer une chambre automatiquement | تعيين غرفة تلقائيًا | | | | Ba da daki kai tsaye
Choose a room | Choisir une chambre | اختر غرفة | | | | Zaɓi daki
Assign at check-in | Attribuer à l'arrivée | التعيين عند الوصول | | | | Ba da daki lokacin shiga
Discount code | Code de réduction | رمز الخصم | | | | Lambar rangwame
Special requests | Demandes spéciales | طلبات خاصة | | | | Buƙatu na musamman
Deposit | Acompte | العربون | | | | Ajiya
Deposit amount | Montant de l'acompte | مبلغ العربون | | | | Adadin ajiya
Payment method | Mode de paiement | طريقة الدفع | | | | Hanyar biyan kuɗi
Mobile money number | Numéro Mobile Money | رقم المحفظة الإلكترونية | | | | Lambar mobile money
Transaction ID / reference | ID de transaction / référence | رقم العملية / المرجع | | | | Lambar ciniki / bayani
You will be taken to the secure online payment page after confirming. | Vous serez redirigé vers la page de paiement sécurisée après confirmation. | ستتم إحالتك إلى صفحة الدفع الآمنة بعد التأكيد. | | | | Za a kai ka shafin biyan kuɗi mai tsaro bayan tabbatarwa.
Email the booking confirmation and invoice to the guest | Envoyer la confirmation et la facture au client par e-mail | إرسال تأكيد الحجز والفاتورة إلى الضيف بالبريد | | | | Aika tabbacin ajiyar wuri da takardar kuɗi ga baƙo ta imel
Please check everything before confirming. Late check-out fees may apply after the check-out time. | Vérifiez tout avant de confirmer. Des frais de départ tardif peuvent s'appliquer après l'heure de départ. | يرجى مراجعة كل شيء قبل التأكيد. قد تُطبَّق رسوم مغادرة متأخرة بعد وقت المغادرة. | | | | Da fatan a duba komai kafin tabbatarwa. Ana iya karɓar kuɗin fita a makare bayan lokacin fita.
Back | Retour | رجوع | San kɔ akyi | Trɔ yi megbe | | Koma
Next | Suivant | التالي | Nea ɛdi hɔ | | | Na gaba
Confirm booking | Confirmer la réservation | تأكيد الحجز | | | | Tabbatar da ajiyar wuri
Booking summary | Résumé de la réservation | ملخص الحجز | | | | Taƙaitaccen ajiyar wuri
Rate per night | Tarif par nuit | السعر لكل ليلة | | | | Farashi na kowane dare
Room total | Total chambre | إجمالي الغرفة | | | | Jimillar daki
Discount | Réduction | الخصم | Boɔ so tew | | | Rangwame
Tax | Taxe | الضريبة | | | | Haraji
Paid so far | Déjà payé | المدفوع حتى الآن | | | | An biya zuwa yanzu
Late check-out policy | Politique de départ tardif | سياسة المغادرة المتأخرة | | | | Manufar fita a makare
Calculating the price… | Calcul du prix… | جارٍ حساب السعر… | | | | Ana ƙididdige farashi…
Choose a room type to see the price. | Choisissez un type de chambre pour voir le prix. | اختر نوع الغرفة لعرض السعر. | | | | Zaɓi nau'in daki don ganin farashi.
Too small for your party | Trop petit pour votre groupe | صغيرة جدًا لمجموعتك | | | | Ya yi ƙanƙanta ga rukunin ku
left | restant(s) | متبقية | | | | saura
Sold out | Complet | نفدت | | | | An cika
Sleeps | Capacité | تتسع لـ | | | | Yana ɗaukar
Floor | Étage | الطابق | | | | Bene
night | nuit | ليلة | | | | dare
nights | nuits | ليالٍ | | | | dare-dare
No room types are set up for this hotel. | Aucun type de chambre n'est configuré pour cet hôtel. | لم يتم إعداد أنواع غرف لهذا الفندق. | | | | Ba a saita nau'in daki ga wannan otal ba.
Check-out must be after check-in. | Le départ doit être après l'arrivée. | يجب أن تكون المغادرة بعد الوصول. | | | | Dole fita ta zama bayan shiga.
Enter the guest's first and last name. | Saisissez le prénom et le nom du client. | أدخل الاسم الأول واسم العائلة للضيف. | | | | Shigar da sunan farko da na ƙarshe na baƙo.
Enter a valid email address. | Saisissez une adresse e-mail valide. | أدخل بريدًا إلكترونيًا صالحًا. | | | | Shigar da adireshin imel mai inganci.
Choose a guest. | Choisissez un client. | اختر ضيفًا. | | | | Zaɓi baƙo.
Choose a room. | Choisissez une chambre. | اختر غرفة. | | | | Zaɓi daki.
Choose a room type. | Choisissez un type de chambre. | اختر نوع الغرفة. | | | | Zaɓi nau'in daki.
The deposit can't be negative. | L'acompte ne peut pas être négatif. | لا يمكن أن يكون العربون سالبًا. | | | | Ajiya ba za ta iya zama ƙasa da sifili ba.
The deposit can't be more than the booking total. | L'acompte ne peut pas dépasser le total de la réservation. | لا يمكن أن يتجاوز العربون إجمالي الحجز. | | | | Ajiya ba za ta wuce jimillar ajiyar wuri ba.
Enter the mobile money number. | Saisissez le numéro Mobile Money. | أدخل رقم المحفظة الإلكترونية. | | | | Shigar da lambar mobile money.
Name | Nom | الاسم | Din | Ŋkɔ | | Suna
Pay now | Payer maintenant | ادفع الآن | | | | Biya yanzu
Add to final bill | Ajouter à la facture finale | إضافة إلى الفاتورة النهائية | | | | Ƙara a takardar kuɗi ta ƙarshe
Walk-in orders are paid now. | Les commandes sans réservation sont payées immédiatement. | تُدفع طلبات الزوار مباشرة. | | | | Ana biyan odar baƙon da bai yi ajiya ba yanzu.
Settled with the final bill before check-out. | Réglé avec la facture finale avant le départ. | تُسوّى مع الفاتورة النهائية قبل المغادرة. | | | | Za a biya da takardar kuɗi ta ƙarshe kafin fita.
Payment | Paiement | الدفع | Akatua | | | Biyan kuɗi
Checked in | Arrivé | مسجَّل الوصول | | | | An shiga
New event | Nouvel événement | فعالية جديدة | | | | Sabon taro
Client & event | Client et événement | العميل والفعالية | | | | Abokin ciniki da taro
Date & venue | Date et salle | التاريخ والقاعة | | | | Kwanan wata da wuri
Budget & payment | Budget et paiement | الميزانية والدفع | | | | Kasafin kuɗi da biyan kuɗi
Start | Début | البداية | | | | Farawa
End | Fin | النهاية | | | | Ƙarshe
Expected guests | Invités attendus | الضيوف المتوقعون | | | | Baƙin da ake tsammani
Available venues | Salles disponibles | القاعات المتاحة | | | | Wuraren taro da ake da su
Decide venue later | Choisir la salle plus tard | تحديد القاعة لاحقًا | | | | Za a yanke wurin daga baya
No venue charge yet | Aucun frais de salle pour l'instant | لا رسوم قاعة حتى الآن | | | | Babu kuɗin wuri tukuna
Already booked | Déjà réservée | محجوزة مسبقًا | | | | An riga an yi ajiya
Proposal | Proposition | عرض سعر | | | | Shawara
Generate the AI run-of-show checklist | Générer la checklist IA du déroulé | إنشاء قائمة مهام الفعالية بالذكاء الاصطناعي | | | | Ƙirƙiri jerin ayyukan taro na AI
Email the booking confirmation and invoice to the client | Envoyer la confirmation et la facture au client par e-mail | إرسال تأكيد الحجز والفاتورة إلى العميل بالبريد | | | | Aika tabbacin ajiyar wuri da takardar kuɗi ga abokin ciniki ta imel
Days | Jours | الأيام | | | | Kwanaki
day | jour | يوم | | | | rana
days | jours | أيام | | | | kwanaki
Rate per day | Tarif par jour | السعر لكل يوم | | | | Farashi na kowace rana
Venue total | Total salle | إجمالي القاعة | | | | Jimillar wurin taro
AI estimate | Estimation IA | تقدير الذكاء الاصطناعي | | | | Ƙiyasin AI
guests expected | invités attendus | ضيوف متوقعون | | | | baƙin da ake tsammani
staff | personnel | موظفين | | | | ma'aikata
The event must end after it starts. | L'événement doit se terminer après son début. | يجب أن تنتهي الفعالية بعد بدايتها. | | | | Dole taro ya ƙare bayan ya fara.
Choose a venue. | Choisissez une salle. | اختر قاعة. | | | | Zaɓi wurin taro.
Enter the client's name and the event name. | Saisissez le nom du client et de l'événement. | أدخل اسم العميل واسم الفعالية. | | | | Shigar da sunan abokin ciniki da na taron.
Check-out time | Heure de départ | وقت المغادرة | | | | Lokacin fita
Approved until | Approuvé jusqu'à | معتمد حتى | | | | An amince har zuwa
past check-out time. | après l'heure de départ. | بعد وقت المغادرة. | | | | bayan lokacin fita.
Late check-out fee | Frais de départ tardif | رسوم المغادرة المتأخرة | | | | Kuɗin fita a makare
Late check-out fee waived. | Frais de départ tardif annulés. | تم إعفاء رسوم المغادرة المتأخرة. | | | | An yafe kuɗin fita a makare.
Late check-out fee restored. | Frais de départ tardif rétablis. | أُعيدت رسوم المغادرة المتأخرة. | | | | An mayar da kuɗin fita a makare.
of nightly rate | du tarif nuitée | من سعر الليلة | | | | na farashin dare
Within the free grace period. | Dans la période de grâce gratuite. | ضمن فترة السماح المجانية. | | | | A cikin lokacin yafewa kyauta.
Not late. | Pas en retard. | لا تأخير. | | | | Babu jinkiri.
Free grace period | Période de grâce gratuite | فترة السماح المجانية | | | | Lokacin yafewa kyauta
Check-out complete | Départ terminé | اكتملت المغادرة | | | | An kammala fita
Services not on the bill yet | Services pas encore sur la facture | خدمات غير مضافة إلى الفاتورة بعد | | | | Ayyukan da ba a ƙara a takarda ba tukuna
Add all to final bill | Tout ajouter à la facture finale | إضافة الكل إلى الفاتورة النهائية | | | | Ƙara duka a takardar kuɗi ta ƙarshe
Final bill | Facture finale | الفاتورة النهائية | | | | Takardar kuɗi ta ƙarshe
Description | Description | الوصف | | | | Bayani
Qty | Qté | الكمية | | | | Adadi
Price | Prix | السعر | Boɔ | | | Farashi
Paid | Payé | المدفوع | Wɔatua | | | An biya
Payments | Paiements | المدفوعات | Akatua | | | Biyan kuɗi
Settle the bill | Régler la facture | تسوية الفاتورة | | | | Biya takardar kuɗi
Record payment | Enregistrer un paiement | تسجيل دفعة | | | | Yi rikodin biyan kuɗi
(cash · MoMo · POS · bank) | (espèces · MoMo · TPE · banque) | (نقد · محفظة · نقطة بيع · بنك) | | | | (kuɗi · MoMo · POS · banki)
Pay online | Payer en ligne | ادفع عبر الإنترنت | | | | Biya ta intanet
Late check-out | Départ tardif | مغادرة متأخرة | | | | Fita a makare
Approve a later check-out time (no fee until then). | Approuver une heure de départ plus tardive (sans frais d'ici là). | الموافقة على وقت مغادرة أطول (دون رسوم حتى ذلك الحين). | | | | Amince da lokacin fita na gaba (babu kuɗi har zuwa lokacin).
Approve | Approuver | موافقة | | | | Amince
Restore late fee | Rétablir les frais | استعادة الرسوم | | | | Maido da kuɗin
Waive late fee | Annuler les frais | إعفاء من الرسوم | | | | Yafe kuɗin
Late Check-out Policy | Politique de départ tardif | سياسة المغادرة المتأخرة | | | | Manufar fita a makare
Complete check-out | Finaliser le départ | إتمام المغادرة | | | | Kammala fita
Add the restaurant / laundry orders to the final bill (or pay them) before check-out. | Ajoutez les commandes restaurant / blanchisserie à la facture finale (ou payez-les) avant le départ. | أضف طلبات المطعم / الغسيل إلى الفاتورة النهائية (أو ادفعها) قبل المغادرة. | | | | Ƙara odar abinci / wanki a takardar kuɗi ta ƙarshe (ko ka biya) kafin fita.
Everything must be settled before check-out. | Tout doit être réglé avant le départ. | يجب تسوية كل شيء قبل المغادرة. | | | | Dole a biya komai kafin fita.
Laundry | Blanchisserie | الغسيل | | | | Wanki
Email invoice | Envoyer la facture par e-mail | إرسال الفاتورة بالبريد | | | | Aika takardar kuɗi ta imel
Minimum fee | Frais minimum | الحد الأدنى للرسوم | | | | Mafi ƙarancin kuɗi
Maximum fee | Frais maximum | الحد الأقصى للرسوم | | | | Mafi yawan kuɗi
VIP guests | Clients VIP | ضيوف VIP | | | | Baƙin VIP
Exempt | Exemptés | معفون | | | | An yafe
Charged | Facturés | يُحاسبون | | | | Ana caji
Active | Actif | نشط | | | | Mai aiki
Inactive | Inactif | غير نشط | | | | Ba ya aiki
Fee tiers | Paliers de frais | شرائح الرسوم | | | | Matakan kuɗi
Example fees | Exemples de frais | أمثلة على الرسوم | | | | Misalan kuɗi
Late by | En retard de | التأخر | | | | Jinkiri na
% of nightly rate | % du tarif nuitée | % من سعر الليلة | | | | % na farashin dare
Fee | Frais | الرسوم | | | | Kuɗi
Promotions | Promotions | العروض | | | | Tallace-tallace
Active now | Actives maintenant | نشطة الآن | | | | Suna aiki yanzu
Scheduled | Programmées | مجدولة | | | | An tsara
Expired | Expirées | منتهية | | | | Sun ƙare
Times used | Utilisations | مرات الاستخدام | | | | Sau nawa aka yi amfani
Percentage (%) | Pourcentage (%) | نسبة مئوية (%) | | | | Kashi (%)
Fixed amount (GH₵) | Montant fixe (GH₵) | مبلغ ثابت (GH₵) | | | | Kuɗi tabbatacce (GH₵)
Everything | Tout | كل شيء | | | | Komai
Room bookings | Réservations de chambres | حجوزات الغرف | | | | Ajiyar dakuna
Events & venues | Événements et salles | الفعاليات والقاعات | | | | Taruka da wurare
Restaurant | Restaurant | المطعم | | | | Gidan abinci
Invoices | Factures | الفواتير | | | | Takardun kuɗi
Promotion | Promotion | العرض | | | | Tallace-tallace
Where & when | Où et quand | أين ومتى | | | | Ina da yaushe
Conditions | Conditions | الشروط | | | | Sharuɗɗa
Options | Options | الخيارات | | | | Zaɓuɓɓuka
Expiry date | Date d'expiration | تاريخ الانتهاء | | | | Ranar ƙarewa
Start date | Date de début | تاريخ البدء | | | | Ranar farawa
Applies To | S'applique à | ينطبق على | | | | Ya shafi
Minimum spend (GH₵) | Dépense minimale (GH₵) | الحد الأدنى للإنفاق (GH₵) | | | | Mafi ƙarancin kashewa (GH₵)
Minimum nights (rooms) | Nuits minimum (chambres) | الحد الأدنى لليالي (الغرف) | | | | Mafi ƙarancin dare (dakuna)
Maximum uses (0 = unlimited) | Utilisations maximum (0 = illimité) | الحد الأقصى للاستخدام (0 = غير محدود) | | | | Mafi yawan amfani (0 = mara iyaka)
Apply automatically when conditions are met | Appliquer automatiquement si les conditions sont remplies | تطبيق تلقائي عند استيفاء الشروط | | | | Aiwatar kai tsaye idan an cika sharuɗɗa
Promotions with a start and expiry date – applied automatically or by code. | Promotions avec date de début et d'expiration – appliquées automatiquement ou par code. | عروض بتاريخ بدء وانتهاء – تُطبَّق تلقائيًا أو بالرمز. | | | | Tallace-tallace masu ranar farawa da ƙarewa – ana aiwatarwa kai tsaye ko da lamba.
Grace period + tiered fees (% of the nightly rate) charged automatically at check-out. | Période de grâce + frais par paliers (% du tarif nuitée) appliqués automatiquement au départ. | فترة سماح + رسوم متدرجة (% من سعر الليلة) تُحتسب تلقائيًا عند المغادرة. | | | | Lokacin yafewa + kuɗi matakai (% na farashin dare) ana caji kai tsaye lokacin fita.
Notifications | Notifications | الإشعارات | | | | Sanarwa
Mark all read | Tout marquer comme lu | تحديد الكل كمقروء | | | | Alama duka an karanta
Marked as read. | Marqué comme lu. | تم التحديد كمقروء. | | | | An yi alamar karantawa.
Unread | Non lus | غير المقروءة | | | | Ba a karanta ba
Per page | Par page | لكل صفحة | | | | A kowane shafi
Email Outbox | Boîte d'envoi e-mail | صندوق البريد الصادر | | | | Akwatin imel da aka aika
Retry | Réessayer | إعادة المحاولة | | | | Sake gwadawa
Check-out reminders, balances and other alerts for your role. | Rappels de départ, soldes et autres alertes pour votre rôle. | تذكيرات المغادرة والأرصدة وتنبيهات أخرى لدورك. | | | | Tunatarwar fita, ragowar kuɗi da sauran sanarwa don aikinka.
{n} guest(s) due to check out today | {n} client(s) doivent partir aujourd'hui | {n} ضيف(ضيوف) مغادرتهم اليوم | | | | Baƙi {n} za su fita yau
Rooms: {rooms} | Chambres : {rooms} | الغرف: {rooms} | | | | Dakuna: {rooms}
Check-out soon · Room {room} · {guest} | Départ bientôt · Chambre {room} · {guest} | مغادرة قريبًا · الغرفة {room} · {guest} | | | | Fita ba da jimawa ba · Daki {room} · {guest}
Check-out time is {time}. Balance due: GH₵{balance}. | L'heure de départ est {time}. Solde dû : GH₵{balance}. | وقت المغادرة {time}. الرصيد المستحق: GH₵{balance}. | | | | Lokacin fita shi ne {time}. Ragowar kuɗi: GH₵{balance}.
Check-out time reached · Room {room} · {guest} | Heure de départ atteinte · Chambre {room} · {guest} | حان وقت المغادرة · الغرفة {room} · {guest} | | | | Lokacin fita ya yi · Daki {room} · {guest}
Check-out time was {time}. Balance due: GH₵{balance}. | L'heure de départ était {time}. Solde dû : GH₵{balance}. | كان وقت المغادرة {time}. الرصيد المستحق: GH₵{balance}. | | | | Lokacin fita ya kasance {time}. Ragowar kuɗi: GH₵{balance}.
Late check-out · Room {room} · {guest} | Départ tardif · Chambre {room} · {guest} | مغادرة متأخرة · الغرفة {room} · {guest} | | | | Fita a makare · Daki {room} · {guest}
{late} past check-out time. Late fee so far: GH₵{fee}. Balance due: GH₵{balance}. | {late} après l'heure de départ. Frais de retard : GH₵{fee}. Solde dû : GH₵{balance}. | {late} بعد وقت المغادرة. رسوم التأخير حتى الآن: GH₵{fee}. الرصيد المستحق: GH₵{balance}. | | | | {late} bayan lokacin fita. Kuɗin jinkiri: GH₵{fee}. Ragowar kuɗi: GH₵{balance}.
Unpaid balance at check-out · Room {room} · {guest} | Solde impayé au départ · Chambre {room} · {guest} | رصيد غير مدفوع عند المغادرة · الغرفة {room} · {guest} | | | | Ragowar kuɗi a fita · Daki {room} · {guest}
Balance due: GH₵{balance}. | Solde dû : GH₵{balance}. | الرصيد المستحق: GH₵{balance}. | | | | Ragowar kuɗi: GH₵{balance}.
Room {room} check-out is due – prepare for cleaning | Départ chambre {room} imminent – préparer le ménage | موعد مغادرة الغرفة {room} – استعد للتنظيف | | | | Lokacin fita daga daki {room} – shirya tsaftacewa
Booking confirmed | Réservation confirmée | تم تأكيد الحجز | | | | An tabbatar da ajiyar wuri
Welcome | Bienvenue | مرحبًا | Akwaaba | Woezɔ | Akwaaba | Barka da zuwa
Check-out reminder | Rappel de départ | تذكير بالمغادرة | | | | Tunatarwar fita
Late check-out notice | Avis de départ tardif | إشعار مغادرة متأخرة | | | | Sanarwar fita a makare
Event booking | Réservation d'événement | حجز فعالية | | | | Ajiyar taro
Invoice | Facture | فاتورة | | | | Takardar kuɗi
Payment received | Paiement reçu | تم استلام الدفعة | | | | An karɓi biyan kuɗi
Dear | Cher/Chère | عزيزي/عزيزتي | | | | Ya
Thank you for your booking. We look forward to welcoming you. | Merci pour votre réservation. Nous avons hâte de vous accueillir. | شكرًا لحجزك. نتطلع إلى استقبالك. | | | | Na gode da ajiyar wurin ku. Muna sa ran maraba da ku.
Your invoice is attached. | Votre facture est jointe. | فاتورتك مرفقة. | | | | An haɗa takardar kuɗin ku.
After the check-out time a late check-out fee may apply: free during the grace period, then a percentage of the nightly rate. | Après l'heure de départ, des frais de départ tardif peuvent s'appliquer : gratuit pendant la période de grâce, puis un pourcentage du tarif nuitée. | بعد وقت المغادرة قد تُطبَّق رسوم مغادرة متأخرة: مجانًا خلال فترة السماح ثم نسبة من سعر الليلة. | | | | Bayan lokacin fita ana iya karɓar kuɗin fita a makare: kyauta a lokacin yafewa, sannan kashi na farashin dare.
Welcome! You are now checked in. We hope you enjoy your stay. | Bienvenue ! Vous êtes enregistré(e). Nous espérons que votre séjour vous plaira. | أهلًا بك! تم تسجيل وصولك. نتمنى لك إقامة سعيدة. | | | | Barka da zuwa! An shigar da ku. Muna fatan za ku ji daɗin zamanku.
Restaurant and laundry charges can be added to your final bill. Everything must be settled before check-out. | Les frais de restaurant et de blanchisserie peuvent être ajoutés à votre facture finale. Tout doit être réglé avant le départ. | يمكن إضافة رسوم المطعم والغسيل إلى فاتورتك النهائية. يجب تسوية كل شيء قبل المغادرة. | | | | Ana iya ƙara kuɗin abinci da wanki a takardar kuɗin ku ta ƙarshe. Dole a biya komai kafin fita.
Thank you for staying with us. We hope to see you again soon! | Merci d'avoir séjourné chez nous. À bientôt ! | شكرًا لإقامتك معنا. نأمل أن نراك قريبًا! | | | | Na gode da zama tare da mu. Muna fatan sake ganin ku nan ba da daɗewa ba!
Your final invoice is attached. | Votre facture finale est jointe. | فاتورتك النهائية مرفقة. | | | | An haɗa takardar kuɗin ku ta ƙarshe.
Please find your invoice attached. | Veuillez trouver votre facture en pièce jointe. | تجد فاتورتك مرفقة. | | | | Ga takardar kuɗin ku a haɗe.
Due date | Date d'échéance | تاريخ الاستحقاق | | | | Ranar biya
Thank you! We have received your payment. | Merci ! Nous avons bien reçu votre paiement. | شكرًا لك! لقد استلمنا دفعتك. | | | | Na gode! Mun karɓi kuɗin ku.
This is a friendly reminder that your check-out time is approaching. | Petit rappel : votre heure de départ approche. | تذكير ودّي بأن وقت مغادرتك يقترب. | | | | Tunatarwa ce cewa lokacin fitar ku ya kusa.
Your check-out time has passed. A late check-out fee may apply. | Votre heure de départ est dépassée. Des frais de départ tardif peuvent s'appliquer. | تجاوزت وقت المغادرة. قد تُطبَّق رسوم مغادرة متأخرة. | | | | Lokacin fitar ku ya wuce. Ana iya karɓar kuɗin fita a makare.
Please settle your bill at the front desk before check-out. | Veuillez régler votre facture à la réception avant le départ. | يرجى تسوية فاتورتك في مكتب الاستقبال قبل المغادرة. | | | | Da fatan a biya takardar kuɗin ku a ofishin karɓar baƙi kafin fita.
Thank you for choosing us for your event. | Merci de nous avoir choisis pour votre événement. | شكرًا لاختيارك لنا لفعاليتك. | | | | Na gode da zaɓar mu don taronku.
Sent by | Envoyé par | أُرسل بواسطة | | | | An aika ta
Open | Ouvrir | فتح | Bue | Ʋu | | Buɗe
Method | Méthode | الطريقة | | | | Hanya
Cash | Espèces | نقد | Sika | | | Kuɗi
MTN Mobile Money | MTN Mobile Money | MTN موبايل موني | | | | MTN Mobile Money
Telecel Cash | Telecel Cash | تيليسل كاش | | | | Telecel Cash
AirtelTigo Money | AirtelTigo Money | إيرتل تيغو موني | | | | AirtelTigo Money
Mobile money (other) | Mobile Money (autre) | محفظة إلكترونية (أخرى) | | | | Mobile money (wani)
Card (POS terminal) | Carte (TPE) | بطاقة (جهاز نقاط البيع) | | | | Kati (na'urar POS)
Bank transfer | Virement bancaire | تحويل مصرفي | | | | Canja wurin banki
Cheque | Chèque | شيك | | | | Cak
Online – Paystack (card / mobile money) | En ligne – Paystack (carte / Mobile Money) | عبر الإنترنت – Paystack (بطاقة / محفظة) | | | | Ta intanet – Paystack (kati / mobile money)
How was it paid? (cash · mobile money · POS · bank) | Comment a-t-il été payé ? (espèces · Mobile Money · TPE · banque) | كيف تم الدفع؟ (نقد · محفظة · نقاط بيع · بنك) | | | | Yaya aka biya? (kuɗi · mobile money · POS · banki)
Online | En ligne | عبر الإنترنت | | | | Ta intanet
Offline | Hors ligne | دون إنترنت | | | | Ba ta intanet ba
Channel | Canal | القناة | | | | Hanya
Billing | Facturation | الفوترة | | | | Lissafi
Unbilled | Non facturé | غير مفوتر | | | | Ba a yi lissafi ba
On Final Bill | Sur la facture finale | على الفاتورة النهائية | | | | A takardar kuɗi ta ƙarshe
Loyalty points | Points de fidélité | نقاط الولاء | | | | Maki na aminci
Optional – earned automatically at check-out | Facultatif – gagnés automatiquement au départ | اختياري – تُكتسب تلقائيًا عند المغادرة | | | | Zaɓi – ana samun sa kai tsaye lokacin fita
Booking {code} created for {guest}. | Réservation {code} créée pour {guest}. | تم إنشاء الحجز {code} للضيف {guest}. | | | | An ƙirƙiri ajiyar wuri {code} don {guest}.
{guest} checked into {room}. | {guest} est installé(e) dans {room}. | تم تسجيل وصول {guest} إلى {room}. | | | | An shigar da {guest} a {room}.
Arrival date is {date}. Early check-in isn't allowed. | La date d'arrivée est le {date}. L'arrivée anticipée n'est pas autorisée. | تاريخ الوصول هو {date}. لا يُسمح بالوصول المبكر. | | | | Ranar isowa ita ce {date}. Ba a yarda da shiga da wuri ba.
Only pending or confirmed reservations can be checked in. | Seules les réservations en attente ou confirmées peuvent être enregistrées. | يمكن تسجيل وصول الحجوزات المعلقة أو المؤكدة فقط. | | | | Ana iya shigar da ajiyar wuri da ke jira ko aka tabbatar kawai.
No clean, available room of this type. Check housekeeping. | Aucune chambre propre et disponible de ce type. Vérifiez le ménage. | لا توجد غرفة نظيفة ومتاحة من هذا النوع. راجع التدبير المنزلي. | | | | Babu daki mai tsabta kuma akwai na wannan nau'in. Duba tsaftacewa.
Guest is not checked in. | Le client n'est pas enregistré. | الضيف غير مسجَّل الوصول. | | | | Ba a shigar da baƙo ba.
This guest is not checked in. | Ce client n'est pas enregistré. | هذا الضيف غير مسجَّل الوصول. | | | | Ba a shigar da wannan baƙon ba.
That room has no checked-in guest. | Cette chambre n'a aucun client enregistré. | لا يوجد ضيف مسجَّل في هذه الغرفة. | | | | Babu baƙon da aka shigar a wannan ɗakin.
Settle the outstanding balance of GH₵{balance} before check-out. | Réglez le solde de GH₵{balance} avant le départ. | سدّد الرصيد المتبقي GH₵{balance} قبل المغادرة. | | | | Biya ragowar GH₵{balance} kafin fita.
Checked out. Invoice {number} is settled. | Départ effectué. La facture {number} est réglée. | تمت المغادرة. تمت تسوية الفاتورة {number}. | | | | An fita. An biya takardar kuɗi {number}.
Late check-out approved until {time}. | Départ tardif approuvé jusqu'à {time}. | تمت الموافقة على المغادرة المتأخرة حتى {time}. | | | | An amince da fita a makare har zuwa {time}.
{n} service(s) added to the final bill. | {n} service(s) ajouté(s) à la facture finale. | تمت إضافة {n} خدمة إلى الفاتورة النهائية. | | | | An ƙara ayyuka {n} a takardar kuɗi ta ƙarshe.
Order {code} placed. | Commande {code} passée. | تم تقديم الطلب {code}. | | | | An aika odar {code}.
Added to invoice {number}. | Ajouté à la facture {number}. | أُضيف إلى الفاتورة {number}. | | | | An ƙara a takardar kuɗi {number}.
Event {name} booked for {client}. | Événement {name} réservé pour {client}. | تم حجز الفعالية {name} للعميل {client}. | | | | An yi ajiyar taro {name} don {client}.
Order is empty or already billed. | La commande est vide ou déjà facturée. | الطلب فارغ أو تمت فوترته. | | | | Odar babu komai ko an riga an yi lissafi.
Invoice queued for emailing. It is sent now, or automatically when the internet is back. | Facture mise en file d'envoi. Elle part maintenant, ou automatiquement au retour d'Internet. | وُضعت الفاتورة في قائمة الإرسال. تُرسل الآن أو تلقائيًا عند عودة الإنترنت. | | | | An saka takardar kuɗi a layi. Ana aikawa yanzu, ko kai tsaye idan intanet ta dawo.
This invoice has no email address. | Cette facture n'a pas d'adresse e-mail. | لا يوجد بريد إلكتروني لهذه الفاتورة. | | | | Wannan takardar kuɗi ba ta da adireshin imel.
Email sent. | E-mail envoyé. | تم إرسال البريد. | | | | An aika imel.
Still can't send (no internet or email server?). It will keep retrying automatically. | Envoi impossible (pas d'Internet ou de serveur e-mail ?). Nouvelles tentatives automatiques. | تعذر الإرسال (لا إنترنت أو خادم بريد؟). ستستمر المحاولة تلقائيًا. | | | | Har yanzu ba za a iya aikawa ba (babu intanet?). Za a ci gaba da gwadawa kai tsaye.
No rooms of this type are free for those dates any more. Please pick another. | Plus de chambre libre de ce type à ces dates. Veuillez en choisir une autre. | لم تعد هناك غرف متاحة من هذا النوع في هذه التواريخ. يرجى اختيار نوع آخر. | | | | Babu sauran dakuna na wannan nau'in a waɗannan kwanakin. Da fatan a zaɓi wani.
That room was just taken. Please choose another. | Cette chambre vient d'être prise. Veuillez en choisir une autre. | تم حجز هذه الغرفة للتو. يرجى اختيار غرفة أخرى. | | | | An ɗauki wannan ɗakin yanzu. Da fatan a zaɓi wani.
Only a manager or administrator can waive a late check-out fee. | Seul un responsable ou un administrateur peut annuler les frais de départ tardif. | يمكن للمدير أو المسؤول فقط إعفاء رسوم المغادرة المتأخرة. | | | | Manaja ko mai gudanarwa ne kawai zai iya yafe kuɗin fita a makare.
Only checked-in guests can put an order on their final bill. Choose 'Pay now'. | Seuls les clients enregistrés peuvent mettre une commande sur leur facture finale. Choisissez « Payer maintenant ». | يمكن للضيوف المسجَّلين فقط إضافة الطلب إلى فاتورتهم النهائية. اختر «ادفع الآن». | | | | Baƙin da aka shigar ne kawai za su iya ƙara odar a takardar kuɗinsu ta ƙarshe. Zaɓi 'Biya yanzu'.
This transaction ID has already been recorded. | Cet ID de transaction a déjà été enregistré. | تم تسجيل رقم العملية هذا مسبقًا. | | | | An riga an yi rikodin wannan lambar ciniki.
Choose a payment method. | Choisissez un mode de paiement. | اختر طريقة الدفع. | | | | Zaɓi hanyar biyan kuɗi.
Enter the mobile money number the payment came from. | Saisissez le numéro Mobile Money du paiement. | أدخل رقم المحفظة الذي جاء منه الدفع. | | | | Shigar da lambar mobile money da aka biya daga ita.
Guest · Checked in | Client · Arrivé | الضيف · مسجَّل الوصول | | | | Baƙo · An shiga
Code | Code | الرمز | | | | Lamba
Room Type | Type de chambre | نوع الغرفة | | | | Nau'in Daki
Source | Source | المصدر | | | | Tushe
No-show risk | Risque de non-présentation | خطر عدم الحضور | | | | Haɗarin rashin zuwa
Rating | Note | التقييم | | | | Kima
Comment | Commentaire | التعليق | | | | Sharhi
Category | Catégorie | الفئة | | | | Rukuni
Priority | Priorité | الأولوية | | | | Fifiko
Reservation | Réservation | الحجز | | | | Ajiyar wuri
Hotels | Hôtels | الفنادق | Ahɔhodan | Amedzrodzixɔwo | | Otal-otal
Amount | Montant | المبلغ | | | | Adadin kuɗi
Date | Date | التاريخ | Da | Ŋkeke | | Kwanan wata
Paid At | Payé le | تاريخ الدفع | | | | Ranar biya
Reference | Référence | المرجع | | | | Bayani
"""

ROWS = ROWS + """
Apply | Appliquer | تطبيق | | | | Aiwatar
Discounts | Réductions | الخصومات | | | | Rangwame
Walk-in | Sans réservation | زائر بدون حجز | | | | Baƙon da bai yi ajiya ba
Direct | Direct | مباشر | | | | Kai tsaye
Online travel agent | Agence de voyage en ligne | وكالة سفر عبر الإنترنت | | | | Kamfanin tafiye-tafiye na intanet
Event package | Forfait événement | باقة فعالية | | | | Kunshin taro
Corporate | Entreprise | شركات | | | | Kamfani
Conference | Conférence | مؤتمر | | | | Taro na manyan mutane
Wedding | Mariage | زفاف | | | | Aure
Concert | Concert | حفلة موسيقية | | | | Kide-kide
Birthday / Party | Anniversaire / Fête | عيد ميلاد / حفلة | | | | Ranar haihuwa / Biki
Exhibition | Exposition | معرض | | | | Baje kolin
Gala dinner | Dîner de gala | عشاء احتفالي | | | | Liyafar gala
Check-out clean | Nettoyage après départ | تنظيف بعد المغادرة | | | | Tsaftacewa bayan fita
Daily service | Service quotidien | خدمة يومية | | | | Hidimar yau da kullum
Deep clean | Nettoyage en profondeur | تنظيف عميق | | | | Tsaftacewa sosai
Turndown | Service de couverture | تحضير الغرفة للنوم | | | | Shirya gado da yamma
Inspection | Inspection | تفتيش | | | | Dubawa
General Manager | Directeur général | المدير العام | | | | Babban Manaja
Front Desk | Réception | موظف الاستقبال | | | | Ma'aikacin Liyafa
Restaurant / F&B | Restaurant / Restauration | المطعم / الأغذية | | | | Gidan abinci
Events Coordinator | Coordinateur d'événements | منسق الفعاليات | | | | Mai Tsara Taruka
Collected | Collecté | تم الاستلام | | | | An karɓa
Front of house | Accueil | واجهة الفندق | | | | Gaban otal
Hospitality | Hospitalité | الضيافة | | | | Baƙunci
Front office | Réception | مكتب الاستقبال | | | | Ofishin Karɓar Baƙi
Rooms & property | Chambres et propriété | الغرف والعقارات | | | | Dakuna da kadara
Housekeeping & maintenance | Ménage et maintenance | التدبير المنزلي والصيانة | | | | Tsaftacewa da gyara
Restaurant & POS | Restaurant et caisse | المطعم ونقطة البيع | | | | Gidan abinci da POS
Invoices & payments | Factures et paiements | الفواتير والمدفوعات | | | | Takardun kuɗi da biyan kuɗi
AI command center & concierge | Centre de commande IA et concierge | مركز القيادة الذكي والمساعد | | | | Cibiyar umarni ta AI da mataimaki
AI · Revenue intelligence | IA · Analyse des revenus | الذكاء · ذكاء الإيرادات | | | | AI · Hankalin kuɗin shiga
AI · Operations | IA · Opérations | الذكاء · العمليات | | | | AI · Ayyuka
AI · Guest sentiment | IA · Avis clients | الذكاء · مشاعر الضيوف | | | | AI · Ra'ayin baƙi
AI · Event planner | IA · Planificateur d'événements | الذكاء · مخطط الفعاليات | | | | AI · Mai tsara taruka
Staff & roles | Personnel et rôles | الموظفون والأدوار | | | | Ma'aikata da ayyuka
Organization settings | Paramètres de l'organisation | إعدادات المنظمة | | | | Saitunan ƙungiya
Audit trail | Journal d'audit | سجل التدقيق | | | | Bin diddigin bincike
Reservations, guests, check-in/out, guest requests, feedback | Réservations, clients, arrivées/départs, demandes, avis | الحجوزات والضيوف وتسجيل الوصول والمغادرة والطلبات والآراء | | | | Ajiyar wuri, baƙi, shiga/fita, buƙatu, ra'ayoyi
Hotels, room types and live room status | Hôtels, types de chambre et statut en direct | الفنادق وأنواع الغرف وحالة الغرف المباشرة | | | | Otal-otal, nau'in dakuna da matsayin dakuna kai tsaye
Cleaning tasks, maintenance requests | Tâches de ménage, demandes de maintenance | مهام التنظيف وطلبات الصيانة | | | | Ayyukan tsaftacewa, buƙatun gyara
Guest and house laundry orders, price list | Commandes de blanchisserie (clients et maison), tarifs | طلبات الغسيل للضيوف والفندق وقائمة الأسعار | | | | Odar wanki na baƙi da na otal, jerin farashi
Events, venues, tasks, vendors, RSVPs | Événements, salles, tâches, prestataires, réponses | الفعاليات والقاعات والمهام والموردون وتأكيدات الحضور | | | | Taruka, wurare, ayyuka, masu kawowa, tabbacin zuwa
Orders, menu, tables, billing to room | Commandes, menu, tables, facturation chambre | الطلبات والقائمة والطاولات والفوترة على الغرفة | | | | Odar, jerin abinci, teburori, lissafi zuwa daki
Stock, movements, suppliers | Stock, mouvements, fournisseurs | المخزون والحركات والموردون | | | | Kaya, motsi, masu kawowa
Invoices, payments, Paystack, PDF | Factures, paiements, Paystack, PDF | الفواتير والمدفوعات وPaystack وPDF | | | | Takardun kuɗi, biyan kuɗi, Paystack, PDF
Analytics hub (each report also needs its own module) | Centre d'analyses (chaque rapport nécessite aussi son module) | مركز التحليلات (كل تقرير يحتاج وحدته أيضًا) | | | | Cibiyar bincike (kowane rahoto yana buƙatar nasa sashe)
Insights feed and chat assistant (manage = run analysis) | Fil d'analyses et assistant de chat (gérer = lancer l'analyse) | موجز الرؤى ومساعد الدردشة (الإدارة = تشغيل التحليل) | | | | Jerin bayanai da mataimakin hira (sarrafawa = gudanar da bincike)
Forecast, dynamic pricing, no-show risk, guest value | Prévisions, prix dynamiques, risque de non-présentation, valeur client | التوقعات والتسعير الديناميكي وخطر عدم الحضور وقيمة الضيف | | | | Hasashe, farashi mai canzawa, haɗarin rashin zuwa, darajar baƙo
Housekeeping dispatch, stock, menu engineering, anomalies | Répartition du ménage, stock, ingénierie du menu, anomalies | توزيع التنظيف والمخزون وهندسة القائمة والشذوذ | | | | Rabon tsaftacewa, kaya, nazarin jerin abinci, abubuwan da ba su dace ba
Review analysis and reply drafts | Analyse des avis et brouillons de réponse | تحليل المراجعات ومسودات الردود | | | | Nazarin sharhi da daftarin amsa
Attendance, budget, staffing and risk | Participation, budget, personnel et risques | الحضور والميزانية والتوظيف والمخاطر | | | | Halarta, kasafin kuɗi, ma'aikata da haɗari
Create staff, reset passwords, view role matrix | Créer du personnel, réinitialiser les mots de passe, voir la matrice des rôles | إنشاء الموظفين وإعادة تعيين كلمات المرور وعرض مصفوفة الأدوار | | | | Ƙirƙiri ma'aikata, sake saita kalmomin sirri, duba tebur na ayyuka
Company profile, tax, departments | Profil de l'entreprise, taxe, départements | ملف الشركة والضريبة والأقسام | | | | Bayanan kamfani, haraji, sassa
Who did what and when | Qui a fait quoi et quand | من فعل ماذا ومتى | | | | Wanda ya yi me da yaushe
Full control of every module, staff accounts, roles and settings. | Contrôle total de tous les modules, comptes du personnel, rôles et paramètres. | تحكم كامل في جميع الوحدات وحسابات الموظفين والأدوار والإعدادات. | | | | Cikakken iko akan duk sassa, asusun ma'aikata, ayyuka da saituna.
Runs daily operations: manages hotel, events, F&B, staff (not admins); read access to finance, reports and AI. | Gère les opérations quotidiennes : hôtel, événements, restauration, personnel (hors administrateurs) ; lecture des finances, rapports et IA. | يدير العمليات اليومية: الفندق والفعاليات والمطعم والموظفين (عدا المسؤولين) مع صلاحية القراءة للمالية والتقارير والذكاء الاصطناعي. | | | | Yana tafiyar da ayyukan yau da kullum: otal, taruka, abinci, ma'aikata (ba masu gudanarwa ba); karanta kuɗi, rahotanni da AI.
Reservations, guests, check-in/out, laundry, invoices and payments; views rooms, events and guest insights. | Réservations, clients, arrivées/départs, blanchisserie, factures et paiements ; consulte chambres, événements et analyses clients. | الحجوزات والضيوف وتسجيل الوصول والمغادرة والغسيل والفواتير والمدفوعات؛ ويطّلع على الغرف والفعاليات ورؤى الضيوف. | | | | Ajiyar wuri, baƙi, shiga/fita, wanki, takardun kuɗi da biyan kuɗi; yana ganin dakuna, taruka da bayanan baƙi.
Cleaning tasks, maintenance, laundry and linen/amenity stock; views room status. | Tâches de ménage, maintenance, blanchisserie et stock de linge/produits ; consulte le statut des chambres. | مهام التنظيف والصيانة والغسيل ومخزون الأغطية والمستلزمات؛ ويطّلع على حالة الغرف. | | | | Ayyukan tsaftacewa, gyara, wanki da kayan lilin; yana ganin matsayin dakuna.
POS orders, menu, tables and food stock; views in-house guests, events and reports for F&B. | Commandes de caisse, menu, tables et stock alimentaire ; consulte les clients présents, événements et rapports restauration. | طلبات نقاط البيع والقائمة والطاولات ومخزون الطعام؛ ويطّلع على الضيوف المقيمين والفعاليات وتقارير المطعم. | | | | Odar POS, jerin abinci, teburori da kayan abinci; yana ganin baƙin da ke ciki, taruka da rahotannin abinci.
Invoices, payments, reports and the audit trail; read-only visibility of operations. | Factures, paiements, rapports et journal d'audit ; visibilité en lecture seule des opérations. | الفواتير والمدفوعات والتقارير وسجل التدقيق؛ مع رؤية للعمليات للقراءة فقط. | | | | Takardun kuɗi, biyan kuɗi, rahotanni da bin diddigin bincike; ganin ayyuka kawai.
Events, venues, tasks, vendors and the AI event planner; views menus and event reports. | Événements, salles, tâches, prestataires et planificateur IA ; consulte les menus et rapports d'événements. | الفعاليات والقاعات والمهام والموردون ومخطط الفعاليات الذكي؛ ويطّلع على القوائم وتقارير الفعاليات. | | | | Taruka, wurare, ayyuka, masu kawowa da AI mai tsara taruka; yana ganin jerin abinci da rahotannin taro.
Free grace period (minutes) | Période de grâce gratuite (minutes) | فترة السماح المجانية (بالدقائق) | | | | Lokacin yafewa kyauta (mintuna)
Minimum fee once the grace period ends (GH₵) | Frais minimum après la période de grâce (GH₵) | الحد الأدنى للرسوم بعد انتهاء فترة السماح (GH₵) | | | | Mafi ƙarancin kuɗi bayan lokacin yafewa (GH₵)
Maximum fee (% of nightly rate) | Frais maximum (% du tarif nuitée) | الحد الأقصى للرسوم (% من سعر الليلة) | | | | Mafi yawan kuɗi (% na farashin dare)
Waive for VIP guests | Exonérer les clients VIP | إعفاء ضيوف VIP | | | | Yafe wa baƙin VIP
Leave empty to apply to every hotel | Laisser vide pour tous les hôtels | اتركه فارغًا ليشمل كل الفنادق | | | | Bar fanko don ya shafi duk otal
Policy | Politique | السياسة | | | | Manufa
Rules | Règles | القواعد | | | | Dokoki
Enabled | Activé | مفعّل | | | | An kunna
Window | Plage | النطاق | | | | Lokaci
All hotels | Tous les hôtels | كل الفنادق | | | | Duk otal
Default | Par défaut | افتراضي | | | | Na asali
State | État | الحالة | | | | Yanayi
Only missing | Manquantes seulement | المفقودة فقط | | | | Waɗanda suka rage kawai
Export JSON | Exporter en JSON | تصدير JSON | | | | Fitar da JSON
Import JSON | Importer un JSON | استيراد JSON | | | | Shigo da JSON
Old password | Ancien mot de passe | كلمة المرور القديمة | | | | Tsohuwar kalmar sirri
New password | Nouveau mot de passe | كلمة المرور الجديدة | | | | Sabuwar kalmar sirri
New password confirmation | Confirmation du nouveau mot de passe | تأكيد كلمة المرور الجديدة | | | | Tabbatar da sabuwar kalmar sirri
Enter the same password as before, for verification. | Saisissez le même mot de passe que précédemment, pour vérification. | أدخل كلمة المرور نفسها مرة أخرى للتأكد. | | | | Shigar da kalmar sirri iri ɗaya don tabbatarwa.
Choose a strong password you don’t use anywhere else. | Choisissez un mot de passe fort que vous n'utilisez nulle part ailleurs. | اختر كلمة مرور قوية لا تستخدمها في أي مكان آخر. | | | | Zaɓi kalmar sirri mai ƙarfi da ba ka amfani da ita a wani wuri.
Use 8+ characters with upper & lower case, a number and a symbol. | Utilisez 8 caractères ou plus avec majuscules, minuscules, un chiffre et un symbole. | استخدم 8 أحرف أو أكثر مع أحرف كبيرة وصغيرة ورقم ورمز. | | | | Yi amfani da haruffa 8 ko fiye tare da manya da ƙanana, lamba da alama.
Show / hide | Afficher / masquer | إظهار / إخفاء | | | | Nuna / ɓoye
Generate a strong password | Générer un mot de passe fort | إنشاء كلمة مرور قوية | | | | Ƙirƙiri kalmar sirri mai ƙarfi
Contact | Contact | جهة الاتصال | | | | Tuntuɓa
Number | Numéro | الرقم | | | | Lamba
Orders | Commandes | الطلبات | | | | Odar
Account | Compte | الحساب | | | | Asusu
Access & role | Accès et rôle | الوصول والدور | | | | Shiga da aiki
Security | Sécurité | الأمان | | | | Tsaro
Receive email alerts | Recevoir les alertes par e-mail | تلقي تنبيهات البريد | | | | Karɓi faɗakarwar imel
Balance due | Solde dû | الرصيد المستحق | | | | Ragowar kuɗi
Total | Total | الإجمالي | Nyinaa | | | Jimilla
"""

> Identity note (2026-12-12): products are now identified by the UPI — see docs/upi-v5/UPI-CONSUMER-CONTRACT.md. IDs below are as recorded at the time.

# Packet C - Dutch (nl-NL) native playbook for envision-connect.com

Lane: R&D T2 (Opus). Checked on: 2026-09-25. Labels: **[V]** = verified this session (URL read, or a search-result snippet from the named source, 2026-09-25); **[R]** = reported / domain knowledge, not re-read this session. Native reviewer or counsel must confirm [R] items before launch.

## 0. Source-access log (limits)

| Site | Result 2026-09-25 | Used for |
|---|---|---|
| dustin.nl (centralpoint.nl now 301-redirects here: Centralpoint became Dustin) | Read: home, /group/hardware/server-opslag, /opslag-interne-externe, /printers-benodigdheden, /netwerken, one product URL | register, VAT label, stock/CTA wording, category names, footer identity block |
| alternate.nl | Read: home, /Hardware, /Registered-geheugen | register, category tree, delivery promise, footer, payment/trust marks |
| bechtle.com/nl | Read: home, notebooks category | register, "excl. btw", meta-title pattern |
| azerty.nl, informatique.nl, megekko.nl, coolblue.nl, copaco, insight.com/nl, tweakers.net | **Blocked** (Cloudflare/bot checks, 403/405). The checks were not bypassed. Azerty facts come only from search snippets of azerty.nl pages. Coolblue facts come via Reclame Code Commissie / press. | partial |
| onzetaal.nl, taaladvies.net | Read | typography |
| ondernemersplein.overheid.nl, acm.nl, belastingdienst.nl, thuiswinkel.org, webwinkelkeur.nl (read); autoriteitpersoonsgegevens.nl, ideal.nl, billink.nl (snippets) | Read / snippets | legal + trust |
| blackkite.nl (read), Upwork, vertaalbureau-perfect.nl, Textwerk (snippets); proz.com blocked | Read / snippets | rates |

## 1. Register and tone

### What the live sites do [V 2026-09-25]

| Site | Register | Evidence (verbatim) | Price label | Delivery wording | CTA / nav |
|---|---|---|---|---|---|
| dustin.nl (B2B) | **Mixed**: system UI uses "u", editorial copy uses "je" | "U hebt geen vergelijklijsten" vs "Heeft je bedrijf behoefte aan een nieuwe server?", "Heb je vragen over ons assortiment servers?" | "€ 399,50 Excl. btw" | "Levering binnen 1-2 werkdagen"; "5 op voorraad Kan meteen worden verzonden"; "Op voorraad bij leverancier Kan binnen 48 uur worden verzonden"; "Beschikbaar als backorder Wacht op bevestiging van levering" | "Voeg toe", "Vergelijk", "Winkelwagen", "Zoek naar producten", "Log in", "Registreer" |
| alternate.nl (B2C+B2B) | "je" | category copy, "Ontvang de beste aanbiedingen en speciale acties via onze exclusieve nieuwsbrief" | "Alle prijzen zijn inclusief BTW en thuiskopieheffing, exclusief eventuele verzendkosten..." | "Voor 22.00 uur besteld, dezelfde dag verzonden"; "Leverbaar binnen 1-3 werkdagen"; "Op voorraad" | "Winkelwagen", "Mijn account", "Webshop doorzoeken" |
| bechtle.com/nl (B2B) | mostly neutral, "je" where used | "Waar vind je ons?", "Koop het optimale zakelijke notebook" | "€ 1.306,00 (excl. btw)" | not captured | "Winkelwagen", "Productvergelijking", "Meer informatie" |
| azerty.nl (B2B arm) | [V snippet] business ordering page | quotes via "offerte@azerty.nl" with artikelnummer + gewenst aantal | subtotals "excl. BTW" | not captured | separate "Algemene voorwaarden zakelijk" / "consumenten" |
| coolblue.nl (B2C contrast) | "je" | "We doen ons best om je bestelling de volgende dag te leveren..." | incl. btw | "Voor 23.59 uur besteld, morgen gratis bezorgd" (ruled misleading when unqualified; see §4) | not captured |

Dutch copywriting sources agree that the market has moved to "je", including banks (ING) and Coolblue, and that consistency matters more than which form you pick [V: care.nl, burokoorts.nl, doyoucopy.nl snippets].

### Recommendation: use **"je/jouw"** in a professional-informal tone, with one register everywhere

1. In 2026 the market norm for Dutch IT commerce, B2B included, is "je": Bechtle, Dustin's editorial copy, Alternate and Coolblue Zakelijk all use it. "u" now reads as older or public-sector.
2. LLMs fall back on formal "u kunt ..." chains, which is the strongest single sign of a translated site. Locking "je" forces the model to rewrite rather than transliterate.
3. Dustin's split between "u" and "je" is exactly the inconsistency the founder fears. Do not copy it.
4. Legal texts (algemene voorwaarden, privacyverklaring) are written in the **third person** ("Afnemer", "Klant", "Envision Connect"). That avoids the u/je question legitimately.
5. Exception: if the founder targets public sector or large-enterprise tenders, choose "u". In that case use it everywhere, and any "je" is a judge failure.

Tone rules: short sentences, CTAs that start with a verb, no exclamation marks, no "Wij zijn blij om...", no superlatives without proof. Use imperatives in the UI ("Bestel", "Vraag offerte aan"). Infinitive or noun forms on buttons are also fine ("Toevoegen", "In winkelwagen").

### Core UI / commerce strings EN -> NL (70)

Source key: D = dustin.nl, A = alternate.nl, B = bechtle.com/nl, Az = azerty.nl (snippet), L = law text, [R] = recommended, not seen verbatim this session.

| # | EN | NL (recommended) | Seen as / source |
|---|---|---|---|
| 1 | Cart | Winkelwagen | D, A, B [V] |
| 2 | Add to cart | In winkelwagen | D uses "Voeg toe" [V]; "In winkelwagen" is the market standard [R] |
| 3 | Checkout | Afrekenen | [R] |
| 4 | Place order (B2B) / (B2C legal) | Bestelling plaatsen / for consumers: "Bestelling met betalingsverplichting" or "Bestellen en betalen" | [R] art. 6:230v BW |
| 5 | Request a quote | Offerte aanvragen | Az "offerte" [V snippet] |
| 6 | Add to quote list | Toevoegen aan offertelijst | [R] |
| 7 | Quote | Offerte (de) | Az [V snippet] |
| 8 | Price on request | Prijs op aanvraag | [R] |
| 9 | ex VAT | excl. btw | D "Excl. btw", B "(excl. btw)" [V] |
| 10 | incl VAT | incl. btw | A [V] |
| 11 | Show prices incl./excl. VAT | Prijzen incl. btw / Prijzen excl. btw (toggle) | [R] |
| 12 | In stock | Op voorraad | D, A [V] |
| 13 | In stock at supplier | Op voorraad bij leverancier | D [V] |
| 14 | Backorder | Beschikbaar als backorder | D [V] |
| 15 | Ships immediately | Direct leverbaar / Kan meteen worden verzonden | D [V] |
| 16 | Delivery time | Levertijd | [R] |
| 17 | Lead time | Levertijd (B2B) / doorlooptijd | [R] |
| 18 | Delivered in 1-3 business days | Leverbaar binnen 1-3 werkdagen | A [V] |
| 19 | Business days | werkdagen | D, A [V] |
| 20 | Ordered before 16:00, shipped same day | Voor 16.00 uur besteld, dezelfde werkdag verzonden | pattern from A [V] |
| 21 | SKU | Artikelnummer | Az "artikelnummer" [V snippet] |
| 22 | Part number / MPN | Fabrikantnummer (D writes "Onderdeelnummer fabrikant") | D [V]; "Fabrikantnummer" is shorter [R] |
| 23 | EAN | EAN / EAN-code | [R] |
| 24 | Datasheet | Datasheet / productblad (pdf) | [R] |
| 25 | Specifications | Specificaties | [R] |
| 26 | Description | Omschrijving / Productbeschrijving | [R] |
| 27 | Compare | Vergelijk | D [V] |
| 28 | Product comparison | Productvergelijking | B [V] |
| 29 | Favourites / wishlist | Favorieten | D [V] |
| 30 | Brand | Merk (D's filter uses "Fabrikant") | D [V] |
| 31 | Category | Categorie | [R] |
| 32 | Search placeholder | Zoek naar producten | D [V] |
| 33 | Search all departments | Zoek in alle categorieën | [R] |
| 34 | Sort by | Sorteer op | D [V] |
| 35 | Show more | Toon meer | D [V] |
| 36 | Showing 18 of 109 products | 18 van 109 producten | D "Toont 18 van 109 producten" [V] (the verb form is stiff; drop it) |
| 37 | My account | Mijn account | A [V] |
| 38 | Log in / Register | Inloggen / Registreren | D "Log in", "Registreer" [V] |
| 39 | Order tracking | Bestelstatus / Track & trace | A [V] |
| 40 | Returns | Retourneren | A [V] |
| 41 | Terms and conditions | Algemene voorwaarden | A [V]; D "Verkoopvoorwaarden", B "Leverings- en betalingsvoorwaarden" [V] |
| 42 | Privacy policy | Privacyverklaring | B [V]; D "Privacybeleid" [V] |
| 43 | Cookie policy / preferences | Cookiebeleid / Cookievoorkeuren | D [V]; A "Cookie-voorkeuren" (hyphen unnecessary) [V] |
| 44 | Contact | Contact | D [V] |
| 45 | About us | Over ons | [R] |
| 46 | FAQ | Veelgestelde vragen | Az [V snippet] |
| 47 | Customer service | Klantenservice | A [V] |
| 48 | VAT number | Btw-nummer (form label); btw-identificatienummer (legal) | Belastingdienst [V] |
| 49 | Company name | Bedrijfsnaam | [R] |
| 50 | Chamber of Commerce number | KvK-nummer | D "KvK-nummer 09078252" [V] |
| 51 | Invoice | Factuur | [R] |
| 52 | Pay on invoice | Op rekening / Betalen op factuur | Billink "zakelijk betalen op factuur" [V snippet] |
| 53 | Purchase order number | Inkoopordernummer / "Je referentie (PO-nummer)" | [R] |
| 54 | Volume discount | Staffelkorting | [R] |
| 55 | Tier pricing | Staffelprijzen | [R] |
| 56 | Free delivery over EUR 250 | Gratis verzending vanaf € 250 excl. btw | [R] |
| 57 | Shipping costs | Verzendkosten | A [V] |
| 58 | Secure payment | Veilig betalen | [R] |
| 59 | Newsletter | Nieuwsbrief | A [V] |
| 60 | Unsubscribe | Afmelden | [R] |
| 61 | Sitemap | Sitemap | [R] |
| 62 | 404 title | Pagina niet gevonden | [R] |
| 63 | Back to home | Terug naar de homepage | [R] |
| 64 | Complaints | Klachten | A [V] |
| 65 | Business customers | Zakelijke klanten / Zakelijk | B "voor bedrijven", Az "Zakelijk" [V] |
| 66 | Quantity | Aantal | Az [V snippet] |
| 67 | Subtotal / Total | Subtotaal / Totaal | [R] |
| 68 | Warranty | Garantie | [R] |
| 69 | Refurbished | Refurbished | A [V] |
| 70 | Deals | Acties / Aanbiedingen | A [V] |

## 2. IT terminology conventions and starter termbase

### Conventions (evidence)
- Dutch IT commerce keeps many English nouns but writes them **Dutch-style**: lowercase in running text, and Dutch plurals such as "switches" or "SSD's" / "CPU's" (apostrophe after a capital abbreviation) [V: Alternate "SSD's", "CPU's"; Dustin "SSD's"].
- The Dutch word is used wherever a common native one exists: geheugen, harde schijf, voeding, moederbord, behuizing, toetsenbord, muis, kabel, monitor/beeldscherm [V Alternate /Hardware].
- For graphics cards, Alternate uses **"Grafische kaarten"** [V] and "videokaart" is equally common (Tweakers "Videokaarten" [R], blocked this session). Choose **videokaart** and keep it everywhere.
- For server memory, "servergeheugen" is the correct compound (bol.com, renewtech.nl, Amazon.nl Kingston titles) [V search]. Smaller shops write "Server geheugen" (spareit.nl, serverzaak.nl) [V]. That split is **Engelse ziekte**; do not copy it.
- Even large sites make mistakes. Alternate writes "PC behuizingen", "Monitor accessoires", "Printer accessoires" (should be pc-behuizingen, monitoraccessoires, printeraccessoires). Dustin writes "Harde schijf accessoires", "Diskette stations", "Kleuren laserprinters" [V]. Our bar is higher than theirs.
- Dustin product names such as "Synology DiskStation DS1823XS+ data-opslag-server NAS Tower ... Zwart" are Icecat auto-titles [V search]. They show what NOT to generate.

### Termbase (Keep EN = stays English/international; Art = de/het; "de/het" = both accepted)

| # | EN | NL | Keep EN | Art | Note / source |
|---|---|---|---|---|---|
| 1 | Server | server | Y | de | A, D [V] |
| 2 | Rack server | rackserver | Y | de | D "Rack servers" [V]; write as one word |
| 3 | Tower server | towerserver | Y | de | D "Torenservers" [V]; "towerserver" more common [R] |
| 4 | Workstation | workstation | Y | de/het | A "Servers en workstations" [V] |
| 5 | Server components | servercomponenten | - | de | A "Server componenten" (split, wrong) [V] |
| 6 | Server & ECC Memory | Servergeheugen (ECC) | - | het | bol, Amazon.nl [V] |
| 7 | Memory / RAM | geheugen / RAM-geheugen | RAM Y | het | A "Geheugen"; bol "RAM-geheugen" [V] |
| 8 | Registered memory (RDIMM) | registered geheugen (RDIMM) | Y | het | A [V] |
| 9 | Laptop memory (SO-DIMM) | laptopgeheugen (SO-DIMM) | - | het | [R] |
| 10 | Memory module | geheugenmodule | - | de | bol [V] |
| 11 | Memory card | geheugenkaart | - | de | A [V] |
| 12 | USB flash drive | USB-stick | - | de | A "USB sticks" (hyphen missing) [V] |
| 13 | Internal Hard Drives (HDD) | Interne harde schijven (HDD) | - | de | D verbatim [V] |
| 14 | External hard drive | externe harde schijf | - | de | A, D [V] |
| 15 | Hard drive | harde schijf (pl. harde schijven) | HDD Y | de | [V] |
| 16 | SSD | SSD (pl. SSD's) | Y | de | A, D [V] |
| 17 | Internal SSD | interne SSD | Y | de | [R] |
| 18 | External SSD | externe SSD | Y | de | A "Externe SSD's" [V] |
| 19 | NVMe SSD | NVMe-SSD | Y | de | hyphen after abbreviation [V Onze Taal rule] |
| 20 | Drive enclosure | schijfbehuizing / HDD- en SSD-behuizing | - | de | D "HDD- & SSD-behuizingen" [V] |
| 21 | Hard drive accessories | accessoires voor harde schijven | - | de | replaces D "Harde schijf accessoires" [V] |
| 22 | Optical drive | optische drive / dvd-brander | - | de | A "Drives" [V] |
| 23 | Storage | opslag | - | de | D "Opslag" [V] |
| 24 | NAS | NAS (pl. NAS-systemen) | Y | de | A, D [V] |
| 25 | Rackmount NAS | rackmount-NAS | Y | de | D "Rackmount NAS" [V] |
| 26 | DAS / SAN | DAS / SAN | Y | de | D [V] |
| 27 | Tape drive | tapedrive | Y | de | [R] |
| 28 | UPS | UPS (noodstroomvoeding) | Y | de | A, D [V]; explain "noodstroomvoeding" once in copy [R] |
| 29 | Replacement battery | vervangende accu | - | de | D keeps "Replacement Battery Cartridge" in the title [V] |
| 30 | Power supply (PSU) | voeding | - | de | A "Voedingen" [V] |
| 31 | Server power supply | servervoeding | - | de | [R] |
| 32 | PDU | PDU / stroomverdeler | Y | de | [R] |
| 33 | Motherboard | moederbord | - | het | A [V] |
| 34 | Server motherboard | servermoederbord | - | het | [R] |
| 35 | Processor / CPU | processor / CPU (pl. CPU's) | Y | de | A "CPU's" [V] |
| 36 | CPU cooler | CPU-koeler | - | de | A "CPU koelers" (hyphen missing) [V] |
| 37 | Case fan | behuizingsventilator / case fan | - | de | A "Case fans" [V] |
| 38 | Water cooling | waterkoeling | - | de | A [V] |
| 39 | Graphics card | videokaart (alt. grafische kaart) | - | de | A "Grafische kaarten" [V] |
| 40 | Sound card | geluidskaart | - | de | A [V] |
| 41 | Network card / NIC | netwerkkaart | - | de | A [V] |
| 42 | Capture card | capturekaart | - | de | A "Capture cards" [V] |
| 43 | PC case | pc-behuizing / behuizing | - | de | A "PC behuizingen" (wrong split) [V] |
| 44 | Server chassis | serverbehuizing / serverchassis | - | de/het | chassis = het [R] |
| 45 | Rack cabinet | serverkast / rackkast | - | de | [R] |
| 46 | Rack | rack | Y | het | [R] |
| 47 | Rail kit | railkit / montagerails | Y | de | D keeps "Sliding Rail Kit" [V] |
| 48 | Barebones | barebones | Y | de | [R] |
| 49 | Upgrade kit | upgradekit | Y | de | A "Upgrade kits" [V] |
| 50 | Desktop | desktop / desktop-pc | Y | de | [R] |
| 51 | All-in-one PC | all-in-one-pc | Y | de | [R] |
| 52 | Mini PC | mini-pc | Y | de | [R] |
| 53 | Laptop / notebook | laptop / notebook | Y | de | B "Notebooks voor bedrijven" [V] |
| 54 | Business laptop | zakelijke laptop | - | de | B "zakelijke notebook" [V] |
| 55 | Tablet | tablet | Y | de | D [V] |
| 56 | Docking station | dockingstation | Y | het | one word [R: check woordenlijst.org] |
| 57 | Port replicator | poortreplicator | - | de | [R] |
| 58 | Laptop charger | laptoplader / netadapter | - | de | [R] |
| 59 | Adapter | adapter | Y | de | A "Kabels en adapters" [V] |
| 60 | Cable | kabel | - | de | A, D [V] |
| 61 | Network cable | netwerkkabel / UTP-kabel | - | de | [R] |
| 62 | Patch cable | patchkabel | - | de | [R] |
| 63 | Fibre optic cable | glasvezelkabel | - | de | D "Glasvezel mediaconverters" [V] |
| 64 | Power cable | stroomkabel / netsnoer | - | de/het | [R] |
| 65 | Patch panel | patchpaneel | - | het | D "Patchpanelen" [V] |
| 66 | Keystone module | keystonemodule | - | de | D "Keystone-modules" [V] |
| 67 | Wall outlet | wandcontactdoos | - | de | D [V] |
| 68 | Connector | connector | Y | de | D [V] |
| 69 | Network | netwerk | - | het | A, D [V] |
| 70 | Networking equipment | netwerkapparatuur | - | de | [R] |
| 71 | Switch | switch (pl. switches) | Y | de | A, D [V] |
| 72 | Managed switch | managed switch | Y | de | [R] |
| 73 | PoE switch | PoE-switch | Y | de | hyphen after abbreviation |
| 74 | PoE injector | PoE-injector | Y | de | A "PoE-injectoren" [V] |
| 75 | Router | router | Y | de | A, D [V] |
| 76 | Wi-Fi router | wifirouter | - | de | D "Wifi-routers" [V]; Woordenlijst "wifi" lowercase [R] |
| 77 | Access Points | Access points | Y | het | A, D [V] |
| 78 | Mesh system | meshsysteem | Y | het | D "Mesh" [V] |
| 79 | Wireless LAN controller | WLAN-controller | Y | de | D "Wireless LAN controllers" [V] |
| 80 | Firewall | firewall | Y | de | A, D "Hardware firewalls" [V] |
| 81 | Transceiver / SFP module | transceiver / SFP-module | Y | de | A, D [V] |
| 82 | Media converter | mediaconverter | Y | de | D [V] |
| 83 | Modem | modem | Y | de/het | A [V] |
| 84 | Powerline adapter | powerlineadapter | Y | de | A "Powerline" [V] |
| 85 | Antenna | antenne | - | de | D "Antennes" [V] |
| 86 | VoIP phone | VoIP-telefoon | - | de | A, D [V] |
| 87 | Network tools | netwerkgereedschap | - | het | D "Netwerkgereedschappen" [V] |
| 88 | Console server | consoleserver | Y | de | D [V] |
| 89 | Print server | printserver | Y | de | A, D [V] |
| 90 | KVM switch | KVM-switch | Y | de | [R] |
| 91 | Printer | printer | Y | de | [V] |
| 92 | All-In-One Printers | All-in-one-printers | - | de | A verbatim [V]; D "All-in-one printers" [V]. The strict Woordenlijst form "all-in-oneprinter" looks odd; the reviewer should lock one form |
| 93 | Multifunction printer | multifunctionele printer | - | de | D "Multifunctional-" [V] |
| 94 | Laser printer | laserprinter | - | de | A [V] |
| 95 | Colour laser printer | kleurenlaserprinter | - | de | replaces D "Kleuren laserprinters" [V] |
| 96 | Mono laser printer | zwart-witlaserprinter | - | de | A "Zwart-witprinters" [V] |
| 97 | Inkjet printer | inkjetprinter | - | de | A [V] |
| 98 | Label printer | labelprinter | - | de | A [V] |
| 99 | Photo printer | fotoprinter | - | de | A [V] |
| 100 | Large-format printer | grootformaatprinter | - | de | D "Groot formaat papier" (split) [V] |
| 101 | 3D printer | 3D-printer | - | de | A [V] |
| 102 | Toner | toner (pl. toners) | Y | de | D "Toners" [V] |
| 103 | Ink cartridge | inktcartridge | - | de | D "Inktcartridges" [V]; "inktpatroon" is an acceptable synonym but less common in B2B |
| 104 | Drum unit | drumeenheid / drum | - | de | D "Printer drums" [V] |
| 105 | Paper | papier | - | het | D [V] |
| 106 | Printer supplies | printerbenodigdheden | - | de | D "Printers & benodigdheden" [V] |
| 107 | Scanner | scanner | Y | de | A [V] |
| 108 | Barcode Scanners | Barcodescanners | - | de | one word [R] |
| 109 | Monitor | monitor (pl. monitoren) | Y | de | A "Monitoren" [V] |
| 110 | Display / screen | beeldscherm | - | het | [R] |
| 111 | Public display | public display | Y | de/het | A [V] |
| 112 | Monitor arm | monitorarm | - | de | [R] |
| 113 | Monitor accessories | monitoraccessoires | - | de | replaces A "Monitor accessoires" [V] |
| 114 | Keyboard | toetsenbord | - | het | A "Toetsenborden" [V] |
| 115 | Mouse | muis (pl. muizen) | - | de | A [V] |
| 116 | Input devices | invoerapparaten | - | het | A [V] |
| 117 | Headset | headset | Y | de | A [V] |
| 118 | Webcam | webcam | Y | de | A [V] |
| 119 | Speakers | speakers / luidsprekers | Y | de | A "PC speakers" [V] |
| 120 | Peripherals | randapparatuur | - | de | A [V] |
| 121 | Bags & Backpacks | Tassen en rugzakken | - | de | [R] |
| 122 | Laptop sleeve | laptophoes | - | de | [R] |
| 123 | Security key | beveiligingssleutel | - | de | A, D [V] |
| 124 | Software | software | Y | de | D [V] |
| 125 | Licence | licentie | - | de | [R] |
| 126 | Warranty extension / Care Pack | garantie-uitbreiding | - | de | [R] |
| 127 | Refurbished | refurbished | Y | - | A [V] |
| 128 | Capacity | capaciteit | - | de | D filter [V] |
| 129 | Form factor | vormfactor | - | de | [R] |
| 130 | Interface | interface / aansluiting | Y | de | [R] |
| 131 | Read/write speed | lees-/schrijfsnelheid | - | de | D "Schrijfsnelheid" [V] |
| 132 | Number of drive bays | aantal schijfsleuven | - | het | D "Aantal storage drives ondersteund" (literal Icecat wording, avoid) [V] |
| 133 | Colour | kleur | - | de | D "Kleur van het product" (literal Icecat wording) [V] |
| 134 | Dimensions (W x D x H) | afmetingen (b × d × h) | - | de | [R] |
| 135 | Weight | gewicht | - | het | [R] |
| 136 | Rotational speed | toerental (rpm) | - | het | D title "5400r/min" [V] |
| 137 | Hot-swappable | hot-swappable | Y | - | [R] |
| 138 | Ports | poorten / aansluitingen | - | de | D "USB-poort" [V] |
| 139 | Manufacturer | fabrikant | - | de | D filter "Fabrikant" [V] |
| 140 | Compatibility | compatibiliteit / geschikt voor | - | de | [R] |

## 3. Typography and formatting rules

| Rule | nl-NL standard | Status |
|---|---|---|
| Currency | "€ 1.234,56": symbol before the amount, **with a space** | [V onzetaal.nl (spacing for symbols such as €, %, °); taaladvies.net] |
| Round amounts | "€ 50" in the UI; "€ 50,-" is allowed in running text | [V Onze Taal example "€ 50,–"] |
| Decimals / thousands | decimal comma, thousands point ("1.306,00") | [V B and A price displays] |
| Percent | no space: "21%" | [V Onze Taal] |
| Temperature | "40 °C" | [V Onze Taal] |
| Multiply / dimensions | "5 × 5" with spaces; "30 × 20 × 10 cm" | [V Onze Taal] |
| Units | spaced in running text ("1 TB", "16 GB", "3,5 inch"). Product titles on the market are written tight (D "990 PRO 2TB"), which is acceptable in titles | [R] for the unit rule; [V] for market titles |
| Time | running text "16.00 uur"; lists and opening hours "16:00" | [V onzetaal.nl/taalloket/tijden-noteren] |
| Date | "25 september 2026" or "25-09-2026"; months and weekdays lowercase | [R] |
| Titles/headings | sentence case only, never Title Case ("Interne harde schijven", not "Interne Harde Schijven") | [V: all sites checked follow it] |
| Compounds | one word: servergeheugen, laserprinter, netwerkkabel, kleurenlaserprinter | [V Onze Taal samenstelling pages] |
| Hyphen after abbreviation/digit | USB-stick, PoE-switch, SFP-module, 3D-printer, 4K-monitor, 24-poorts switch | [V Onze Taal "tv-programma, CO2-uitstoot, 75-jarig"] |
| Brand + noun | hyphen in running text: "Synology-NAS", "HP-toner", "Kingston-geheugen" | [V Onze Taal "Philips-stofzuiger, Zoom-meeting"]. In product titles keep the brand as a separate token ("HP 89X toner zwart"), because it is a name plus model string, not a compound |
| Abbreviations | btw (lowercase in running text), excl., incl., bijv., o.a., ca., d.w.z., t/m | [V "excl. btw" at D/B]; [R] for the rest |
| Btw | "btw" lowercase; "Btw-nummer" at the start of a sentence; legal full form "btw-identificatienummer" | [V Belastingdienst] |
| KvK | "KvK-nummer" (Dustin) vs "KVK-nummer" (government) | [V both]. Pick one; recommend "KvK-nummer" |
| Quotes | "..." or '...'. The typographic „..." form is old-fashioned or Belgian | [R] |
| Phone | +31 (0)88 544 45 55 international; 088 544 45 55 national | [V A footer format] |
| Address | street + number; postcode "1234 AB" (4 digits, space, 2 capitals) + city | [V D "6537 TL, Nijmegen"] |
| Footer identity line | "Envision Connect B.V. · [adres] · KvK-nummer 12345678 · Btw-id NL123456789B01" | pattern [V D footer "KvK-nummer 09078252, BTW-identificatienummer: NL807448461B01"] |
| Plurals of abbreviations | SSD's, CPU's; switches; laptops | [V A] |

## 4. Legal and trust requirements (NL-facing webshop)

### Must appear [V unless marked]
1. **Identity block that is easy to find (not only in the T&Cs):** statutory name + trade name, visiting address, email, phone, KvK-nummer, btw-identificatienummer. Sources: ondernemersplein.overheid.nl/wetten-en-regels/regels-voor-bedrijfscorrespondentie/ and /regels-voor-online-verkoop/, which cite BW Boek 6 art. 230b/230c and Handelsregisterwet 2007 [V 2026-09-25]. Belastingdienst: the btw-id is "het nummer met 'NL' ervoor" [V].
2. **Price display.** For consumers, ACM says "Geef de prijs in euro's, inclusief btw" and extra costs must be included (acm.nl/nl/verkoop-aan-consumenten/consumenten-informeren/prijzen-vermelden [V]). Ex-VAT prices are allowed only if the shop **exclusively** targets businesses, and must be clearly labelled (e.g. "excl. 21% btw"). With a mixed audience, show incl. btw or both prices with clear labels [V Ondernemersplein; ictrecht.nl / WebwinkelKeur snippets]. Dustin and Bechtle follow this by being B2B-only with "Excl. btw" next to every price [V].
3. **Herroepingsrecht (consumers):** 14-day bedenktijd from receipt, a model withdrawal form, and a **herroepingsknop** (withdrawal button). Ondernemersplein gives 25 June 2026 as the date of the button obligation [V]. EU Directive 2023/2673 applies from 19 June 2026 [R]; counsel should confirm the Dutch date. B2B: there is no statutory withdrawal right, and excluding it is lawful if you really sell only to businesses [V Ondernemersplein]. Practical gate: require company name + KvK-nummer or btw-id at account creation, and state "Wij leveren uitsluitend aan zakelijke klanten" in the footer if B2C is not supported.
4. **Algemene voorwaarden** must be made available before or when the contract is concluded, and accepted (BW 6:233-234) [R]. B2B shops usually publish a separate set: Azerty has /algemene-voorwaarden-zakelijk and /algemene-voorwaarden-consumenten [V snippet].
5. **Privacyverklaring (AVG/GDPR) and cookies.** Tracking cookies need prior consent (Telecommunicatiewet) [V Ondernemersplein]. The AP (Autoriteit Persoonsgegevens) requires that refusing is as easy as accepting: same layer, not less visible. The AP started an enforcement sweep in April 2025 [V AP / ictrecht snippets].
6. **Fake discounts (Wet oneerlijke handelspraktijken + Omnibus):** a crossed-out "van" price must be the lowest price charged in the previous 30 days [V acm.nl publication snippets; ACM Leidraad prijsweergave].
7. **Delivery promises:** the Reclame Code Commissie ruled Coolblue's unqualified "Voor 23.59 uur besteld, morgen gratis bezorgd" misleading because it read as absolute [V reclamecode.nl / reclameboek snippets]. Write "meestal" or "verwachte levertijd", or add a visible qualifier. For consumers: deliver within 30 days or refund [V Ondernemersplein].
8. The consumer order button must make the payment obligation explicit ("Bestelling met betalingsverplichting" or equally clear wording), per BW 6:230v [R].
9. Also required [V Ondernemersplein]: no fake reviews, no pre-ticked extras, no geoblocking of EU customers, transparent ranking, and an order confirmation that repeats the pre-contract information.

### Trust signals

| Signal | Cost / status | B2B relevance |
|---|---|---|
| iDEAL -> "iDEAL \| Wero" | Co-branded logo required from 29 Jan 2026 and implemented by 31 Mar 2026; Wero-only logo during 2027; transition complete end of 2027 [V ideal.nl / Emerce snippets]. Alternate's footer already shows "iDEAL Wero" [V] | Essential: Dutch SMBs pay small orders with iDEAL |
| Thuiswinkel Waarborg / **Thuiswinkel Zakelijk** (B2B seal) | €75 one-off registration; certification €390/yr (Waarborg or Zakelijk), both together €550; membership contribution from €518/yr (turnover up to €100k), €2.070 (€1-2m); +€45/yr per extra webshop [V thuiswinkel.org/lid-worden/kosten-lidmaatschap] | The Zakelijk seal is the right one for a B2B-only shop |
| WebwinkelKeur | Start €12/month, Plus from €18/month, Pro from €33/month (50% off in year one), excl. btw [V webwinkelkeur.nl/pakketten] | Cheaper; mostly a consumer signal |
| ICTWaarborg | Shown by Alternate [V]; seal for ICT resellers; cost not checked [R] | Relevant for IT B2B |
| Kiyoh / Trustpilot / Google reviews | not priced this session [R] | For B2B, reviews carry more weight than seals |
| Billink (B2B "betalen op factuur") | no subscription, per-transaction fee; B2B limit up to €100.000; available via Mollie [V billink.nl snippets] | High: paying on invoice is the B2B default |
| Klarna / SprayPay / in3 | Alternate offers Klarna + SprayPay [V]; in3 is consumer instalments [R] | Low for B2B |
| Carriers | show PostNL/DHL logos and track & trace [V Alternate shows DHL] | Medium |
| .nl domain | through any SIDN registrar; no Dutch residence requirement [R] | Trust + Google.nl |

## 5. Anti-machine-translation checklist (for reviewers and the LLM judge)

| # | Tell | Wrong | Right |
|---|---|---|---|
| 1 | Split compounds (Engelse ziekte) | server geheugen, laser printer | servergeheugen, laserprinter |
| 2 | Missing hyphen after an abbreviation | USB stick, PoE switch, CPU koeler | USB-stick, PoE-switch, CPU-koeler |
| 3 | Title Case | Interne Harde Schijven | Interne harde schijven |
| 4 | Mixed register | "U kunt ... Neem contact op met je accountmanager" | one register only |
| 5 | Chains of "u kunt / je kunt" | "U kunt uw bestelling volgen" | "Volg je bestelling" |
| 6 | Literal "Please" | "Alstublieft vul uw e-mail in" | "Vul je e-mailadres in" |
| 7 | "Klik hier" links | "Klik hier voor de datasheet" | "Download de datasheet (pdf)" |
| 8 | English number punctuation | €1,234.56 / €1234.56 | € 1.234,56 |
| 9 | Euro sign without a space or after the amount | €99 / 99€ | € 99 |
| 10 | Exclamation marks | "Bestel nu!" | "Bestel nu" |
| 11 | Wrong de/het | "de geheugen", "het switch", "de moederbord" | het geheugen, de switch, het moederbord |
| 12 | Wrong relative pronoun after a het-word | "het moederbord die" | "het moederbord dat" |
| 13 | Verb not at the end of a subordinate clause | "als je bestelt voor 16.00 uur het wordt verzonden" | "als je voor 16.00 uur bestelt, wordt het vandaag verzonden" |
| 14 | No inversion after a fronted element | "Vandaag wij verzenden" | "Vandaag verzenden we" |
| 15 | "er" missing | "Zijn geen producten gevonden" | "Er zijn geen producten gevonden" |
| 16 | False friend "eventueel" (= possibly, not eventually) | "Eventueel ontvang je de factuur" (meaning "eventually") | "Uiteindelijk ontvang je de factuur" |
| 17 | False friend "actueel" (= current, not actual) | "de actuele levertijd" (meaning "real") | "de werkelijke levertijd" |
| 18 | "controleren" used for "control/manage" | "controleer je netwerk" (means "inspect") | "beheer je netwerk" |
| 19 | "ondersteunt" overused for features | "ondersteunt 4 schijven" everywhere | "geschikt voor 4 schijven", "met 4 schijfsleuven" |
| 20 | Literal idioms | "een no-brainer", "het beste van beide werelden" | "een logische keuze", "combineert ... met ..." |
| 21 | Literal Icecat-style labels | "Kleur van het product: Zwart"; "data-opslag-server NAS Tower" | "Kleur: zwart"; "NAS (tower)" |
| 22 | Untranslated UI leftovers | "Add to cart", "Out of stock", "Read more" | In winkelwagen, Niet op voorraad, Lees meer |
| 23 | Capitalised colours/adjectives mid-title | "... 64GB USB-A Zwart" | "... 64 GB USB-A, zwart" |
| 24 | Wrong plural of abbreviations | SSDs, CPUs | SSD's, CPU's |
| 25 | "Gelieve" / stiff officialese | "Gelieve uw gegevens te controleren" | "Controleer je gegevens" |
| 26 | Belgian (nl-BE) vocabulary | gsm, bestek (= quote), ondernemingsnummer, job | mobiel/smartphone, offerte, KvK-nummer, baan/vacature |
| 27 | Belgian or foreign time notation | 16u00, 16h00 | 16.00 uur / 16:00 |
| 28 | Capitalised months/weekdays | "Maandag 5 Oktober" | "maandag 5 oktober" |
| 29 | English marketing superlatives carried over | "de ultieme oplossing voor al uw behoeften" | a concrete claim, or delete |
| 30 | "welke" as relative pronoun | "de server, welke geschikt is" | "de server, die geschikt is" |
| 31 | "Middels", "teneinde", "dienen te" | "middels onderstaande knop" | "met de knop hieronder" |
| 32 | Inconsistent pronoun for the company | "Envision ... zijn team" in one place, "haar team" in another | pick one; Onze Taal accepts both [V title of its page on referring to company names] |
| 33 | Anglicised "maken" | "een bestelling maken", "zin maken" | "een bestelling plaatsen", "logisch zijn" |
| 34 | Wrong VAT label | "€ 99 ex BTW" | "€ 99 excl. btw" |
| 35 | "zullen" future for simple future | "U zal ontvangen" | "Je ontvangt" (present tense for the future) |

Suggested LLM-judge contract: score every string 0/1 on the 35 tells, plus termbase compliance and register. A 0 on #1, #4, #8, #11 or #22 rejects the string automatically.

## 6. Dutch SEO essentials

- Dutch searchers combine Dutch intent words with English product nouns: "ssd 1tb kopen", "servergeheugen ddr4", "laptop zakelijk", "switch 24 poorts", "nas kopen", "toner hp 89x" [R: search volumes were not measured this session; check them in Google Keyword Planner or Ahrefs NL before locking].
- Modifiers seen in live meta titles: "kopen", "zakelijk", "voor bedrijven", "voordelig", "online" [V: Dustin "Synology DiskStation NAS zakelijk kopen? | Dustin"; Bechtle "Notebooks voor bedrijven | Bechtle"; Alternate "R-DIMM voordelig en eenvoudig online kopen | Alternate.nl"; bol "RAM-geheugen kopen? Kijk snel! | bol"].
- Putting "excl. btw" in meta descriptions signals B2B intent [R].
- Product titles keep English model strings and manufacturer product names unchanged ("HP Color LaserJet Pro MFP 4302fdw A4", "Kingston NV3 1TB SSD M.2 PCIe 4.0") [V Dustin]. Translate only the descriptive tail (colour, type, pack size).
- Target Google.nl with hreflang nl-NL. Treat nl-BE later as a separate locale, because vocabulary and legal requirements differ.

10 patterns:
1. Category: `Servergeheugen kopen? DDR4 & DDR5 ECC | Envision Connect`
2. Category: `Interne harde schijven (HDD) zakelijk kopen | Envision Connect`
3. Category: `Switches voor bedrijven - managed & PoE | Envision Connect`
4. Category: `All-in-one-printers zakelijk | excl. btw | Envision Connect`
5. Brand category: `Synology NAS kopen - zakelijk, snel geleverd | Envision Connect`
6. Product: `Synology DiskStation DS925+ 4-bay NAS | Envision Connect`
7. Product: `Kingston 32 GB DDR5-5600 ECC RDIMM servergeheugen (KSM56R46BD8-32HA)`
8. Product: `HP 89X toner zwart (CF289X) - 10.000 pagina's`
9. Meta description (category): `Bekijk ons assortiment access points van Cisco, Ubiquiti en HPE Aruba. Prijzen excl. btw, op voorraad en snel geleverd vanuit Nederland.`
10. Meta description (product): `Dell PowerEdge R760 rackserver met 2 Intel Xeon-processors en 64 GB RAM. Zakelijk bestellen op rekening, excl. btw.`

(Model numbers in 7 and 10 are illustrative. Take real MPNs from the feed.)

## 7. Native review sourcing

| Channel | Rate evidence | Notes |
|---|---|---|
| Freelance native NL translator, e.g. Black Kite | EN>NL translation €0,11/word; technical €0,12-0,14; revision of a translation €0,035/word; Dutch proofreading €0,03/word; hourly €45; transcreation €65/h; minimum €40; all excl. 21% btw; about 4.000 words/day for revision [V blackkite.nl/tarieven 2026-09-25] | Benchmark for a solo native professional |
| NL agencies (Vertaalbureau Perfect, Textwerk, Aabévé, Ecrivus) | Perfect sells an "AI-vertaling met post-editing" tier but publishes no per-word price [V]. Textwerk: ISO 17100, SEO-aware webshop translators, quote within 2 h, editing billed by the hour [V snippets]. Market survey (secondary sources): MTPE €0,05-0,10/word, full agency translation €0,10-0,16/word [V bogaerstalen / Aabévé snippets] | Agencies add project management and QA; expect roughly 1.5-2x freelance rates [R] |
| Upwork | Translator median about $20/h, typically $15-25; intermediate/localisation $30-75/h; NL-based freelancers $20-65/h [V upwork.com cost-page snippets] | Vet hard: native NL, living in NL, IT/e-commerce portfolio |
| ProZ.com | Rates page blocked (403), not verified. Use the directory filtered on EN>NL, "Computers: Hardware", native NL | Good for finding IT-specialised translators |
| Fiverr Pro / Blend | Not checked this session [R] | Less control |

**Recommendation:** hire one native NL freelance reviewer with IT-hardware and webshop experience (through ProZ or LinkedIn, or through Textwerk if you want an agency SLA). Pay for:
- (a) a 4-8 h paid session to lock the style guide and termbase (€45-65/h);
- (b) review/MTPE of the LLM output at about €0,03-0,05/word for the UI, categories and the top 500 product pages;
- (c) a 5% spot-check of the long tail, with the LLM judge covering 100%.

Rough scale: reviewing 50k words at €0,035 costs about €1.750 excl. btw (computed from the verified rate).

Hand the reviewer:
1. this playbook's register decision and typography table;
2. the termbase (§2) as an editable sheet with a "locked/proposed" column;
3. the 70-string UI list;
4. 20 sample pages in context on staging URLs, not in spreadsheets: home, 5 categories, 10 product pages across servers, memory, HDD, network and printers, cart, checkout, account, 404;
5. competitor references (Dustin, Alternate, Bechtle) with their known errors flagged, so the reviewer does not copy them;
6. legal pages, which go to a Dutch lawyer for a separate review, not to the translator.

## Open items for founder / counsel
- Decide B2B-only or mixed audience. This decides price display, the withdrawal button, which T&C set applies, and whether "excl. btw" can be the default.
- Confirm the Dutch effective date of the withdrawal button (Ondernemersplein says 25 June 2026; the directive says 19 June 2026).
- Lock "videokaart" vs "grafische kaart", the "All-in-one-printers" form, and "KvK" vs "KVK" styling with the native reviewer.
- Validate the SEO keyword claims in §6 with a keyword tool (not measured this session).

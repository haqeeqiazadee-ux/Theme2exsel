# Envision Connect: catalogue basis for Phase 0.5 targeting

Card MKT-PRETRAIN-TARGETS-20261209. Built from **local sources only**: no API call and no database query. The public store was opened read-only through the Donut UK profile to confirm that the homepages are reachable (`_work/cdp_verify.json`): envision-connect.com returned 200 with the title "Trade IT Hardware Supplier – UK & Netherlands"; envisionconnect.shop returned 200 with the title "Home - Envision Connect B.V.".
Generator: `_work/catalog_basis.py`, one receipt line. Machine-readable outputs: `envision_category_counts.csv` (per site, department and leaf) and `envision_top_products.csv` (50 rows).

## 1. Sources

| Source | What it gives | Date |
|---|---|---|
| `S:\storelink\envision-connect.com\export.json` (StoreLink read-only export, UPI v4 handover Part 2 s.2.1) | 15,319 products: 8,686 published and 6,633 private, each with title, SKU, brand and `exsel_`/`envision_` meta | file 2026-12-02 |
| `S:\storelink\envisionconnect.shop\export.json` | 3,400 products, all published, each with title, SKU (an ASIN) and brand | 2026-11-12 export, before the stamping |
| `C:\q\envision-48h-launch\restore_20261127\Envision_2Day_Launch_Products_20261125.xlsx` | The founder's launch list: 137 products, each with wave (A buyable now, B priced overnight, C quote only), segment, UK BSR, price, MOQ and stock | 2026-11-25 |
| `scripts/t2x_envision/catfix/classify.py` (repo) | The title classifier behind the 2026-11-11 re-categorisation, reused unchanged (EN6). It maps each title to a store leaf; the department is the leaf's parent in `reports/t2x_envision/catfix_20261111/leaves.txt` | code at HEAD |
| `scripts/t2x_envision/set_prices_hourly_scope.json` | The 36 products the hourly Set Prices job prices (go-live 18 plus the 18 hourly-stock products) | 2026-11-19 |

The UPI registry itself was not queried. Product keys come from the store's `exsel_universal_id` stamp: a Universal ID resolves to exactly one `product_key` through `upi.identifier_registry` (`kind='universal_id'`; handover s.7.1). The resolver query is in `asin_mapping_logic.md`.

## 2. What Envision sells now

**envision-connect.com** (the main trade store, SKU = manufacturer part number):
- 8,686 published products. 7,308 carry a UPI stamp. 1,987 are flagged `envision_enquiry_only`, which means quote-led ("prijs op aanvraag").
- 186 brands.

| Department (classifier) | Published | Main leaves |
|---|---|---|
| Printers & Consumables | 2,077 | toner 1,006, ink 685, drums 95, labels 84, inkjet printers 60 |
| Storage | 1,616 | server/internal HDD 892, SSD 190, flash cards 145, USB sticks 114, NVMe 95, external HDD 81 |
| Peripherals | 1,168 | cables 316, headsets/audio 250, mice 187, keyboards 73, docks 70, keyboard-and-mouse sets 62 |
| Components | 908 | PSU 312, cooling 236, CPU 139, motherboards 100, GPU 78 |
| Networking | 627 | switches 201, SFP transceivers 102, NICs 94, access points 64 |
| Memory (RAM) | 527 | server/ECC 272, desktop/laptop 255 |
| Servers & Components | 307 | RAID controllers 211, server parts |
| Monitors & Displays | 221 | monitors 212 |
| Power & UPS | 148 | UPS 101 |
| Computers | 106 | laptops, desktops, mini PCs |
| Consumer & Other | 41 | wearables, games |
| Point of Sale | 19 | barcode scanners |
| Unclassified by title rule | 921 | still in their current store category; not re-read |

Top brands by published count, with each brand's main department:

| Brand | Count | Department |
|---|---|---|
| HPE | 896 | Storage |
| Dell | 840 | Storage |
| HP | 759 | Printers |
| IBM | 605 | Storage |
| Lenovo | 455 | Storage |
| Canon | 372 | Printers |
| Logitech | 318 | Peripherals |
| Epson | 314 | Printers |
| Brother | 261 | Printers |
| SanDisk | 234 | Storage |
| TP-Link | 209 | Networking |
| Samsung | 197 | Storage |
| ASUS | 131 | Components |
| Kyocera | 127 | Printers |
| Xerox | 122 | Printers |
| StarTech.com | 117 | Peripherals |
| Western Digital | 116 | Storage |
| Ricoh | 115 | Printers |
| Ubiquiti | 111 | Networking |
| APC | 106 | Power & UPS |
| Lexmark | 99 | Printers |
| Jabra | 95 | Peripherals |

**envisionconnect.shop** (SKU = ASIN; UK marketplace):
- 3,400 published products and 225 brands.
- The mix is wider than IT:
  - Printers & Consumables 780;
  - Consumer & Other 489, including LEGO 315, Philips 103 and Oral-B 51;
  - Peripherals 292, Storage 234, Components 212;
  - Unclassified 970, for example Carrera, Royal Canin and Inaba pet food.
- Its IT core (HP, Epson, Canon, Brother, Lexmark, Kingston, Logitech, Ubiquiti, APC) overlaps the main store.
- The census assigned 3,336 of the 3,400 (3,327 GTIN, 9 ASIN). The stamp was written on 2026-11-17, after this export.

**Positioning check.** On product count, the business is a B2B IT hardware trade seller:
- The largest groups are printer consumables, server storage from HPE, Dell, IBM and Lenovo, peripherals, networking and server memory.
- Non-IT lines exist, but none is promotable now:
  - all 73 salon-hair, fragrance and skincare products on the 2026-11-25 launch list are private;
  - the .shop store's consumer and pet lines are outside the trade positioning.
- The keyword and competitor targets cover the IT departments only.

## 3. Top 50 products (`envision_top_products.csv`)

How the 50 were chosen:
- **Starting set:** the founder's launch list (2026-11-25).
- **PD1 proxy:** only listings that are *published* in the 2026-12-02 export. This keeps 63 of 137. Excluded: 30 salon hair, 26 fragrance, 17 skincare and 1 IT product, all private.
- **Order:** wave A first (buyable now), then wave B, each by UK BSR ascending (blank BSR last). The first 50 are kept.
- **Result:**
  - waves: A 34, B 16;
  - segments: IT & networking 28, Print supplies 13, Consumer tech & gaming 9;
  - departments: Printers & Consumables 12, Networking 12, Components 6, Peripherals 5, Storage 4, Monitors 2, Consumer 2, Memory 1, unclassified by title 6;
  - examples: Ubiquiti UniFi APs, switches and gateways; AMD Ryzen and Intel CPUs; WD Red Plus and Seagate IronWolf NAS drives; Canon, Brother, Lexmark and Xerox toner; Epson and HP ink; TP-Link Omada; Logitech, Cherry and Jabra peripherals; Garmin wearables.
- **UPI stamp:** 38 of 50 carry an `exsel_universal_id`. The other 12 were created after the 2026-11-17 refresh, so they have no `product_key` yet and get "prior only" until the next census.
- **Column `product_key`:** left blank on purpose. It is filled by the read-only resolver in `asin_mapping_logic.md`, because the UPI database was not queried (card limit).

This list is a proxy. The real PD1 gate (page PASS, price band, stock cover covering the MOQ, no complaint) is owned by the pricing and page systems; the pretrain run must take its eligible set from there, not from this file.

## 4. Gaps and UNVERIFIED items
- The title classifier leaves 921 (.com) and 970 (.shop) products unclassified. Their live store category was not read: the export carries no categories.
- envision-connect.com has a Dutch path (`/nl/`), and 22 products carry `envision_nl_price_ex`. How much of the catalogue is actually offered to NL buyers is **UNVERIFIED**.
- The counts are from exports dated 2026-12-02 (.com) and 2026-11-12 (.shop), not from the live store today.

"""Title-rule classifier for the Envision catalogue: every product to one canonical leaf.

Canonical tree = the hierarchical departments already on the store, plus a few new leaves (NEW:...).
Rules are ordered: consumables before printers (toner titles name printers), storage media before
memory, combos before keyboards/mice. A rule only fires on whole words. No rule -> legacy-category
fallback map, else keep the current category. Output: plan.json + plan_summary.txt.
"""
import collections
import json
import re

D = json.load(open("export.json", encoding="utf-8"))
C = {c["id"]: c for c in D["cats"]}
B = {b["id"]: b["name"] for b in D["brands"]}

# canonical leaves: key -> existing term id, or (parent id, new name)
LEAF = {
    "cool": 30138, "expcard": 30066, "gpu": 30310, "mobo": 30123, "psu": 29915, "cpu": 30245,
    "case": (29815, "PC Cases"), "optical": (29815, "Optical Drives"),
    "ram_desk": 29897, "ram_srv": 29964,
    "hdd": 29950, "ssd": 29930, "nvme": 29927, "flash": 29877, "tape": 30022, "usbstick": 29953,
    "exthdd": (29876, "External Hard Drives"), "extssd": (29876, "External SSDs"), "nas": (29876, "NAS & Network Storage"),
    "desktop": 29869, "laptop": 30106, "minipc": 30291, "tablet": 29911, "workstation": 30908,
    "lapacc": (29868, "Laptop & Tablet Accessories"),
    "monitor": 29857, "projector": 30415,
    "bag": 30062, "cable": 30045, "security": 29918, "charger": 30007, "dock": 30033, "audio": 29978,
    "kbms": 29866, "kb": 29820, "mouse": 29819, "mount": 30058, "webcam": 30047,
    "mousepad": (29809, "Mouse Pads & Wrist Rests"), "privacy": (29809, "Privacy Filters"),
    "firewall": 30322, "nic": 30069, "router": 30148, "switch": 30074, "sfp": 30050, "phone": 30117, "ap": 30055,
    "mesh": (30049, "Mesh Wi-Fi, Extenders & Powerline"), "rack": (30049, "Racks & Cabinets"),
    "ipcam": (30049, "IP Cameras"), "netctl": (30049, "Network Controllers & Gateways"),
    "drum": 30198, "ink": 30192, "inkjet": 30181, "labelprn": 30196, "laser": 30187, "maint": 30208,
    "prnacc": 30183, "printer": 30194, "docscan": 30179, "toner": 29826,
    "labels": (29825, "Labels & Tapes"), "paper": (29825, "Paper & Photo Media"),
    "raid": 29847, "server": 29906, "srvpart": (29846, "Server Parts & Accessories"),
    "ups": 30433, "battery": (30432, "Batteries"),
    "barcode": 30141,
    "appliance": 29851, "streaming": 29974, "wear": 30158, "games": (29850, "Games & Consoles"),
    "beauty": (29850, "Health & Beauty"), "mobile": (29850, "Mobile Phones"), "gtablet": (29809, "Graphics Tablets"),
    "smarthome": 29841, "software": 30250, "carepack": (30250, "Warranty & Care Packs"),
}

W = r"(?<![a-z0-9])"
E = r"(?![a-z0-9])"


def catfix_words(*words):
    return re.compile(W + "(?:" + "|".join(words) + ")" + E)


# (key, pattern) in priority order. Special keys: "@printer" (device printer, sub-typed),
# "@system" (a complete computer/server with CPU + memory spec, sub-typed).
RULES = [
    ("carepack", catfix_words(r"epack", r"care ?pack", r"carepack", r"warranty extension", r"next business day onsite", r"priority access", r"hardware[- ]support", r"austauschservice", r"\d ?y(?:ea)?r? (?:nbd|onsite)")),
    ("software", catfix_words(r"licen[cs]e", r"lizenz", r"subscription", r"cloud backup", r"backup enterprise")),
    ("@printer", None),
    ("toner", catfix_words(r"toner", r"toner-?kit", r"tk-\d+\w*", r"tn-?\d+\w*")),
    ("drum", catfix_words(r"drum", r"drum[- ]?kit", r"drum unit", r"imaging (?:unit|drum)", r"trommel", r"dr-\d+\w*", r"photoconductor", r"image unit", r"iu\d+\w*", r"du\d{3}\w*")),
    ("maint", catfix_words(r"maintenance (?:kit|box|unit)", r"fuser", r"fuser unit", r"transfer (?:belt|unit|roller)", r"waste toner", r"carriage belt", r"pickup roller")),
    ("labels", catfix_words(r"labels?", r"label roll", r"etikett\w*", r"directlabel\w*", r"tze-?\w+", r"dk-?\d+\w*", r"dk-n\w+", r"ribbon vinyl", r"label tape")),
    ("ink", catfix_words(r"ink", r"ink ?cartridges?", r"inkjet cartridge", r"photo cartridge", r"cli-\d+\w*", r"pgi-\d+\w*", r"pg-\d+\w*", r"cl-\d+\w*", r"lc-?\d+\w*", r"pfi-\d+\w*", r"printhead", r"druckkopf", r"ink bottle", r"inks")),
    ("paper", catfix_words(r"photo paper", r"paper", r"papier")),
    ("prnacc", catfix_words(r"(?:transfer )?ribbon", r"printer accessor\w*", r"druckerzubeh\w*", r"paper tray", r"finisher", r"duplex unit", r"stapler")),
    ("barcode", catfix_words(r"barcode", r"bar code", r"barcode scanner", r"ds2208\w*", r"ls2208\w*", r"voyager", r"datalogic", r"datalogi", r"quickscan", r"gryphon")),
    ("docscan", catfix_words(r"document scanner", r"scanner", r"imageformula", r"scansnap", r"perfection v\d+", r"workforce ds-\d+\w*", r"workforce es-\d+\w*", r"ads-\d+\w*", r"ds-\d+\w*")),
    ("beauty", catfix_words(r"toothbrush", r"shaver", r"hair", r"spray", r"oral-b", r"joico", r"luster")),
    ("appliance", catfix_words(r"coffee", r"espresso", r"nespresso", r"vacuum", r"kettle", r"small appliance", r"blender")),
    ("@system", None),
    ("gtablet", catfix_words(r"drawing tablet", r"pen tablet", r"graphics? tablet", r"intuos", r"cintiq", r"wacom one")),
    ("smarthome", catfix_words(r"echo show", r"echo")),
    ("@monitor", None),
    ("tablet", catfix_words(r"tablet", r"ipad", r"galaxy tab", r"surface pro", r"tab active\w*", r"tab [ams]\d+\w*", r"pad x\d+\w*")),
    ("cable", catfix_words(r"kvm", r"kvm switch", r"hdmi switch", r"sff-\d+", r"mini ?sas\w*", r"minisas\w*", r"sas cable", r"fibre cable", r"fiber cable")),
    ("ram_srv", catfix_words(r"memory expansion")),
    # accessories (their head noun beats the device they are "for")
    ("bag", catfix_words(r"backpack", r"sleeve", r"bag", r"bag / case", r"laptop case", r"carry case", r"carrying case", r"roller", r"briefcase", r"messenger", r"top ?load\w*", r"case roll", r"hard case")),
    ("privacy", catfix_words(r"privacy (?:screen|filter)", r"privacy", r"anti-glare filter", r"filtre")),
    ("security", catfix_words(r"laptop lock", r"cable lock", r"security lock", r"lock", r"locks", r"padlock", r"card reader", r"smart card", r"authenticator", r"cyberjack", r"security token")),
    ("mousepad", catfix_words(r"mouse ?pads?", r"mouse mat", r"wrist rest", r"desk mat", r"gigantus")),
    ("mount", catfix_words(r"monitor (?:arm|mount|stand)", r"tv mount", r"wall mount", r"wall bracket", r"desk mount", r"monitor stand", r"neomounts?")),
    ("dock", catfix_words(r"docking station", r"dock", r"port replicator", r"dockingstation", r"usb-?c hub", r"usb hub", r"multiport adapter", r"travel dock")),
    ("lapacc", catfix_words(r"stylus", r"stylet", r"pen", r"flip cover", r"smart cover", r"keyboard cover", r"tpu", r"polycarbonat\w*", r"laptop stand", r"notebook stand", r"cooling pad", r"chill mat", r"top case")),
    ("ups", catfix_words(r"ups", r"uninterruptible", r"back-?ups", r"smart-?ups", r"surge protector", r"pdu", r"power distribution", r"energy distributor")),
    ("charger", catfix_words(r"charger", r"ac adapter", r"power adapter", r"wall adapter", r"power banks?", r"\d+ ?w(?:att)? adapter", r"adapter \d+ ?w(?:att)?", r"power supply \d+ ?w for (?:thinkpad|laptop|notebook)")),
    # storage
    ("nas", catfix_words(r"diskstation", r"rackstation", r"ts-\d{3}\w*", r"tr-00\d", r"ds\d{3,4}\+?j?", r"rs\d{3,4}\w*", r"\d-bay", r"bay nas", r"nas tower", r"nas-?server", r"my cloud", r"network attached storage")),
    ("tape", catfix_words(r"lto(?:-?\d)?", r"ultrium", r"data cartridge", r"tape media", r"cleaning cartridge")),
    ("extssd", catfix_words(r"portable ssd", r"external ssd", r"extenal ssd", r"external solid state", r"t7 shield", r"sxs\d+\w*", r"xs\d{4}\w*")),
    ("exthdd", catfix_words(r"external hard", r"external hdd", r"portable hard", r"extern", r"hdd extern", r"my passport", r"my book", r"elements (?:portable|desktop)", r"canvio", r"expansion portable", r"expansion desktop", r"one touch", r"mobile drive", r"lacie")),
    ("flash", catfix_words(r"micro ?sd\w*", r"sdhc", r"sdxc", r"sd card", r"memory cards?", r"cfexpress", r"compactflash", r"xqd", r"securedigitalcard", r"vflash")),
    ("usbstick", catfix_words(r"usb stick", r"usb flash drive", r"flash drive", r"datatraveler", r"cruzer", r"jetflash", r"flash media key", r"usb-stick")),
    ("nvme", catfix_words(r"nvme", r"990 (?:pro|evo)", r"980 pro", r"sn\d{3,4}\w*")),
    ("hdd", catfix_words(r"hdd", r"hard drive", r"hard disk", r"internal hard", r"barracuda", r"ironwolf", r"skyhawk", r"exos", r"wd (?:red|blue|purple|gold)", r"disk unit", r"drive set", r"\d+k (?:rpm|sas)", r"sas 6g", r"10k", r"15k", r"7\.?2k", r"54k")),
    ("ssd", catfix_words(r"ssd", r"solid state", r"870 evo", r"pm\d{3,4}\w*")),
    ("nas", catfix_words(r"nas")),
    # consumer devices with unambiguous names
    ("mobile", catfix_words(r"iphone \d+\w*", r"galaxy [asz]\d+\w*", r"dual sim", r"pixel \d+\w*", r"mobile phone")),
    ("games", catfix_words(r"nintendo", r"playstation", r"xbox series [sx]", r"ps5 console", r"lego")),
    ("wear", catfix_words(r"smartwatch", r"watch\d*", r"fitness tracker", r"wearable")),
    ("streaming", catfix_words(r"echo dot", r"fire tv", r"streaming stick", r"chromecast")),
    # memory
    ("mobo", catfix_words(r"motherboard", r"mainboard", r"systemboard", r"system board", r"mb")),
    ("ram_srv", catfix_words(r"ecc", r"rdimm", r"lrdimm", r"registered", r"server memory", r"pc\d-\d+r", r"cdimm", r"fbdimm")),
    ("ram_desk", catfix_words(r"ddr\d\w*", r"sodimm", r"so-dimm", r"dimm", r"memory module", r"ram", r"desktop memory", r"computer memory")),
    # networking
    ("firewall", catfix_words(r"firewall", r"security gateway", r"utm")),
    ("netctl", catfix_words(r"hardware controller", r"cloud gateway", r"dream machine", r"cloud key", r"gateway max")),
    ("switch", catfix_words(r"network switch", r"switch", r"switches", r"poe switch", r"jetstream", r"usw-\w+", r"gs\d{3}\w*", r"tl-s[gf]\d+\w*", r"ls100\dg", r"xmg\d+\w*", r"sg\d{4}\w*", r"\d+-port poe")),
    ("nic", catfix_words(r"usb adapter", r"wi-?fi dongle", r"wireless adapter", r"pci express adapter", r"pcie adapter", r"wi-?fi \d\w* adapter")),
    ("mesh", catfix_words(r"mesh", r"deco", r"repeater", r"extender", r"range extender", r"wi-?fi amplifier", r"powerline", r"tl-pa\w+", r"tl-wpa\w+", r"re\d{3}\w*")),
    ("router", catfix_words(r"router", r"archer", r"mobile wi-?fi", r"hotspot", r"4g router", r"lte router", r"udr\d?")),
    ("sfp", catfix_words(r"sfp\+?", r"sfp28", r"qsfp\w*", r"transceiver", r"gbic", r"optical module", r"fibre module", r"fiber module", r"direct attach")),
    ("ap", catfix_words(r"access ?point", r"ap-\d+\w*", r"eap\d+\w*", r"u7 pro", r"nanobeam", r"network bridge", r"ap be\d+", r"ap wall")),
    ("nic", catfix_words(r"network card", r"network adapter", r"ethernet adapter", r"nic", r"lan card", r"pci express adapter", r"pcie adapter", r"wi-?fi usb adapter", r"usb adapter", r"x710\w*", r"i350\w*", r"converged network", r"flexible lom", r"366flr", r"534flr\w*")),
    ("phone", catfix_words(r"ip phone", r"dect", r"phone", r"telephone", r"fritzfon", r"gigaset")),
    ("ipcam", catfix_words(r"bullet", r"ip camera", r"security camera", r"surveillance camera", r"dome camera")),
    ("rack", catfix_words(r"rack cabinet", r"server rack", r"wall-mounted rack", r"rack shelf", r"patch panel", r"rackmount", r"open frame", r"19 ?in", r"19 inch", r"19″", r"rack rails", r"cabinets?")),
    # components
    ("cable", catfix_words(r"psu extension", r"extension cable kit", r"sleeved cable")),
    ("psu", catfix_words(r"power supply", r"psu", r"netzteil", r"80 ?plus", r"redundant power", r"hot plug power")),
    ("case", catfix_words(r"pc case", r"midi", r"tower case", r"atx case", r"pure base", r"fractal design", r"mid-tower", r"full tower", r"computer case")),
    ("cool", catfix_words(r"cpu cooler", r"cooler", r"cooling", r"fan", r"fans", r"fan tray", r"thermal paste", r"thermal pad", r"liquid cooler", r"freezer", r"heat ?sink")),
    ("gpu", catfix_words(r"graphics card", r"geforce", r"radeon", r"rtx ?\d+\w*", r"gtx ?\d+\w*", r"rx ?\d{4}\w*", r"quadro")),
    ("cpu", catfix_words(r"processor", r"cpu", r"core i[3579]", r"ryzen", r"xeon", r"epyc", r"i[3579]-\d+\w*")),
    ("optical", catfix_words(r"dvd", r"blu-?ray", r"optical disc drive", r"cd-?rw", r"dvdrw")),
    ("expcard", catfix_words(r"expansion card", r"pcie card", r"pci express card", r"sound card")),
    # servers
    ("srvpart", catfix_words(r"riser", r"riser card", r"bezel", r"bezel kit", r"drive tray", r"drive bay", r"caddy", r"daughter card", r"fabric connector", r"tpm", r"tpm module", r"idrac\d*", r"rail kit", r"cpu holder", r"mirroring enablement", r"backplane")),
    ("raid", catfix_words(r"raid", r"perc", r"hba", r"fibre channel", r"fc", r"sas controller", r"smart array", r"storage controller", r"sanblade")),
    ("server", catfix_words(r"proliant", r"poweredge", r"thinksystem sr\d+", r"primergy", r"server")),
    # peripherals
    ("webcam", catfix_words(r"webcam", r"web ?cam", r"conference camera", r"video conferenc\w*", r"panacast", r"ptz", r"rally", r"brio", r"c9\d\d\w*", r"c50\de")),
    ("kbms", catfix_words(r"keyboard (?:and|&) mouse", r"mouse (?:and|&) keyboard", r"combo", r"desktop set", r"wireless desktop", r"keyboard & mouse set", r"mk\d{3}\w*", r"km\d{3,4}\w*", r"cherry set")),
    ("audio", catfix_words(r"headsets?", r"headphones?", r"earbuds?", r"earphones?", r"speakers?", r"speaker system", r"speakerphone", r"microphone", r"soundbar", r"evolve2?", r"blackwire", r"sennheiser", r"epos", r"wf-?1000\w*", r"wh-?1000\w*")),
    ("kb", catfix_words(r"keyboard", r"tastatur", r"keypad", r"keycaps?", r"tenkeyless", r"huntsman", r"mx keys", r"layout", r"qwerty", r"qwertz", r"azerty")),
    ("mouse", catfix_words(r"mouse", r"mice", r"trackball", r"trackpad", r"deathadder")),
    # computers
    ("workstation", catfix_words(r"workstation", r"precision tower")),
    ("minipc", catfix_words(r"mini pc", r"nuc\w*")),
    ("tablet", catfix_words(r"tablet", r"ipad", r"galaxy tab", r"surface pro", r"tab active\w*")),
    ("laptop", catfix_words(r"laptop", r"notebook", r"thinkpad", r"elitebook", r"latitude", r"macbook", r"zbook", r"chromebook", r"vivobook", r"ideapad")),
    ("desktop", catfix_words(r"desktop pc", r"all-in-one pc", r"optiplex", r"thinkcentre", r"elitedesk", r"prodesk")),
    # monitors
    ("projector", catfix_words(r"projector", r"beamer", r"3-lcd")),
    ("monitor", catfix_words(r"monitor", r"thinkvision", r"curved", r"oled", r"display(?! ?port)")),
    # peripherals
    ("battery", catfix_words(r"battery", r"batterie", r"rbc\d+", r"\d-?cell", r"\d+wh")),
    ("cable", catfix_words(r"cable", r"kabel", r"adapter", r"converter", r"splitter", r"coupler", r"extension", r"hdmi", r"displayport", r"usb-?c to", r"powercord", r"power cord")),
    ("smarthome", catfix_words(r"smart plug", r"smart home", r"alexa")),
]

PRN_DEV = catfix_words(r"printers?", r"ecotank", r"smart tank", r"pixma", r"maxify", r"megatank", r"mfp", r"multifunction\w*", r"all-in-one(?! pc)", r"drucker")
PRN_NOT = re.compile(W + r"(?:toner|drum|cartridges?|imaging unit|printhead|maintenance|fuser|ribbon|labels?(?! printers?)|tze\w*|paper|refill|bottles?|multipack|accessor\w*|zubeh\w*|transfer|case|bag|cable|motor|module|for(?: \S+){0,6} (?:printers?|mfp))" + E)
PRN_SUB = [
    ("labelprn", catfix_words(r"label printers?", r"receipt printers?", r"label / receipt printer", r"p-touch", r"labelwriter", r"zd\d{3}\w*", r"tm-[mt]\d+\w*", r"thermal printer")),
    ("laser", catfix_words(r"laser ?printers?", r"laserjet", r"lsrjt", r"mono laser", r"colou?r laser", r"versalink", r"workcentre", r"laser")),
    ("inkjet", catfix_words(r"inkjet", r"all-in-one", r"ecotank", r"smart tank", r"pixma", r"maxify", r"megatank", r"officejet", r"deskjet", r"workforce", r"ink tank printer", r"photo printer")),
]
SYS_CPU = catfix_words(r"core i[3579]", r"i[3579]-\d+\w*", r"ryzen \d", r"ultra [579]", r"u[579]", r"xeon", r"celeron", r"pentium", r"m[1-4] chip", r"snapdragon", r"epyc", r"\d+ ?ghz")
SYS_RAM = re.compile(W + r"\d+ ?gb" + E)
SYS_NOT = catfix_words(r"processor", r"cpu", r"cooler", r"memory", r"mem", r"dimm", r"rdimm", r"heatsink", r"motherboard", r"board", r"tray", r"kit")
SYS_SUB = [
    ("server", catfix_words(r"proliant", r"poweredge", r"thinksystem", r"primergy", r"server")),
    ("workstation", catfix_words(r"workstation", r"precision")),
    ("minipc", catfix_words(r"mini pc", r"nuc\w*", r"tiny")),
    ("tablet", catfix_words(r"tablet", r"ipad", r"galaxy tab", r"surface pro", r"surface go")),
    ("laptop", catfix_words(r"laptop", r"notebook", r"thinkpad", r"elitebook", r"probook", r"latitude", r"v1[45] g\d", r"thinkbook", r"macbook", r"zbook", r"chromebook", r"vivobook", r"ideapad", r"surface laptop", r"expertbook", r"travelmate", r"\d+\.?\d* ?(?:inch|\")")),
    ("desktop", catfix_words(r"desktop", r"all-in-one", r"aio", r"elite \d{3} g\d", r"optiplex", r"thinkcentre", r"elitedesk", r"prodesk", r"pc")),
]


MON_DEV = catfix_words(r"monitor\w*")
MON_SPEC = catfix_words(r"\d+ ?(?:inch|hz)", r"qhd", r"wqhd", r"fhd", r"uhd", r"4k", r"ips", r"va", r"oled", r"curved", r"thinkvision", r"viewfinity", r"\d+″")
MON_NOT = catfix_words(r"stand", r"arm", r"mount", r"privacy", r"filter", r"docking station", r"for (?:\S+ ){0,4}monitors?", r"dual monitor", r"multi-monitor", r"kvm switch", r"bracket", r"splitter", r"adapter", r"cable", r"webcam")


HEAD_CUT = re.compile(r"\s(?:for|with|fur|für|pour|compatible with|works with|suitable for|includes?|incl|ideal for|designed for)\s.*$")
POWER_FOR_LAPTOP = re.compile(r"(?:power supply|psu|ac adapter|power adapter|\d+ ?w(?:att)? adapter)\s.*\bfor (?:\S+ ){0,3}(?:thinkpad|laptop|notebook|latitude|elitebook|macbook|lifebook)")


def catfix_classify(title):
    full = catfix_norm(re.sub(r"^private: ", "", title, flags=re.I))
    if POWER_FOR_LAPTOP.search(full):
        return "charger"
    head = HEAD_CUT.sub("", full)
    k = catfix_match_title(head)
    if k is None and head != full:
        k = catfix_match_title(full)
    return k


def catfix_match_title(t):
    for key, pat in RULES:
        if key == "@printer":
            if PRN_DEV.search(t) and not PRN_NOT.search(t):
                for sub, sp in PRN_SUB:
                    if sp.search(t):
                        return sub
                return "printer"
            continue
        if key == "@system":
            if SYS_CPU.search(t) and SYS_RAM.search(t) and not SYS_NOT.search(t):
                for sub, sp in SYS_SUB:
                    if sp.search(t):
                        return sub
            continue
        if key == "@monitor":
            if MON_DEV.search(t) and MON_SPEC.search(t) and not MON_NOT.search(t):
                return "monitor"
            continue
        if pat.search(t):
            return key
    return None


# legacy (non-canonical) category -> canonical key when no rule fires
LEGACY = {
    26881: "ap", 27137: "ap", 26812: "nic", 26813: None, 26814: "cable", 26815: "inkjet", 26816: "audio", 26817: "bag",
    27149: "barcode", 26921: "router", 26822: "optical", 26825: "cpu", 27159: "cable", 27139: "ipcam", 26821: "case",
    26823: "charger", 27160: None, 27178: "audio", 26824: "cool", 26827: "cable", 26828: "dock", 26830: "drum",
    27180: "rack", 26831: "extssd", 26832: "exthdd", 27147: "nas", 26833: None, 26924: "games", 26834: "gpu",
    27168: "audio", 26836: "audio", 26837: "inkjet", 26838: "ink", 26840: "hdd", 26842: "ssd", 26843: "kb",
    27153: "tape", 27191: "labelprn", 26847: "laser", 26848: "maint", 26849: "flash", 26850: "mouse",
    27169: "router", 26852: "mobo", 26853: "mousepad", 27211: "switch", 27130: "switch", 26854: "sfp",
    26855: "switch", 26856: "kb", 27193: None, 27197: "labels", 27182: "phone", 27165: "phone", 27195: "paper",
    27189: "prnacc", 26858: "ink", 27163: "labels", 26859: "ink", 26860: "privacy", 27172: "projector",
    27186: "rack", 27145: "rack", 27141: "mesh", 26861: "bag", 26862: "router", 26865: "expcard", 26863: "docscan",
    26864: "monitor", 26866: "security", 26867: "bag", 26868: "audio", 26869: "tablet", 26871: "cool",
    26872: "toner", 26873: "mouse", 26874: "maint", 26876: "cable", 20: None, 26875: "ups", 26877: "webcam",
    26878: "mesh", 27205: "mousepad", 26819: None, 29824: None, 30081: None,
    # duplicate hierarchical branches folded into the chosen ones
    31184: "hdd", 31169: "ssd", 31167: "nvme", 31141: "flash", 31241: "tape", 29822: "usbstick",
}
def catfix_norm(s):
    s = s.lower().replace("–", "-").replace("’", "'")
    return re.sub(r"\s+", " ", s)


def catfix_leaf_id(k):
    v = LEAF[k]
    return v if isinstance(v, int) else "NEW:" + str(v[0]) + ":" + v[1]


def catfix_path(cid):
    if isinstance(cid, str):
        _, par, name = cid.split(":", 2)
        return catfix_path(int(par)) + " > " + name + " (new)"
    p = []
    while cid:
        p.append(C[cid]["name"])
        cid = C[cid]["parent"]
    return " > ".join(reversed(p))


ID2KEY = {v: k for k, v in LEAF.items() if isinstance(v, int)}


def catfix_decide(p):
    cur = p["cat"][0]
    rule = catfix_classify(p["t"])
    cur_key = ID2KEY.get(cur)
    if cur_key and rule is None:
        return cur, "keep:canonical"
    if cur_key and rule == cur_key:
        return cur, "keep:agrees"
    if rule:
        return catfix_leaf_id(rule), "rule:" + rule
    leg = LEGACY.get(cur)
    if leg:
        return catfix_leaf_id(leg), "legacy:" + leg
    return cur, "keep:unclassified"


if __name__ == "__main__":
    plan, pairs, why = [], collections.Counter(), collections.Counter()
    for p in D["prods"]:
        tgt, reason = catfix_decide(p)
        why[reason.split(":")[0] + ":" + ("same" if tgt == p["cat"][0] else "move")] += 1
        if tgt != p["cat"][0]:
            plan.append({"id": p["id"], "st": p["st"], "t": p["t"], "from": p["cat"][0], "to": tgt, "why": reason})
            pairs[(catfix_path(p["cat"][0]), catfix_path(tgt))] += 1
    json.dump(plan, open("plan.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    with open("plan_summary.txt", "w", encoding="utf-8") as f:
        f.write(json.dumps(why) + "\n")
        for (a, b), n in pairs.most_common():
            f.write(f"{n:5d}  {a}  ->  {b}\n")
    print(len(plan), dict(why))

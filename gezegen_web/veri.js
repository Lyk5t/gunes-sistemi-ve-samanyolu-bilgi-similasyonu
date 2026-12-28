// Gezegen verileri: masaüstü programındaki kod/gezegenler dosyalarından alındı.
const GEZEGENLER = [
 {
  "ad": "Merkür",
  "renk": "#b5aca0",
  "yaricap_km": 2440,
  "au": 0.387,
  "periyot": 88,
  "uydu": 0,
  "sicak": 167,
  "basinc": 1e-15,
  "ruzgar": 0,
  "atm_renk": "#c9b8a0",
  "atm_k": 0.02,
  "gazlar": [
   [
    "Oksijen",
    42
   ],
   [
    "Sodyum",
    29
   ],
   [
    "Hidrojen",
    22
   ],
   [
    "Helyum",
    6
   ],
   [
    "Diğer",
    1
   ]
  ],
  "halka": null,
  "doku": "kaya",
  "bilgi": "Güneş’e en yakın ve en küçük gezegen. Gündüz ile gece arasındaki sıcaklık farkı çok büyüktür."
 },
 {
  "ad": "Venüs",
  "renk": "#e8b86a",
  "yaricap_km": 6052,
  "au": 0.723,
  "periyot": 225,
  "uydu": 0,
  "sicak": 464,
  "basinc": 92,
  "ruzgar": 1,
  "atm_renk": "#ffcf7a",
  "atm_k": 0.9,
  "gazlar": [
   [
    "Karbondioksit",
    96.5
   ],
   [
    "Azot",
    3.5
   ]
  ],
  "halka": null,
  "doku": "gaz",
  "bilgi": "Sera etkisiyle en sıcak gezegen. Kalın bulutları yüzeyi gizler."
 },
 {
  "ad": "Dünya",
  "renk": "#4f9bff",
  "yaricap_km": 6371,
  "au": 1.0,
  "periyot": 365.25,
  "uydu": 1,
  "sicak": 15,
  "basinc": 1.013,
  "ruzgar": 5,
  "atm_renk": "#5aa9ff",
  "atm_k": 0.6,
  "gazlar": [
   [
    "Azot",
    78
   ],
   [
    "Oksijen",
    21
   ],
   [
    "Argon",
    0.9
   ],
   [
    "Diğer",
    0.1
   ]
  ],
  "halka": null,
  "doku": "dunya",
  "bilgi": "Yaşamın bilinen tek yuvası. Yüzeyinin yaklaşık yüzde 71’i sularla kaplıdır."
 },
 {
  "ad": "Mars",
  "renk": "#e0643a",
  "yaricap_km": 3390,
  "au": 1.524,
  "periyot": 687,
  "uydu": 2,
  "sicak": -65,
  "basinc": 0.006,
  "ruzgar": 10,
  "atm_renk": "#ff9d6b",
  "atm_k": 0.12,
  "gazlar": [
   [
    "Karbondioksit",
    95
   ],
   [
    "Azot",
    2.8
   ],
   [
    "Argon",
    2
   ],
   [
    "Diğer",
    0.2
   ]
  ],
  "halka": null,
  "doku": "kaya",
  "bilgi": "Kızıl gezegen. Güneş Sistemi’nin en yüksek yanardağı Olympus Mons burada bulunur."
 },
 {
  "ad": "Jüpiter",
  "renk": "#e0a878",
  "yaricap_km": 69911,
  "au": 5.203,
  "periyot": 4333,
  "uydu": 95,
  "sicak": -110,
  "basinc": 1,
  "ruzgar": 100,
  "atm_renk": "#e8b585",
  "atm_k": 0.35,
  "gazlar": [
   [
    "Hidrojen",
    90
   ],
   [
    "Helyum",
    10
   ]
  ],
  "halka": null,
  "doku": "gaz",
  "leke": true,
  "bilgi": "En büyük gezegen. Büyük Kırmızı Leke yüzyıllardır süren dev bir fırtınadır."
 },
 {
  "ad": "Satürn",
  "renk": "#f0dca0",
  "yaricap_km": 58232,
  "au": 9.537,
  "periyot": 10759,
  "uydu": 146,
  "sicak": -140,
  "basinc": 1,
  "ruzgar": 150,
  "atm_renk": "#f0dca0",
  "atm_k": 0.3,
  "gazlar": [
   [
    "Hidrojen",
    96
   ],
   [
    "Helyum",
    3
   ],
   [
    "Diğer",
    1
   ]
  ],
  "halka": "#d9c58f",
  "doku": "gaz",
  "bilgi": "Buz ve kaya parçalarından oluşan halkalarıyla tanınır. En büyük uydusu Titan’dır."
 },
 {
  "ad": "Uranüs",
  "renk": "#7fe3ea",
  "yaricap_km": 25362,
  "au": 19.19,
  "periyot": 30687,
  "uydu": 28,
  "sicak": -195,
  "basinc": 1,
  "ruzgar": 90,
  "atm_renk": "#7ff0f0",
  "atm_k": 0.5,
  "gazlar": [
   [
    "Hidrojen",
    83
   ],
   [
    "Helyum",
    15
   ],
   [
    "Metan",
    2
   ]
  ],
  "halka": null,
  "doku": "gaz",
  "bilgi": "Ekseni yaklaşık 98 derece yatık bir buz devi. Metan mavi-yeşil rengini verir."
 },
 {
  "ad": "Neptün",
  "renk": "#5a82ff",
  "yaricap_km": 24622,
  "au": 30.07,
  "periyot": 60190,
  "uydu": 16,
  "sicak": -200,
  "basinc": 1,
  "ruzgar": 200,
  "atm_renk": "#5a8cff",
  "atm_k": 0.55,
  "gazlar": [
   [
    "Hidrojen",
    80
   ],
   [
    "Helyum",
    19
   ],
   [
    "Metan",
    1
   ]
  ],
  "halka": null,
  "doku": "gaz",
  "bilgi": "Güneş’e en uzak gezegen. Güneş Sistemi’nin en şiddetli rüzgârları burada eser."
 }
];

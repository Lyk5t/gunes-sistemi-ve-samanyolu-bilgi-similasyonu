// Samanyolu Gezegenleri - web sürümü (Three.js r128)
const tuval = document.getElementById('sahne');
const cizici = new THREE.WebGLRenderer({ canvas: tuval, antialias: true, alpha: true });
cizici.setPixelRatio(Math.min(devicePixelRatio, 2));
const sahne = new THREE.Scene();
const kamera = new THREE.PerspectiveCamera(45, 1, 0.1, 2000);

// Güneş, ışıklar ve yıldızlar
const gunes = new THREE.Mesh(new THREE.SphereGeometry(3, 48, 32), new THREE.MeshBasicMaterial({ color: 0xffb52e }));
sahne.add(gunes, new THREE.PointLight(0xffffff, 1.5), new THREE.AmbientLight(0x404a70));
const yildiz = [];
for (let i = 0; i < 1500; i++) {
  const v = new THREE.Vector3(Math.random() - 0.5, Math.random() - 0.5, Math.random() - 0.5).normalize().multiplyScalar(600);
  yildiz.push(v.x, v.y, v.z);
}
const yg = new THREE.BufferGeometry();
yg.setAttribute('position', new THREE.Float32BufferAttribute(yildiz, 3));
sahne.add(new THREE.Points(yg, new THREE.PointsMaterial({ size: 1.2, color: 0xaab4dd })));

// Kaya gezegenlere benekli, gaz devlerine bantlı doku çizer
function doku(g) {
  const c = document.createElement('canvas');
  c.width = 512; c.height = 256;
  const x = c.getContext('2d');
  x.fillStyle = g.renk; x.fillRect(0, 0, 512, 256);
  const gaz = g.yaricap_km > 20000;
  for (let i = 0; i < (gaz ? 45 : 500); i++) {
    x.fillStyle = Math.random() < 0.5 ? 'rgba(255,255,255,.12)' : 'rgba(0,0,0,.14)';
    if (gaz) x.fillRect(0, Math.random() * 256, 512, 2 + Math.random() * 14);
    else { x.beginPath(); x.arc(Math.random() * 512, Math.random() * 256, 1 + Math.random() * 12, 0, 7); x.fill(); }
  }
  return new THREE.CanvasTexture(c);
}

// Gezegenleri ve yörüngelerini kur (uzaklık ve boyutlar ekrana sığacak şekilde ölçekli)
const cisimler = GEZEGENLER.map((g, i) => {
  const uzaklik = 6 + i * 4;
  const r = 0.35 + Math.sqrt(g.yaricap_km) / 190;
  const ag = new THREE.Mesh(new THREE.SphereGeometry(r, 40, 24), new THREE.MeshStandardMaterial({ map: doku(g), roughness: 0.9 }));
  if (g.ad === 'Satürn') {
    const halka = new THREE.Mesh(new THREE.RingGeometry(r * 1.4, r * 2.2, 64),
      new THREE.MeshBasicMaterial({ color: 0xcdb98f, side: THREE.DoubleSide, transparent: true, opacity: 0.7 }));
    halka.rotation.x = Math.PI / 2.3;
    ag.add(halka);
  }
  const noktalar = [];
  for (let a = 0; a <= 128; a++) {
    const t = a / 128 * Math.PI * 2;
    noktalar.push(new THREE.Vector3(Math.cos(t) * uzaklik, 0, Math.sin(t) * uzaklik));
  }
  sahne.add(ag, new THREE.Line(new THREE.BufferGeometry().setFromPoints(noktalar),
    new THREE.LineBasicMaterial({ color: 0xd9b36c, transparent: true, opacity: 0.3 })));
  return { g, ag, r, uzaklik, aci: i * 2.4 };
});

// Menü ve bilgi paneli
let secili = null, calisiyor = true, mesafe = 75, yatay = 0.6, dikey = 0.55;
const menu = document.getElementById('menu');
const panel = document.getElementById('panel');

function sec(c) {
  secili = c;
  mesafe = c ? c.r * 8 : 75;
  [...menu.children].forEach((b, i) => b.setAttribute('aria-pressed', cisimler[i - 1] === c || (!c && i === 0)));
  if (!c) { panel.innerHTML = ''; return; }
  const g = c.g;
  const satirlar = [['Yarıçap', g.yaricap_km.toLocaleString('tr') + ' km'], ['Güneş’e uzaklık', g.au + ' AU'],
    ['Yörünge süresi', g.periyot.toLocaleString('tr') + ' gün'], ['Uydu sayısı', g.uydu],
    ['Sıcaklık', g.sicak + ' °C'], ['Atmosfer', g.gazlar.map(a => a[0] + ' %' + a[1]).join(', ')]];
  panel.innerHTML = `<h2>${g.ad}</h2><p>${g.bilgi}</p><dl>${satirlar.map(s => `<dt>${s[0]}</dt><dd>${s[1]}</dd>`).join('')}</dl>`;
}
[null, ...cisimler].forEach(c => {
  const b = document.createElement('button');
  b.textContent = c ? c.g.ad : 'Güneş Sistemi';
  b.onclick = () => sec(c);
  menu.append(b);
});
document.getElementById('oynat').onclick = e => {
  calisiyor = !calisiyor;
  e.target.textContent = calisiyor ? 'Duraklat' : 'Başlat';
};

// Fare ve dokunmatik: sürükle = döndür, tekerlek / iki parmak = yakınlaş, dokun = seç
const parmaklar = new Map();
let yol = 0, aralik = 0;
const yakinlas = k => mesafe = Math.min(160, Math.max(secili ? secili.r * 3 : 12, mesafe * k));
tuval.onpointerdown = e => {
  tuval.setPointerCapture(e.pointerId);
  if (!parmaklar.size) yol = 0;
  parmaklar.set(e.pointerId, [e.clientX, e.clientY]);
  aralik = 0;
};
tuval.onpointermove = e => {
  const eski = parmaklar.get(e.pointerId);
  if (!eski) return;
  const dx = e.clientX - eski[0], dy = e.clientY - eski[1];
  parmaklar.set(e.pointerId, [e.clientX, e.clientY]);
  yol += Math.abs(dx) + Math.abs(dy);
  if (parmaklar.size === 1) {
    yatay += dx * 0.006;
    dikey = Math.min(1.5, Math.max(-1.5, dikey + dy * 0.006));
  } else {
    const [a, b] = [...parmaklar.values()];
    const d = Math.hypot(a[0] - b[0], a[1] - b[1]);
    if (aralik && d) yakinlas(aralik / d);
    aralik = d; yol = 99;
  }
};
tuval.onpointerup = e => {
  parmaklar.delete(e.pointerId);
  if (yol > 6) return;
  const isin = new THREE.Raycaster();
  isin.setFromCamera({ x: e.clientX / innerWidth * 2 - 1, y: 1 - e.clientY / innerHeight * 2 }, kamera);
  const vurus = isin.intersectObjects(cisimler.map(c => c.ag))[0];
  if (vurus) sec(cisimler.find(c => c.ag === vurus.object));
};
tuval.onpointercancel = e => parmaklar.delete(e.pointerId);
tuval.addEventListener('wheel', e => yakinlas(e.deltaY > 0 ? 1.1 : 0.9), { passive: true });

// Pencere boyutu değişince sahneyi uyarla (dikey ekranda görüş açısı genişler)
function boyutla() {
  cizici.setSize(innerWidth, innerHeight, false);
  kamera.aspect = innerWidth / innerHeight;
  kamera.fov = kamera.aspect < 1 ? 70 : 45;
  kamera.updateProjectionMatrix();
}
addEventListener('resize', boyutla);
boyutla();
sec(null);

// Ana döngü
const saat = new THREE.Clock();
const hedef = new THREE.Vector3();
function ciz() {
  const dt = Math.min(saat.getDelta(), 0.1);
  const hiz = calisiyor ? +document.getElementById('hiz').value : 0;
  cisimler.forEach(c => {
    c.aci += dt * hiz * 30 / c.g.periyot;
    c.ag.position.set(Math.cos(c.aci) * c.uzaklik, 0, -Math.sin(c.aci) * c.uzaklik);
    c.ag.rotation.y += dt * hiz * 0.5;
  });
  hedef.copy(secili ? secili.ag.position : gunes.position);
  kamera.position.set(Math.sin(yatay) * Math.cos(dikey), Math.sin(dikey), Math.cos(yatay) * Math.cos(dikey))
    .multiplyScalar(mesafe).add(hedef);
  kamera.lookAt(hedef);
  cizici.render(sahne, kamera);
  requestAnimationFrame(ciz);
}
ciz();
